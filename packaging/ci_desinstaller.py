"""CI : désinstalle chaque logiciel installé, dans l'ordre inverse (M2, M3).

Usage : python packaging/ci_desinstaller.py <home> <plateforme>
La confirmation passée est la clé de l'outil, comme un opérateur qui la retape.
"""
from __future__ import annotations

import sys
from pathlib import Path

from p4i.elevation import ElevationLocale
from p4i.flow import Flow, desinstaller_logiciel, logiciels
from p4i.runner import SubprocessRunner


def main() -> int:
    home, plateforme = Path(sys.argv[1]), sys.argv[2]
    runner = SubprocessRunner()
    code = 0
    for l in reversed(logiciels(Flow(home), plateforme)):
        if l["etat"] not in {"installe", "partiel"}:
            continue
        bilan = desinstaller_logiciel(Flow(home), l["cle"], plateforme, runner, l["cle"],
                                      elevateur=ElevationLocale(runner, plateforme))
        print(f"{l['cle']}: {bilan['statut']} — {bilan['message']}")
        if bilan["statut"] != "desinstalle":
            code = 1
    restants = [l["cle"] for l in logiciels(Flow(home), plateforme) if l["etat"] == "installe"]
    print("encore installés :", restants or "aucun")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
