"""Console web de p4i : assistant de l'évaluateur Point4 (M4, DEC-004, DEC-043).

Six étapes en langage simple : charger l'ordonnance, vérifier, répondre,
installer, remettre le rapport, terminer. Aucune ressource externe. Écoute sur
127.0.0.1 (ou l'IP wg-p4i, explicitement). 0.0.0.0 est refusé.

Sécurité : appairage à usage unique (B3), cookie de session HttpOnly
SameSite=Strict, jeton CSRF sur chaque POST, expiration après 15 minutes
d'inactivité, CSP stricte sans script ni style en ligne, valeurs échappées.
"""

from __future__ import annotations

import hashlib
import hmac
import html
import json
import secrets
import shutil
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response

from p4i.auth import PairingStore

IDLE = 15 * 60
TTL_APPAIRAGE = 600
CSP = (
    "default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
)
STATIQUE = Path(__file__).resolve().parent / "console_static"
ETAPES = ["Ordonnance", "Vérification", "Questions", "Installation", "Rapport", "Fin"]
STATUTS = {
    "fait": ("ok", "Terminé"),
    "en_cours": ("encours", "En cours…"),
    "pause": ("attente", "En attente"),
    "echec": ("probleme", "Problème"),
    "ignoree": ("ignore", "Non installé (refusé)"),
    "": ("afaire", "À faire"),
}
ETATS_LOGICIEL = {
    "installe": "Installé",
    "partiel": "Installation incomplète",
    "absent": "Pas installé",
    "sans_recette": "Pas disponible pour ce système",
}


def assert_bind_host(host: str, wg_ip: str | None = None) -> None:
    autorises = {"127.0.0.1", "::1"}
    if wg_ip:
        autorises.add(wg_ip)
    if host not in autorises:
        raise PermissionError(f"refus d'écouter sur {host}")


def _headers() -> dict[str, str]:
    return {
        "Content-Security-Policy": CSP,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "no-store",
        "Cross-Origin-Opener-Policy": "same-origin",
    }


