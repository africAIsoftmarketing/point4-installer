"""p4i-priv : unique entrée privilégiée (B1).

Revérifie, dans l'ordre : la liste noire, puis la signature de recette OU
l'approbation de l'opérateur, puis seulement exécute l'argv exact.
Aucun mot de passe n'est lu ni stocké.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass

from p4i.blacklist import Verdict, check_command, derogation_valide
from p4i.runner import Result
from p4i.signing import verify as verify_minisign


@dataclass
class PrivRequest:
    etape: str
    argv: list[str]
    recette_canon: str | None = None
    signature_recette: str | None = None
    cle_publique: str | None = None
    approbation: str | None = None
    derogation: str | None = None

    def to_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False)


def jeton_attendu(etape: str, argv: list[str], sel: str) -> str:
    import hashlib

    return hashlib.sha256(f"{sel}|{etape}|{json.dumps(argv, ensure_ascii=False)}".encode()).hexdigest()


def evaluer(req: PrivRequest) -> Verdict:
    listed = check_command(req.argv)
    if not listed.ok:
        if not derogation_valide(req.derogation or "", req.etape):
            return Verdict(False, f"liste noire : {listed.raison}")
    signed = False
    if req.recette_canon and req.signature_recette and req.cle_publique:
        signed = verify_minisign(req.recette_canon.encode("utf-8"), req.signature_recette, req.cle_publique)
    approved = False
    if req.approbation:
        approved = req.approbation == jeton_attendu(req.etape, req.argv, "p4i-approval")
    if not signed and not approved:
        return Verdict(False, "ni signature de recette ni approbation valides")
    return Verdict(True)


def executer(req: PrivRequest, runner) -> Result:
    verdict = evaluer(req)
    if not verdict.ok:
        return Result(126, "", verdict.raison)
    return runner.run(req.argv, timeout=600)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="p4i-priv")
    parser.add_argument("action", choices=["run"])
    parser.add_argument("--request", required=True)
    parser.add_argument(
        "--resultat",
        default="",
        help="Fichier JSON où écrire code, stdout, stderr (élévation UAC ou osascript, sans console capturable).",
    )
    ns = parser.parse_args(argv)
    data = json.loads(open(ns.request, encoding="utf-8").read())
    req = PrivRequest(**data)
    from p4i.runner import SubprocessRunner

    result = executer(req, SubprocessRunner())
    if ns.resultat:
        with open(ns.resultat, "w", encoding="utf-8") as f:
            json.dump({"code": result.code, "stdout": result.stdout, "stderr": result.stderr}, f, ensure_ascii=False)
    sys.stderr.write(result.stderr or "")
    sys.stdout.write(result.stdout or "")
    return result.code


if __name__ == "__main__":
    raise SystemExit(main())
