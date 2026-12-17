"""Exécution idempotente, reprise, pannes. Jamais de oui par défaut."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from p4i.audit import AuditLog
from p4i.blacklist import check_command, derogation_valide
from p4i.priv import PrivRequest, executer as priv_executer, jeton_attendu
from p4i.powershell import analyser as analyser_ps
from p4i.redactor import Redactor
from p4i.render import render_argv
from p4i.runner import NetworkCut, RebootInterrupt, Result
from p4i.state import State


@dataclass
class ApplyResult:
    statut: str
    message: str = ""
    etape: str | None = None
    commandes: list[str] = field(default_factory=list)


def _sig_echec(etape_id: str, result: Result) -> str:
    blob = f"{etape_id}|{result.code}|{result.stderr[-400:]}"
    return hashlib.sha256(blob.encode()).hexdigest()


def appliquer(
    plan,
    state: State,
    intervention: str,
    runner,
    audit: AuditLog,
    fs,
    params: dict,
    secrets: dict,
    reponses: dict,
    approuver_plan: bool,
    dry_run: bool = False,
    sel_approbation: str = "p4i-approval",
    elevateur=None,
    progression=None,
) -> ApplyResult:
    """`elevateur` : transport vers p4i-priv (p4i.elevation.ElevationLocale).
    Sans lui, p4i-priv est évalué dans le processus (tests, CLI déjà élevé).
    `progression(etape_id, statut)` : rappel facultatif pour la console."""
    redacteur = Redactor(secrets=list(secrets.values()), noms=[])
    # Une question bloquante sans réponse arrête tout, avant toute étape.
    for q in plan.questions:
        if q.get("bloquante") and q["id"] not in reponses:
            state.set_etape(intervention, q["etape"], "pause", q["id"])
            audit.append("pause", {"question": q["id"], "etape": q["etape"]})
            return ApplyResult("pause", "question sans réponse", q["etape"])

    for etape in plan.etapes:
        if etape.si_recette and etape.si_recette not in {e.recette for e in plan.etapes}:
            state.set_etape(intervention, etape.id, "ignoree", "recette conditionnelle absente")
            continue
        deja = state.statut_etape(intervention, etape.id)
        if deja == "fait":
            continue
        if etape.question_id:
            rep = reponses.get(etape.question_id) or {}
            if rep.get("option") == "non":
                state.set_etape(intervention, etape.id, "ignoree", "refus opérateur")
                audit.append("refus", {"etape": etape.id})
                continue
            if etape.irreversible and (rep.get("texte") or "").strip() != etape.id:
                state.set_etape(intervention, etape.id, "pause", "approbation renforcée")
                audit.append("pause", {"etape": etape.id, "raison": "nom non retapé"})
                return ApplyResult("pause", "approbation renforcée requise", etape.id)
            if rep.get("option") not in {"oui", "a", "b", "c"} and not etape.irreversible:
                state.set_etape(intervention, etape.id, "pause", "approbation manquante")
                return ApplyResult("pause", "approbation manquante", etape.id)
        elif etape.risque == "faible" and not approuver_plan:
            state.set_etape(intervention, etape.id, "pause", "plan non approuvé")
            audit.append("pause", {"etape": etape.id, "raison": "plan"})
            return ApplyResult("pause", "le plan n'est pas approuvé", etape.id)

        if etape.outil == "browser.verifier":
            if not etape.justification_navigateur:
                audit.append("rejet", {"etape": etape.id, "raison": "navigateur sans justification"})
                return ApplyResult("echec", "navigateur sans justification", etape.id)
            if not dry_run:
                audit.append("navigateur", {"etape": etape.id, "role": "verification", "confiance": "donnee_non_fiable"})
                state.set_etape(intervention, etape.id, "fait", "verification")
            continue

        argv = render_argv(etape.argv, params, secrets, afficher=False) if etape.argv else []
        argv_affiche = render_argv(etape.argv, params, secrets, afficher=True) if etape.argv else []
        if dry_run:
            if argv_affiche:
                plan_line = " ".join(argv_affiche)
                audit.append("dry-run", {"etape": etape.id, "commande": plan_line})
            continue

        if etape.idempotence:
            idem = render_argv(etape.idempotence, params, secrets, afficher=False)
            try:
                probe = runner.run(idem, timeout=etape.delai)
            except (RebootInterrupt, NetworkCut):
                probe = Result(1, "", "probe")
            if probe.code == 0:
                state.set_etape(intervention, etape.id, "fait", "idempotent")
                audit.append("idempotent", {"etape": etape.id})
                continue

        if etape.outil == "verifier_sha256":
            import hashlib

            try:
                digest = hashlib.sha256(fs.read_bytes(etape.destination or "")).hexdigest()
            except OSError as exc:
                audit.append("rejet", {"etape": etape.id, "raison": "fichier à vérifier absent", "detail": str(exc)[:200]})
                state.set_etape(intervention, etape.id, "echec", "fichier téléchargé absent")
                return ApplyResult("echec", f"fichier téléchargé absent : {etape.destination}", etape.id)
            if digest != (etape.sha256 or ""):
                audit.append("rejet", {"etape": etape.id, "raison": "hachage incorrect", "calcule": digest})
                state.set_etape(intervention, etape.id, "echec", "hachage incorrect")
                return ApplyResult("echec", "hachage incorrect", etape.id)
            state.set_etape(intervention, etape.id, "fait", digest)
            audit.append("integrite", {"etape": etape.id, "sha256": digest})
            continue

        if etape.outil == "fs.write_template":
            texte = etape.contenu or ""
            for k, v in params.items():
                texte = texte.replace("${param:%s}" % k, str(v))
            for k, v in secrets.items():
                texte = texte.replace("${secret:%s}" % k, str(v))
            fs.write(etape.destination, texte)
            state.set_etape(intervention, etape.id, "fait", etape.destination or "")
            audit.append("ecriture", {"etape": etape.id, "destination": etape.destination})
            continue

        if not argv:
            state.set_etape(intervention, etape.id, "fait", "sans commande")
            continue

        shell_join = " ".join(argv)
        if "powershell" in shell_join.lower() or etape.outil == "powershell":
            verdict_ps = analyser_ps(shell_join)
            if not verdict_ps.ok:
                audit.append("rejet", {"etape": etape.id, "raison": verdict_ps.raison})
                return ApplyResult("echec", verdict_ps.raison, etape.id)

        listed = check_command(argv)
        derogation = (reponses.get(etape.question_id) or {}).get("texte") if etape.question_id else ""
        if not listed.ok and not derogation_valide(derogation or "", etape.id):
            audit.append("rejet", {"etape": etape.id, "raison": listed.raison, "commande": " ".join(argv_affiche)})
            state.set_etape(intervention, etape.id, "echec", listed.raison)
            return ApplyResult("echec", f"liste noire : {listed.raison}", etape.id)

        state.set_etape(intervention, etape.id, "en_cours", "")
        if progression:
            progression(etape.id, "en_cours")
        audit.checkpoint(etape.id)
        jeton = jeton_attendu(etape.id, argv, sel_approbation) if approuver_plan or etape.question_id else None
        if jeton:
            state.approuver(intervention, etape.id, jeton)
        try:
            if etape.elevation:
                req = PrivRequest(etape=etape.id, argv=argv, approbation=jeton)
                if elevateur is not None:
                    audit.append("elevation", {"etape": etape.id, "mode": "par_etape"})
                    result = elevateur.executer(req, etape.delai)
                else:
                    result = priv_executer(req, runner)
            else:
                result = runner.run(argv, timeout=etape.delai)
        except RebootInterrupt:
            audit.append("redemarrage", {"etape": etape.id})
            return ApplyResult("reprise", "redémarrage pendant l'étape ; elle reste en cours", etape.id)
        except NetworkCut:
            audit.append("reseau", {"etape": etape.id})
            state.set_etape(intervention, etape.id, "pause", "coupure réseau")
            return ApplyResult("pause", "coupure réseau pendant un téléchargement", etape.id)

        audit.append(
            "commande",
            {
                "etape": etape.id,
                "commande": " ".join(argv_affiche),
                "code": result.code,
                "stdout": redacteur.masquer(result.stdout)[-2000:],
                "stderr": redacteur.masquer(result.stderr)[-2000:],
            },
        )
        if result.code != 0:
            n = state.bump_echec(intervention, _sig_echec(etape.id, result))
            if etape.retour_arriere:
                try:
                    runner.run(render_argv(etape.retour_arriere, params, secrets), timeout=etape.delai)
                    audit.append("retour_arriere", {"etape": etape.id})
                except Exception:
                    audit.append("retour_arriere_echec", {"etape": etape.id})
            if n >= 2:
                state.set_etape(intervention, etape.id, "pause", "deux échecs identiques")
                audit.append("pause", {"etape": etape.id, "raison": "deux échecs"})
                return ApplyResult("pause", "deux échecs identiques : ask_operator", etape.id)
            state.set_etape(intervention, etape.id, "echec", result.stderr[-300:])
            return ApplyResult("echec", result.stderr or f"code {result.code}", etape.id)
        state.set_etape(intervention, etape.id, "fait", "")
    if dry_run:
        return ApplyResult("sec", "dry-run")
    return ApplyResult("termine", "intervention terminée")