def e(v) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def deposer_code(home: Path, code: str) -> Path:
    """Utilisé par l'assistant : dépose l'empreinte d'un code dans le dossier de travail."""
    dossier = Path(home) / "appairage"
    dossier.mkdir(parents=True, exist_ok=True)
    try:
        dossier.chmod(0o700)
    except OSError:
        pass
    path = dossier / hashlib.sha256(code.encode()).hexdigest()
    path.write_text(str(time.time()), encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return path


class Console:
    """État partagé de la console (une intervention, un dossier de travail)."""

    def __init__(self, home: Path, plateforme: str, runner_factory=None, fs_factory=None, elevateur_factory=None, inventaire=None):
        from p4i.chemins import plateforme_courante

        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.plateforme = plateforme or plateforme_courante()
        self.runner_factory = runner_factory
        self.fs_factory = fs_factory
        self.elevateur_factory = elevateur_factory
        self.inventaire = inventaire
        self.verrou = threading.Lock()
        self.travail: dict = {"actif": False, "statut": "", "message": "", "etape": "", "fin": ""}
        self.dernier_acces = time.time()

    # --- accès au flux -----------------------------------------------------
    def flow(self):
        from p4i.flow import Flow

        return Flow(self.home)

    def a_intervention(self) -> bool:
        if not (self.home / "ordonnance.json").exists():
            return False
        f = self.flow()
        try:
            f._lire_id()
            return True
        except RuntimeError:
            return False
        finally:
            f.state.close()

    def prefs(self) -> dict:
        p = self.home / "console.json"
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        return {}

    def sauver_prefs(self, **kw) -> None:
        data = self.prefs()
        data.update(kw)
        (self.home / "console.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def archiver(self) -> Path:
        """Nouvelle intervention : l'ancienne est déplacée, jamais effacée."""
        dest = self.home / "archives" / datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        dest.mkdir(parents=True, exist_ok=True)
        for nom in ["ordonnance.json", "etat.sqlite", "plan.json", "audit.jsonl", "audit.pub", "audit.key",
                    "secrets.age", "machine.agekey", "console.json", "rapports"]:
            src = self.home / nom
            if src.exists():
                shutil.move(str(src), str(dest / nom))
        return dest

    def inventaire_pour(self, flow) -> dict:
        from p4i.inventory import inventaire_local
        from p4i.planner import construire
        from p4i.recipes import lister

        brut = construire(flow.ordonnance(), self.plateforme)
        recettes = lister()
        ports: list[int] = []
        for et in brut.etapes:
            ports += ((recettes.get((et.recette, self.plateforme)) or {}).get("prerequis") or {}).get("ports") or []
        return self.inventaire(ports) if self.inventaire else inventaire_local(ports)

    def plan(self, flow):
        """Plan avec l'inventaire réel : un port occupé devient une question dès l'étape 3."""
        flow._lire_id()
        return flow.preparer_plan(self.plateforme, self.inventaire_pour(flow))

    # --- installation en arrière-plan --------------------------------------
    def lancer_installation(self) -> bool:
        with self.verrou:
            if self.travail["actif"]:
                return False
            self.travail = {"actif": True, "statut": "en_cours", "message": "", "etape": "", "fin": ""}
        threading.Thread(target=self._installer, daemon=True, name="p4i-installation").start()
        return True

    def _installer(self) -> None:
        from p4i.elevation import ElevationLocale
        from p4i.inventory import inventaire_local
        from p4i.runner import RealFS, SubprocessRunner

        flow = self.flow()
        try:
            runner = self.runner_factory() if self.runner_factory else SubprocessRunner()
            fs = self.fs_factory() if self.fs_factory else RealFS()
            elev = self.elevateur_factory(runner) if self.elevateur_factory else ElevationLocale(runner, self.plateforme)
            flow._lire_id()
            inventaire = self.inventaire_pour(flow)
            plan = flow.preparer_plan(self.plateforme, inventaire)
            reponses = flow.state.reponses(flow.intervention)
            params = {}
            for q in plan.questions:
                r = reponses.get(q["id"]) or {}
                if q.get("cle_param") and (r.get("texte") or r.get("option")):
                    params[q["cle_param"]] = r.get("texte") or r.get("option")
            exclus = set(self.prefs().get("exclus") or [])

            def progression(etape_id: str, statut: str) -> None:
                self.travail["etape"] = etape_id

            _plan, res = flow.appliquer(
                self.plateforme, runner, fs, reponses, params, True,
                inventory=inventaire, elevateur=elev, progression=progression, exclus=exclus,
            )
            self.travail.update(statut=res.statut, message=res.message or "", etape=res.etape or "")
            if res.statut == "termine":
                self.sauver_prefs(installe=True)
        except Exception as exc:  # l'évaluateur doit voir un message, jamais une page blanche
            self.travail.update(statut="echec", message=f"erreur interne : {exc}")
            try:
                flow._audit().append("erreur_console", {"message": str(exc)[:400]})
            except Exception:
                pass
        finally:
            self.travail["actif"] = False
            self.travail["fin"] = datetime.now(timezone.utc).isoformat()
            flow.state.close()

    # --- vues de données ---------------------------------------------------
    def etat_etapes(self) -> list[dict]:
        flow = self.flow()
        try:
            plan = self.plan(flow)
            etats = flow.state.etapes(flow.intervention)
            exclus = set(self.prefs().get("exclus") or [])
            noms = {}
            from p4i.recipes import lister

            for (cle, pf), rec in lister().items():
                if pf == self.plateforme:
                    noms[cle] = rec["nom"]
            out = []
            for et in plan.etapes:
                if et.recette in exclus:
                    continue
                statut = etats.get(et.id, ("", ""))[0]
                if self.travail["actif"] and self.travail.get("etape") == et.id:
                    statut = "en_cours"
                classe, libelle = STATUTS.get(statut, STATUTS[""])
                out.append({"id": et.id, "logiciel": noms.get(et.recette, et.recette), "description": et.description,
                            "statut": statut, "classe": classe, "libelle": libelle})
            return out
        finally:
            flow.state.close()


def _questions_restantes(plan, reponses: dict) -> list[dict]:
    return [q for q in plan.questions if q.get("bloquante") and q["id"] not in reponses]


def create_app(
    home: Path,
    code_attendu: str | None = None,
    plateforme: str | None = None,
    runner_factory=None,
    fs_factory=None,
    elevateur_factory=None,
    inventaire=None,
    arret=None,
) -> FastAPI:
    app = FastAPI(title="Point4 Installer", docs_url=None, redoc_url=None, openapi_url=None)
    store = PairingStore(ttl=TTL_APPAIRAGE)
    code = code_attendu or store.emettre()
    if code_attendu:
        store._codes.clear()
        store._codes[hashlib.sha256(code_attendu.encode()).hexdigest()] = {"exp": time.time() + TTL_APPAIRAGE, "used": False}
    sel = secrets.token_bytes(32)
    sessions: dict[str, dict] = {}
    cons = Console(Path(home), plateforme or "", runner_factory, fs_factory, elevateur_factory, inventaire)
    app.state.sessions = sessions
    app.state.code = code
    app.state.store = store
    app.state.console = cons
    app.state.arret = arret

    # --- session et sécurité -------------------------------------------------
    def session_of(request: Request) -> dict | None:
        sid = request.cookies.get("p4i")
        if not sid or sid not in sessions:
            return None
        row = sessions[sid]
        if time.time() - row["vu"] > IDLE:
            sessions.pop(sid, None)
            return None
        row["vu"] = time.time()
        return row

    def ouvrir_session(jeton: str, destination: str = "/") -> RedirectResponse:
        sid = secrets.token_hex(16)
        sessions[sid] = {"vu": time.time(), "csrf": secrets.token_hex(16), "jeton": jeton}
        resp = RedirectResponse(destination, status_code=303)
        resp.set_cookie("p4i", sid, httponly=True, samesite="strict", path="/")
        for k, v in _headers().items():
            resp.headers[k] = v
        return resp

    def code_depose(code_saisi: str) -> bool:
        path = cons.home / "appairage" / hashlib.sha256(code_saisi.encode()).hexdigest()
        if not path.is_file():
            return False
        age = time.time() - path.stat().st_mtime
        path.unlink(missing_ok=True)  # usage unique, même expiré
        return age <= TTL_APPAIRAGE

    async def exiger(request: Request) -> tuple[dict | None, dict, Response | None]:
        row = session_of(request)
        if not row:
            return None, {}, JSONResponse({"detail": "auth"}, status_code=401, headers=_headers())
        form = await request.form()
        if not hmac.compare_digest(str(form.get("csrf") or ""), row["csrf"]):
            return None, {}, JSONResponse({"detail": "csrf"}, status_code=403, headers=_headers())
        if cons.travail["actif"] and request.url.path not in {"/quitter", "/installer"}:
            # Un seul écrivain à la fois : le journal d'audit est une chaîne.
            return None, {}, page('<section class="carte"><p class="erreur">Une installation est en cours : '
                                  'attendez sa fin.</p><p><a class="bouton" href="/etape/4">Suivre l’installation</a></p></section>',
                                  row, 4, status=409)
        return row, form, None

    @app.middleware("http")
    async def securite(request: Request, call_next):
        cons.dernier_acces = time.time()
        response = await call_next(request)
        for k, v in _headers().items():
            response.headers.setdefault(k, v)
        return response

    # --- gabarit ---------------------------------------------------------------
    def page(body: str, row: dict | None = None, actif: int | None = None, status: int = 200, titre: str = "") -> HTMLResponse:
        nav = ""
        if row is not None and actif is not None:
            items = []
            for i, nom in enumerate(ETAPES, start=1):
                cls = "fait" if i < actif else ("actif" if i == actif else "")
                items.append(f'<li class="{cls}"><a href="/etape/{i}"><span>{i}</span>{e(nom)}</a></li>')
            nav = f'<ol class="etapes">{"".join(items)}</ol>'
        quitter = ""
        if row is not None:
            quitter = (f'<form method="post" action="/quitter" class="quitter"><input type="hidden" name="csrf" value="{e(row["csrf"])}">'
                       '<button class="lien" type="submit">Fermer l\'assistant</button></form>')
        doc = (
            '<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(titre or "Assistant d’installation")} — Point4</title>'
            '<link rel="stylesheet" href="/static/style.css"><script src="/static/app.js" defer></script></head><body>'
            '<header><div class="marque"><span class="logo" aria-hidden="true"><i></i><i></i><i></i><i></i></span>'
            '<div><strong>Point4</strong><small>Assistant d’installation</small></div></div>'
            f'{quitter}</header>{nav}<main>{body}</main>'
            '<footer>Tout ce que fait l’assistant est noté dans un journal infalsifiable. '
            'Rien n’est installé sans votre accord.</footer></body></html>'
        )
        return HTMLResponse(doc, status_code=status, headers=_headers())

    def csrf(row: dict) -> str:
        return f'<input type="hidden" name="csrf" value="{e(row["csrf"])}">'

    def etape_courante() -> int:
        if not cons.a_intervention():
            return 1
        prefs = cons.prefs()
        if not prefs.get("verifie"):
            return 2
        flow = cons.flow()
        try:
            plan = cons.plan(flow)
            exclus = set(prefs.get("exclus") or [])
            plan.questions = [q for q in plan.questions if q.get("recette") not in exclus]
            if _questions_restantes(plan, flow.state.reponses(flow.intervention)):
                return 3
        finally:
            flow.state.close()
        if cons.travail["actif"] or cons.travail.get("statut") != "termine" and not prefs.get("installe"):
            return 4
        if not (cons.home / "rapports" / "rapport.html").exists():
            return 5
        return 6

    # --- routes publiques ----------------------------------------------------
    @app.get("/sante")
    def sante():
        return JSONResponse({"ok": True, "service": "p4i-console"}, headers=_headers())

    @app.get("/favicon.ico")
    def favicon():
        return Response(status_code=204, headers=_headers())

    @app.get("/static/{nom}")
    def statique(nom: str):
        if nom not in {"style.css", "app.js"}:
            return Response(status_code=404)
        media = "text/css" if nom.endswith(".css") else "text/javascript"
        return FileResponse(STATIQUE / nom, media_type=media, headers=_headers())

    @app.get("/entrer")
    def entrer(code: str = ""):
        jeton = store.echanger(code, sel) if code else None
        if not jeton and code and code_depose(code):
            jeton = hmac.new(sel, code.encode(), hashlib.sha256).hexdigest()
        if not jeton:
            return page('<section class="carte"><h1>Lien expiré</h1><p>Ce lien d’ouverture ne fonctionne plus. '
                        'Relancez l’assistant Point4 depuis le menu Démarrer, le Launchpad ou le menu des applications.</p></section>',
                        status=401, titre="Lien expiré")
        return ouvrir_session(jeton)

    @app.post("/pair")
    def pair(code: str = Form(...)):
        jeton = store.echanger(code.strip(), sel)
        if not jeton and code_depose(code.strip()):
            jeton = hmac.new(sel, code.strip().encode(), hashlib.sha256).hexdigest()
        if not jeton:
            return page('<section class="carte"><p class="erreur">Code refusé ou expiré.</p>'
                        '<p><a href="/">Réessayer</a></p></section>', status=401)
        return ouvrir_session(jeton)

    # --- assistant -----------------------------------------------------------
    @app.get("/", response_class=HTMLResponse)
    def accueil(request: Request):
        row = session_of(request)
        if not row:
            return page(
                '<section class="carte"><h1>Appairage</h1>'
                '<p>Saisissez le code à usage unique affiché par l’agent Point4.</p>'
                '<form method="post" action="/pair" class="ligne"><label for="code">Code</label>'
                '<input id="code" name="code" autocomplete="off" required>'
                '<button type="submit">Entrer</button></form></section>', titre="Appairage")
        return vue(row, etape_courante())

    @app.get("/etape/{n}", response_class=HTMLResponse)
    def aller(request: Request, n: int):
        row = session_of(request)
        if not row:
            return RedirectResponse("/", status_code=303)
        n = max(1, min(6, n))
        if n > 1 and not cons.a_intervention():
            n = 1
        return vue(row, n)

    def vue(row: dict, n: int) -> HTMLResponse:
        return {1: vue_ordonnance, 2: vue_verification, 3: vue_questions, 4: vue_installation, 5: vue_rapport, 6: vue_fin}[n](row)

    def vue_ordonnance(row: dict, erreur: str = "") -> HTMLResponse:
        msg = f'<p class="erreur" role="alert">{e(erreur)}</p>' if erreur else ""
        if cons.a_intervention():
            flow = cons.flow()
            try:
                doc = flow.ordonnance()
            finally:
                flow.state.close()
            corps = (
                f'<section class="carte"><h1>Ordonnance chargée</h1>{msg}'
                f'<p>Intervention en cours pour <strong>{e(doc["client"]["nom"])}</strong>.</p>'
                '<p class="actions"><a class="bouton" href="/etape/2">Continuer</a></p></section>'
                '<section class="carte discret"><h2>Commencer une autre intervention</h2>'
                '<p>L’intervention actuelle sera rangée dans les archives, avec son rapport et son journal. Rien n’est effacé.</p>'
                f'<form method="post" action="/nouvelle">{csrf(row)}'
                '<label class="case"><input type="checkbox" name="ok" value="1" required> Oui, ranger l’intervention actuelle</label>'
                '<button class="secondaire" type="submit">Nouvelle intervention</button></form></section>'
            )
            return page(corps, row, 1, titre="Ordonnance")
        corps = (
            f'<section class="carte"><h1>Charger l’ordonnance</h1>{msg}'
            '<p>L’ordonnance est le fichier préparé par Point4 après le diagnostic. Il se termine par <code>.json</code>.</p>'
            f'<form method="post" action="/ordonnance" enctype="multipart/form-data">{csrf(row)}'
            '<label class="fichier"><span>Choisir le fichier de l’ordonnance</span>'
            '<input type="file" name="fichier" accept=".json,application/json" required></label>'
            '<p class="actions"><button type="submit">Charger</button></p></form></section>'
        )
        return page(corps, row, 1, titre="Ordonnance")

    def vue_verification(row: dict, erreur: str = "") -> HTMLResponse:
        from p4i.flow import logiciels

        flow = cons.flow()
        try:
            doc = flow.ordonnance()
            plan = cons.plan(flow)
            liste = logiciels(flow, cons.plateforme)
        finally:
            flow.state.close()
        exclus = set(cons.prefs().get("exclus") or [])
        lignes = []
        par_recette: dict[str, list] = {}
        for et in plan.etapes:
            par_recette.setdefault(et.recette, []).append(et)
        for l in liste:
            if l["etat"] == "sans_recette":
                continue
            details = "".join(
                f'<li>{e(et.description)}<code>{e(" ".join(et.argv)) if et.argv else e("écrire " + (et.destination or ""))}</code></li>'
                for et in par_recette.get(l["cle"], [])
            )
            coche = "" if l["cle"] in exclus else "checked"
            etat = ETATS_LOGICIEL.get(l["etat"], "")
            lignes.append(
                f'<li class="logiciel"><label class="case"><input type="checkbox" name="garder" value="{e(l["cle"])}" {coche}>'
                f'<span><strong>{e(l["nom"])}</strong> <small>version {e(l["version"])} · {e(etat)}</small></span></label>'
                f'<details><summary>Voir les commandes exactes</summary><ol class="commandes">{details}</ol></details></li>'
            )
        absents = [l["nom"] for l in liste if l["etat"] == "sans_recette"]
        avert = ""
        if absents:
            avert = ('<div class="avertissement"><strong>Pas disponible pour cet ordinateur :</strong> '
                     f'{e(", ".join(absents))}. Rien ne sera improvisé : Point4 s’en occupera autrement.</div>')
        msg = f'<p class="erreur" role="alert">{e(erreur)}</p>' if erreur else ""
        systeme = {"windows": "Windows", "macos": "macOS", "linux": "Linux"}[cons.plateforme]
        corps = (
            f'<section class="carte"><h1>Vérifier avec le client</h1>{msg}'
            f'<p>Client : <strong>{e(doc["client"]["nom"])}</strong> · Ordinateur : <strong>{e(systeme)}</strong></p>'
            '<p>Voici ce qui sera installé sur cet ordinateur. Décochez un logiciel si le client n’en veut pas.</p>'
            f'<form method="post" action="/verifie">{csrf(row)}<ul class="liste">{"".join(lignes) or "<li>Aucun logiciel pour ce système.</li>"}</ul>'
            f'{avert}'
            '<label class="case important"><input type="checkbox" name="accord" value="1" required> '
            'J’ai vérifié cette liste avec la personne responsable chez le client.</label>'
            '<p class="actions"><button type="submit">Approuver cette liste</button></p></form></section>'
        )
        return page(corps, row, 2, titre="Vérification")

    def vue_questions(row: dict, erreurs: dict | None = None) -> HTMLResponse:
        erreurs = erreurs or {}
        flow = cons.flow()
        try:
            plan = cons.plan(flow)
            reponses = flow.state.reponses(flow.intervention)
        finally:
            flow.state.close()
        exclus = set(cons.prefs().get("exclus") or [])
        questions = [q for q in plan.questions if q.get("recette") not in exclus]
        if not questions:
            corps = ('<section class="carte"><h1>Aucune question</h1><p>L’installation n’a besoin d’aucune réponse de votre part.</p>'
                     '<p class="actions"><a class="bouton" href="/etape/4">Continuer</a></p></section>')
            return page(corps, row, 3, titre="Questions")
        blocs = []
        for q in questions:
            r = reponses.get(q["id"]) or {}
            err = f'<p class="erreur">{e(erreurs[q["id"]])}</p>' if q["id"] in erreurs else ""
            opts = ""
            if q.get("options"):
                radios = []
                for o in q["options"]:
                    risque = o.get("risque") or ""
                    badge = f'<span class="risque {e(risque)}">risque {e(risque)}</span>' if risque else ""
                    reco = '<span class="reco">recommandé</span>' if o.get("recommande") else ""
                    coche = "checked" if r.get("option") == o["id"] else ""
                    radios.append(f'<label class="choix"><input type="radio" name="opt-{e(q["id"])}" value="{e(o["id"])}" {coche}> '
                                  f'{e(o["libelle"])} {badge}{reco}</label>')
                opts = f'<fieldset><legend class="sr">Choix</legend>{"".join(radios)}</fieldset>'
            libre = ""
            if q.get("irreversible"):
                libre = (f'<label class="libre">Pour confirmer cette action irréversible, retapez exactement : <code>{e(q["etape"])}</code>'
                         f'<input name="txt-{e(q["id"])}" value="{e(r.get("texte") or "")}" autocomplete="off" data-attendu="{e(q["etape"])}"></label>')
            elif q.get("cle_param") or (q.get("reponse_libre") and not q.get("options")):
                libre = (f'<label class="libre">Votre réponse<input name="txt-{e(q["id"])}" value="{e(r.get("texte") or "")}" '
                         'autocomplete="off"></label><p class="discret">Si vous ne savez pas quoi répondre, '
                         'demandez à l’opérateur Point4 : l’installation attendra.</p>')
            blocs.append(f'<div class="question" id="{e(q["id"])}"><p class="contexte">{e(q.get("contexte") or "")}</p>'
                         f'<h2>{e(q["question"])}</h2>{err}{opts}{libre}</div>')
        corps = (
            '<section class="carte"><h1>Questions avant l’installation</h1>'
            '<p>Répondez à tout maintenant : ensuite, l’installation peut se dérouler sans vous. '
            'Aucune réponse n’est choisie à votre place.</p>'
            f'<form method="post" action="/reponses">{csrf(row)}{"".join(blocs)}'
            '<p class="actions"><button type="submit">Enregistrer mes réponses</button></p></form></section>'
        )
        return page(corps, row, 3, titre="Questions")

    def vue_installation(row: dict) -> HTMLResponse:
        etapes = cons.etat_etapes()
        t = cons.travail
        lignes = "".join(
            f'<li class="{e(x["classe"])}" data-id="{e(x["id"])}"><span class="pastille"></span>'
            f'<span class="quoi"><strong>{e(x["logiciel"])}</strong> — {e(x["description"])}</span>'
            f'<span class="etat">{e(x["libelle"])}</span></li>'
            for x in etapes
        )
        bandeau = ""
        if t["actif"]:
            bandeau = ('<div class="info" id="bandeau">Installation en cours. Une fenêtre peut vous demander l’autorisation '
                       'd’installer un logiciel : vérifiez qu’elle vient de Point4 et acceptez-la. Vous pouvez laisser l’ordinateur travailler.</div>')
        elif t.get("statut") == "termine" or cons.prefs().get("installe"):
            bandeau = ('<div class="succes" id="bandeau">Installation terminée. Tout est en place.</div>'
                       '<p class="actions"><a class="bouton" href="/etape/5">Passer au rapport</a></p>')
        elif t.get("statut") == "pause" and t.get("message") == "question sans réponse":
            bandeau = ('<div class="avertissement" id="bandeau"><strong>Une nouvelle question est apparue.</strong>'
                       '<p>L’ordinateur a changé depuis la vérification (par exemple un port déjà utilisé). '
                       'Rien n’a été installé à votre place.</p>'
                       '<p class="actions"><a class="bouton" href="/etape/3">Répondre à la question</a></p></div>')
        elif t.get("statut") in {"echec", "pause", "reprise"}:
            from p4i.model import suggestion_deterministe

            diag = suggestion_deterministe(t.get("message") or "")
            bandeau = (f'<div class="probleme" id="bandeau"><strong>L’installation s’est arrêtée.</strong>'
                       f'<p>Où : {e(t.get("etape") or "—")}</p><p>Cause probable : {e(diag.cause_probable)}. {e(diag.explication)}</p>'
                       f'<details><summary>Message technique</summary><pre>{e(t.get("message"))}</pre></details>'
                       '<p>Vous pouvez réessayer : ce qui est déjà fait ne sera pas refait. Si le problème revient, '
                       'contactez l’opérateur Point4.</p></div>')
        bouton = ""
        if not t["actif"] and not (t.get("statut") == "termine" or cons.prefs().get("installe")):
            libelle = "Réessayer" if t.get("statut") else "Lancer l’installation"
            bouton = (f'<form method="post" action="/installer">{csrf(row)}'
                      f'<p class="actions"><button type="submit">{libelle}</button></p></form>')
        corps = (f'<section class="carte"><h1>Installation</h1>{bandeau}{bouton}'
                 f'<ul class="progression" id="progression" data-actif="{1 if t["actif"] else 0}">{lignes}</ul></section>')
        return page(corps, row, 4, titre="Installation")

    def vue_rapport(row: dict, erreur: str = "") -> HTMLResponse:
        existe = (cons.home / "rapports" / "rapport.html").exists()
        msg = f'<p class="erreur" role="alert">{e(erreur)}</p>' if erreur else ""
        if not existe:
            corps = (f'<section class="carte"><h1>Rapport de remise</h1>{msg}'
                     '<p>Le rapport dit au client ce qui a été installé, où sont ses accès et quoi faire ensuite. '
                     'Les mots de passe générés sont placés dans un fichier chiffré, à remettre en main propre.</p>'
                     f'<form method="post" action="/rapport">{csrf(row)}<p class="actions"><button type="submit">Produire le rapport</button></p></form></section>')
            return page(corps, row, 5, titre="Rapport")
        cle = (cons.home / "rapports" / "remise.key").exists()
        remise = ""
        if cle:
            remise = ('<section class="carte"><h2>Remettre les accès au client</h2><ol class="simple">'
                      '<li><a href="/remise/coffre" download>Télécharger le coffre chiffré (remise.age)</a></li>'
                      '<li><a href="/remise/cle" download>Télécharger la clé du coffre (remise.key)</a></li>'
                      '<li>Remettez ces deux fichiers en main propre, par exemple sur une clé USB, à la personne responsable.</li></ol>'
                      f'<form method="post" action="/remise/confirmer">{csrf(row)}'
                      '<label class="case important"><input type="checkbox" name="remis" value="1" required> '
                      'J’ai remis les deux fichiers au client. L’assistant peut effacer sa copie des mots de passe.</label>'
                      '<p class="actions"><button type="submit">Confirmer la remise</button></p></form></section>')
        else:
            remise = '<div class="succes">Remise confirmée : l’assistant ne garde plus aucun mot de passe du client.</div>'
        corps = (f'<section class="carte"><h1>Rapport de remise</h1>{msg}'
                 '<p class="actions"><a class="bouton" href="/rapport/voir" target="_blank" rel="noopener">Ouvrir le rapport</a> '
                 '<a class="bouton secondaire" href="/rapport/json" download>Télécharger (JSON)</a></p>'
                 '<p>Pour l’imprimer ou l’enregistrer en PDF, ouvrez-le puis utilisez « Imprimer » dans le navigateur.</p></section>'
                 f'{remise}<p class="actions"><a class="bouton" href="/etape/6">Terminer l’intervention</a></p>')
        return page(corps, row, 5, titre="Rapport")

    def vue_fin(row: dict, message: str = "", erreur: str = "") -> HTMLResponse:
        from p4i.flow import logiciels

        flow = cons.flow()
        try:
            liste = [l for l in logiciels(flow, cons.plateforme) if l["etat"] in {"installe", "partiel"}]
        finally:
            flow.state.close()
        msg = (f'<div class="succes" role="status">{e(message)}</div>' if message else "") + (
            f'<p class="erreur" role="alert">{e(erreur)}</p>' if erreur else "")
        options = "".join(f'<option value="{e(l["cle"])}">{e(l["nom"])}</option>' for l in liste)
        desinst = ('<p>Aucun logiciel installé par Point4 sur cet ordinateur.</p>' if not liste else
                   f'<form method="post" action="/desinstaller">{csrf(row)}'
                   f'<label>Logiciel<select name="cle" required>{options}</select></label>'
                   '<label class="libre">Pour confirmer, retapez le nom exact du logiciel<input name="confirmation" autocomplete="off" required></label>'
                   '<p class="actions"><button class="danger" type="submit">Désinstaller ce logiciel</button></p></form>')
        retrait = {
            "windows": "Paramètres → Applications → « Point4 Installer » → Désinstaller.",
            "macos": "Demandez à l’opérateur Point4 : le retrait du paquet demande le Terminal.",
            "linux": "Commande : sudo apt remove point4-installer.",
        }[cons.plateforme]
        corps = (
            f'{msg}<section class="carte"><h1>Fin de l’intervention</h1>'
            '<p>Le client garde le rapport et tous ses logiciels. Il reste à retirer l’agent Point4 de cet ordinateur.</p></section>'
            f'<section class="carte"><h2>Désinstaller un logiciel</h2><p>Seulement si le client le demande. Ses données peuvent être perdues.</p>{desinst}</section>'
            '<section class="carte"><h2>Retirer l’agent Point4</h2>'
            '<p>Efface les clés, le cache et les fichiers de travail de l’agent. Le rapport est conservé.</p>'
            f'<form method="post" action="/retirer-agent">{csrf(row)}'
            '<label class="libre">Pour confirmer, tapez <code>RETIRER</code><input name="confirmation" autocomplete="off" required></label>'
            '<p class="actions"><button class="danger" type="submit">Retirer l’agent</button></p></form>'
            f'<p class="discret">Ensuite, pour enlever le programme lui-même : {e(retrait)}</p></section>'
        )
        return page(corps, row, 6, titre="Fin")

    # --- actions -------------------------------------------------------------
    @app.post("/ordonnance")
    async def charger(request: Request):
        row, form, refus = await exiger(request)
        if refus:
            return refus
        if cons.a_intervention():
            return vue_ordonnance(row, "Une intervention est déjà en cours. Rangez-la d’abord.")
        fichier = form.get("fichier")
        if not isinstance(fichier, (UploadFile,)) and not hasattr(fichier, "read"):
            return vue_ordonnance(row, "Aucun fichier reçu.")
        brut = await fichier.read()
        if len(brut) > 1_000_000:
            return vue_ordonnance(row, "Ce fichier est trop gros pour être une ordonnance.")
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "ordonnance.json"
            chemin.write_bytes(brut)
            flow = cons.flow()
            try:
                flow.importer(chemin)
            except json.JSONDecodeError:
                return vue_ordonnance(row, "Ce fichier n’est pas une ordonnance lisible (JSON invalide).")
            except Exception as exc:
                import jsonschema

                if isinstance(exc, jsonschema.ValidationError):
                    return vue_ordonnance(row, f"Ce fichier n’est pas une ordonnance Point4 valide : {exc.message}")
                raise
            finally:
                flow.state.close()
        cons.sauver_prefs(verifie=False, exclus=[], installe=False)
        cons.travail = {"actif": False, "statut": "", "message": "", "etape": "", "fin": ""}
        return RedirectResponse("/etape/2", status_code=303)

    @app.post("/nouvelle")
    async def nouvelle(request: Request):
        row, form, refus = await exiger(request)
        if refus:
            return refus
        if cons.travail["actif"]:
            return vue_ordonnance(row, "Impossible pendant une installation.")
        if form.get("ok") != "1":
            return vue_ordonnance(row, "Cochez la case pour confirmer.")
        cons.archiver()
        cons.travail = {"actif": False, "statut": "", "message": "", "etape": "", "fin": ""}
        return RedirectResponse("/etape/1", status_code=303)

    async def _verifie(request: Request):
        row, form, refus = await exiger(request)
        if refus:
            return refus
        if form.get("accord") != "1":
            return vue_verification(row, "Cochez la case pour confirmer que la liste a été vérifiée avec le client.")
        from p4i.flow import logiciels

        flow = cons.flow()
        try:
            toutes = [l["cle"] for l in logiciels(flow, cons.plateforme) if l["etat"] != "sans_recette"]
            flow._audit().append("plan_approuve", {"par": "console", "garder": form.getlist("garder")})
        finally:
            flow.state.close()
        garder = set(form.getlist("garder"))
        cons.sauver_prefs(verifie=True, exclus=sorted(set(toutes) - garder))
        return RedirectResponse("/etape/3", status_code=303)

    @app.post("/verifie")
    async def verifie(request: Request):
        return await _verifie(request)

    @app.post("/plan")
    async def plan_compat(request: Request):
        # Ancienne route : approbation du plan entier.
        row, form, refus = await exiger(request)
        if refus:
            return refus
        return page("<section class=\"carte\"><p>Utilisez l’étape « Vérification » pour approuver le plan.</p>"
                    "<p><a class=\"bouton\" href=\"/etape/2\">Aller à la vérification</a></p></section>", row, 2)

    @app.post("/reponses")
    async def repondre(request: Request):
        row, form, refus = await exiger(request)
        if refus:
            return refus
        flow = cons.flow()
        erreurs: dict[str, str] = {}
        try:
            plan = cons.plan(flow)
            exclus = set(cons.prefs().get("exclus") or [])
            for q in plan.questions:
                if q.get("recette") in exclus:
                    continue
                option = str(form.get(f"opt-{q['id']}") or "")
                texte = str(form.get(f"txt-{q['id']}") or "").strip()
                valides = {o["id"] for o in q.get("options") or []}
                if option and option not in valides:
                    erreurs[q["id"]] = "Choix inconnu."
                    continue
                if q.get("irreversible"):
                    if option == "non":
                        pass
                    elif texte != q["etape"]:
                        erreurs[q["id"]] = "Le texte retapé ne correspond pas : l’étape restera en attente."
                        continue
                    else:
                        option = option or "oui"
                elif q.get("options") and not option:
                    erreurs[q["id"]] = "Choisissez une réponse."
                    continue
                elif q.get("cle_param") and not texte and not option:
                    erreurs[q["id"]] = "Cette information est nécessaire."
                    continue
                valeur = {"option": option, "texte": texte}
                if q["id"].startswith("q-port-") and option == "b":
                    # « Annuler cette recette » : le logiciel est écarté, comme décoché à l'étape 2.
                    exclus_maj = set(cons.prefs().get("exclus") or []) | {q["recette"]}
                    cons.sauver_prefs(exclus=sorted(exclus_maj))
                flow.state.repondre(flow.intervention, q["id"], valeur)
                flow._audit().append("reponse", {"question": q["id"], "option": option, "via": "console"})
        finally:
            flow.state.close()
        if erreurs:
            return vue_questions(row, erreurs)
        return RedirectResponse("/etape/4", status_code=303)

    @app.post("/installer")
    async def installer(request: Request):
        row, form, refus = await exiger(request)
        if refus:
            return refus
        cons.lancer_installation()
        return RedirectResponse("/etape/4", status_code=303)

    @app.get("/api/etat")
    def api_etat(request: Request):
        row = session_of(request)
        if not row:
            return JSONResponse({"detail": "auth"}, status_code=401, headers=_headers())
        t = dict(cons.travail)
        if not t["actif"] and t.get("statut") == "termine":
            cons.sauver_prefs(installe=True)
        return JSONResponse({"travail": t, "etapes": cons.etat_etapes()}, headers=_headers())

    @app.post("/rapport")
    async def rapport(request: Request):
        row, form, refus = await exiger(request)
        if refus:
            return refus
        flow = cons.flow()
        try:
            flow._lire_id()
            flow.remettre(cons.plateforme, flow.ordonnance()["client"]["nom"])
        except Exception as exc:
            return vue_rapport(row, f"Le rapport n’a pas pu être produit : {exc}")
        finally:
            flow.state.close()
        return RedirectResponse("/etape/5", status_code=303)

    def _fichier(request: Request, nom: str, media: str, telecharger: bool) -> Response:
        row = session_of(request)
        if not row:
            return RedirectResponse("/", status_code=303)
        path = cons.home / "rapports" / nom
        if not path.is_file():
            return Response("absent", status_code=404, headers=_headers())
        disp = "attachment" if telecharger else "inline"
        h = {**_headers(), "Content-Disposition": f'{disp}; filename="{nom}"'}
        if nom == "rapport.html":
            # Le rapport porte son propre style : CSP propre à ce document, toujours sans script.
            h["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'none'"
        return FileResponse(path, media_type=media, headers=h)

    @app.get("/rapport/voir")
    def rapport_voir(request: Request):
        return _fichier(request, "rapport.html", "text/html", False)

    @app.get("/rapport/json")
    def rapport_json(request: Request):
        return _fichier(request, "rapport.json", "application/json", True)

    @app.get("/remise/coffre")
    def remise_coffre(request: Request):
        return _fichier(request, "remise.age", "application/octet-stream", True)

    @app.get("/remise/cle")
    def remise_cle(request: Request):
        row = session_of(request)
        if row:
            flow = cons.flow()
            try:
                flow._audit().append("remise_cle_telechargee", {"via": "console"})
            finally:
                flow.state.close()
        return _fichier(request, "remise.key", "application/octet-stream", True)

    @app.post("/remise/confirmer")
    async def remise_confirmer(request: Request):
        row, form, refus = await exiger(request)
        if refus:
            return refus
        if form.get("remis") != "1":
            return vue_rapport(row, "Cochez la case pour confirmer la remise.")
        flow = cons.flow()
        try:
            flow._lire_id()
            flow.confirmer_remise()
        finally:
            flow.state.close()
        return RedirectResponse("/etape/5", status_code=303)

    @app.post("/desinstaller")
    async def desinstaller(request: Request):
        row, form, refus = await exiger(request)
        if refus:
            return refus
        if cons.travail["actif"]:
            return vue_fin(row, erreur="Une installation est en cours.")
        from p4i.elevation import ElevationLocale
        from p4i.flow import desinstaller_logiciel
        from p4i.runner import SubprocessRunner

        runner = cons.runner_factory() if cons.runner_factory else SubprocessRunner()
        elev = cons.elevateur_factory(runner) if cons.elevateur_factory else ElevationLocale(runner, cons.plateforme)
        flow = cons.flow()
        try:
            bilan = desinstaller_logiciel(flow, str(form.get("cle") or ""), cons.plateforme, runner,
                                          str(form.get("confirmation") or ""), elevateur=elev)
        finally:
            flow.state.close()
        if bilan["statut"] == "desinstalle":
            cons.sauver_prefs(installe=False)
            return vue_fin(row, message=bilan["message"])
        return vue_fin(row, erreur=bilan["message"])

    @app.post("/retirer-agent")
    async def retirer_agent(request: Request):
        row, form, refus = await exiger(request)
        if refus:
            return refus
        if str(form.get("confirmation") or "").strip() != "RETIRER":
            return vue_fin(row, erreur="Tapez RETIRER en majuscules pour confirmer.")
        if cons.travail["actif"]:
            return vue_fin(row, erreur="Une installation est en cours.")
        from p4i.uninstall import desinstaller as retirer

        flow = cons.flow()
        try:
            flow._lire_id()
            flow._audit().append("retrait_agent", {"via": "console"})
        except RuntimeError:
            pass
        finally:
            flow.state.close()
        bilan = retirer(cons.home, appliquer=True, conserver_rapport=cons.home / "rapports",
                        plateforme=cons.plateforme, home=cons.home, inclure_systeme=False)
        sessions.clear()
        corps = ('<section class="carte"><h1>Agent retiré</h1>'
                 f'<p>Éléments effacés : {e(", ".join(bilan["retires"]) or "aucun")}.</p>'
                 f'<p>Le rapport est conservé dans : <code>{e(cons.home / "rapports")}</code></p>'
                 '<p>Vous pouvez fermer cette page.</p></section>')
        if app.state.arret:
            threading.Timer(2.0, app.state.arret).start()
        return page(corps, None, None, titre="Agent retiré")

    @app.post("/quitter")
    async def quitter(request: Request):
        row, form, refus = await exiger(request)
        if refus:
            return refus
        if cons.travail["actif"]:
            return page('<section class="carte"><p class="erreur">Une installation est en cours : attendez la fin avant de fermer.</p>'
                        '<p><a class="bouton" href="/etape/4">Revenir</a></p></section>', row, 4)
        sessions.clear()
        if app.state.arret:
            threading.Timer(1.0, app.state.arret).start()
        return page('<section class="carte"><h1>Assistant fermé</h1><p>Vous pouvez fermer cette page. '
                    'Pour reprendre, relancez « Point4 » : l’intervention reprendra où elle s’est arrêtée.</p></section>', None, None)

    @app.post("/commande-hors-recette")
    async def hors_recette(request: Request):
        row, form, refus = await exiger(request)
        if refus:
            return refus
        from p4i.blacklist import check_command
        from p4i.redactor import Redactor

        script = str(form.get("script") or "")
        oui = str(form.get("oui") or "")
        montre = Redactor().masquer(script)
        verdict = check_command(script)
        if not verdict.ok:
            return page(f'<section class="carte"><pre>{e(montre)}</pre><p class="erreur">Refusé par la liste noire : {e(verdict.raison)}</p></section>', row, None, status=400)
        if oui != "oui":
            return page(f'<section class="carte"><pre>{e(montre)}</pre><p>En attente d’un oui explicite. Pas de valeur par défaut.</p></section>', row, None)
        # Une commande hors recette n'est jamais exécutée depuis la console (DEC-043).
        flow = cons.flow()
        try:
            flow._lire_id()
            flow._audit().append("hors_recette_proposee", {"commande": montre})
        except RuntimeError:
            pass
        finally:
            flow.state.close()
        return page(f'<section class="carte"><pre>{e(montre)}</pre><p>Proposition consignée au journal. '
                    'Elle n’est pas exécutée : seul l’opérateur Point4 peut l’appliquer, par une recette.</p></section>', row, None)

    return app


def servir(
    host: str = "127.0.0.1",
    port: int = 8765,
    wg_ip: str | None = None,
    home: str | Path = "var",
    plateforme: str | None = None,
    afficher_code: bool = False,
    au_demarrage=None,
    inactivite: int = 3600,
) -> None:
    """Lance la console. S'arrête seule après `inactivite` secondes sans requête ni installation."""
    assert_bind_host(host, wg_ip)
    import uvicorn

    serveur_ref: dict = {}

    def arret():
        if "s" in serveur_ref:
            serveur_ref["s"].should_exit = True

    app = create_app(Path(home), plateforme=plateforme, arret=arret)
    if afficher_code:
        print(f"Console Point4 : http://{host}:{port}/  — code d'appairage à usage unique : {app.state.code}", flush=True)
    config = uvicorn.Config(app, host=host, port=port, log_level="warning")
    serveur = uvicorn.Server(config)
    serveur_ref["s"] = serveur
    cons: Console = app.state.console

    def veille():
        while not serveur.should_exit:
            time.sleep(15)
            if not cons.travail["actif"] and time.time() - cons.dernier_acces > inactivite:
                serveur.should_exit = True

    threading.Thread(target=veille, daemon=True).start()
    if au_demarrage:
        def attendre():
            while not serveur.started:
                time.sleep(0.1)
            au_demarrage()

        threading.Thread(target=attendre, daemon=True).start()
    serveur.run()


if __name__ == "__main__":
    servir()
