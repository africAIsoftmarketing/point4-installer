"""CLI p4i. Les messages sont en français. --lang en bascule vers l'anglais."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from p4i.audit import verify
from p4i.flow import Flow
from p4i.i18n import t
from p4i.runner import FakeFS, RealFS, SubprocessRunner


def _flow(ns) -> Flow:
    return Flow(Path(ns.home))


def _sorties_robustes() -> None:
    """Sous Windows, une sortie redirigée est en cp1252 : un caractère hors
    table ne doit pas faire échouer une commande (DEC-037)."""
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _sorties_robustes()
    parser = argparse.ArgumentParser(prog="p4i")
    parser.add_argument("--home", default="var")
    parser.add_argument("--lang", default="fr")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_imp = sub.add_parser("import")
    p_imp.add_argument("fichier")

    p_plan = sub.add_parser("plan")
    p_plan.add_argument("--plateforme", default="linux")
    p_plan.add_argument("--dry-run", action="store_true")

    p_apply = sub.add_parser("apply")
    p_apply.add_argument("--plateforme", default="linux")
    p_apply.add_argument("--reponses", default="")
    p_apply.add_argument("--approuver-plan", action="store_true")
    p_apply.add_argument("--dry-run", action="store_true")
    p_apply.add_argument(
        "--racine-fs",
        default="",
        help="Bac à sable : écrit les fichiers des recettes sous ce dossier au lieu du vrai système (tests).",
    )
    p_apply.add_argument(
        "--sans-elevation",
        action="store_true",
        help="Évalue p4i-priv dans ce processus, sans invite (processus déjà administrateur, tests).",
    )
    p_apply.add_argument("--exclure", action="append", default=[], help="Clé d'outil à ne pas installer (répétable).")

    p_logi = sub.add_parser("logiciels", help="Logiciels de l'ordonnance et leur état.")
    p_logi.add_argument("--plateforme", default="linux")

    p_des = sub.add_parser("uninstall", help="Désinstaller un logiciel du client (approbation renforcée).")
    p_des.add_argument("--logiciel", required=True)
    p_des.add_argument("--plateforme", default="linux")
    p_des.add_argument("--confirmer", default="", help="Nom du logiciel retapé exactement. Sans lui : aperçu seulement.")

    p_cons = sub.add_parser("console", help="Console web sur 127.0.0.1 (ou l'IP wg-p4i).")
    p_cons.add_argument("--hote", default="127.0.0.1")
    p_cons.add_argument("--port", type=int, default=8765)
    p_cons.add_argument("--wg-ip", default="")
    p_cons.add_argument("--plateforme", default="")

    p_ass = sub.add_parser("assistant", help="Ouvre l'assistant de l'évaluateur dans le navigateur.")
    p_ass.add_argument("--port", type=int, default=8765)
    p_ass.add_argument("--sans-navigateur", action="store_true")

    p_audit = sub.add_parser("audit")
    p_audit.add_argument("action", choices=["verify"])

    p_un = sub.add_parser("uninstall-agent")
    p_un.add_argument("--root", default="")
    p_un.add_argument("--appliquer", action="store_true")
    p_un.add_argument("--plateforme", default="")

    sub.add_parser("inventory")

    p_cat = sub.add_parser("catalog")
    p_cat.add_argument("action", choices=["build"])
    p_cat.add_argument("--out", default="dist/catalog")

    p_bun = sub.add_parser("bundle")
    p_bun.add_argument("action", choices=["create"])
    p_bun.add_argument("--ordonnance", required=True)
    p_bun.add_argument("--out", default="dist/bundle.tar")

    p_lint = sub.add_parser("recipes")
    p_lint.add_argument("action", choices=["lint"])
    p_lint.add_argument("--strict", action="store_true")

    ns = parser.parse_args(argv)
    lang = ns.lang
    if ns.cmd == "import":
        flow = _flow(ns)
        doc = flow.importer(Path(ns.fichier))
        print(t("importe", lang, client=doc["client"]["nom"], id=flow.intervention))
        return 0
    if ns.cmd == "plan":
        flow = _flow(ns)
        flow._lire_id()
        plan = flow.preparer_plan(ns.plateforme)
        for ligne in plan.commandes_seches():
            print(ligne)
        for a in plan.avertissements:
            print(t("avertissement", lang, msg=a), file=sys.stderr)
        if ns.dry_run:
            print(t("dry", lang))
        print(t("questions", lang, n=len(plan.questions)))
        return 0
    if ns.cmd == "apply":
        flow = _flow(ns)
        flow._lire_id()
        reponses = {}
        params = {}
        if ns.reponses:
            blob = json.loads(Path(ns.reponses).read_text(encoding="utf-8"))
            reponses = blob.get("reponses") or {}
            params = blob.get("params") or {}
        runner = SubprocessRunner()
        # DEC-038 : les fichiers des recettes vont au vrai système, sauf bac à sable explicite.
        fs = FakeFS(Path(ns.racine_fs)) if ns.racine_fs else RealFS()
        elevateur = None
        if not ns.sans_elevation and not ns.dry_run:
            from p4i.elevation import ElevationLocale

            elevateur = ElevationLocale(runner, plateforme=ns.plateforme)
        _plan, result = flow.appliquer(
            ns.plateforme,
            runner,
            fs,
            reponses,
            params,
            ns.approuver_plan,
            dry_run=ns.dry_run,
            elevateur=elevateur,
            exclus=set(ns.exclure),
        )
        print(result.statut, result.message)
        return 0 if result.statut in {"termine", "sec"} else 10
    if ns.cmd == "audit":
        flow = _flow(ns)
        pub = (Path(ns.home) / "audit.pub").read_text(encoding="utf-8").strip()
        ok, msg = verify(Path(ns.home) / "audit.jsonl", pub)
        print(msg)
        return 0 if ok else 2
    if ns.cmd == "inventory":
        from p4i.inventory import inventaire_local

        print(json.dumps(inventaire_local(), ensure_ascii=False, indent=2))
        return 0
    if ns.cmd == "recipes":
        from p4i.recipes import lint, lister

        code = 0
        for (cle, pf), data in sorted(lister().items()):
            errs = lint(data, strict_integrite=ns.strict)
            if errs:
                code = 1
                print(f"{cle}/{pf}: {', '.join(errs)}")
        if code == 0:
            print(t("lint_ok", lang))
        return code
    if ns.cmd == "catalog":
        from p4i.catalog import build

        path = build(Path(ns.out))
        print(path)
        return 0
    if ns.cmd == "bundle":
        from p4i.bundle import creer

        path = creer(Path(ns.ordonnance), Path(ns.out))
        print(path)
        return 0
    if ns.cmd == "uninstall-agent":
        from p4i.uninstall import desinstaller

        root = Path(ns.root) if ns.root else Path(ns.home) / "fs"
        rapport = desinstaller(
            root,
            appliquer=ns.appliquer,
            conserver_rapport=Path(ns.home) / "rapports",
            plateforme=ns.plateforme or None,
            home=Path(ns.home),
        )
        print(json.dumps(rapport, ensure_ascii=False, indent=2))
        return 0
    if ns.cmd == "logiciels":
        from p4i.flow import logiciels

        print(json.dumps(logiciels(_flow(ns), ns.plateforme), ensure_ascii=False, indent=2))
        return 0
    if ns.cmd == "uninstall":
        from p4i.elevation import ElevationLocale
        from p4i.flow import desinstaller_logiciel

        runner = SubprocessRunner()
        bilan = desinstaller_logiciel(
            _flow(ns),
            ns.logiciel,
            ns.plateforme,
            runner,
            ns.confirmer,
            elevateur=ElevationLocale(runner, plateforme=ns.plateforme),
            appliquer=bool(ns.confirmer),
        )
        print(json.dumps(bilan, ensure_ascii=False, indent=2))
        return 0 if bilan["statut"] in {"desinstalle", "apercu"} else 3
    if ns.cmd == "console":
        from p4i.console import servir

        servir(ns.hote, ns.port, wg_ip=ns.wg_ip or None, home=ns.home, plateforme=ns.plateforme or None, afficher_code=True)
        return 0
    if ns.cmd == "assistant":
        from p4i.assistant import lancer

        home = Path(ns.home) if ns.home != "var" else None
        return lancer(port=ns.port, home=home, ouvrir=not ns.sans_navigateur)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
