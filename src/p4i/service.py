"""Démon p4i-service. Sous Linux il tourne avec l'utilisateur non privilégié p4i.

Les étapes privilégiées ne sont pas exécutées ici : elles passent par p4i-priv
via sudoers (NOPASSWD limité à ce seul binaire).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from p4i.flow import Flow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="p4i-service")
    parser.add_argument("--home", default="/var/lib/p4i")
    parser.add_argument("--once", action="store_true", help="Une reprise puis sortie (tests).")
    ns = parser.parse_args(argv)
    home = Path(ns.home)
    if not (home / "etat.sqlite").exists():
        print("aucune intervention à reprendre")
        return 0
    flow = Flow(home)
    flow._lire_id()
    # La reprise ne marque pas les étapes « en cours » comme réussies.
    rows = flow.state.db.execute(
        "SELECT id, statut FROM etape WHERE intervention=?", (flow.intervention,)
    ).fetchall()
    en_cours = [r["id"] for r in rows if r["statut"] == "en_cours"]
    print("reprise", ",".join(en_cours) if en_cours else "rien")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
