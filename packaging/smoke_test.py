"""Essai rapide des exécutables gelés ou installés (build.yml).

Usage : python packaging/smoke_test.py <dossier contenant p4i[.exe]> <plateforme>
Vérifie : lint des recettes, import d'ordonnance, plan simulé, p4i-service --once,
catalogue signé. Ne lance aucune installation réelle.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

DEPOT = Path(__file__).resolve().parents[1]
EXEMPLE = {"linux": "ordonnance-linux.json", "windows": "ordonnance-poste.json", "macos": "ordonnance-poste.json"}


def lancer(binaire: Path, *args: str) -> str:
    res = subprocess.run([str(binaire), *args], capture_output=True, timeout=300)
    sortie, erreur = _texte(res.stdout), _texte(res.stderr)
    print(f"$ {binaire.name} {' '.join(args)}\n{sortie}{erreur}")
    if res.returncode != 0:
        raise SystemExit(f"échec ({res.returncode}) : {binaire.name} {' '.join(args)}")
    return sortie


def _texte(octets: bytes) -> str:
    # UTF-8 sous Linux et macOS, page de code locale sous Windows.
    try:
        return octets.decode("utf-8")
    except UnicodeDecodeError:
        return octets.decode("cp1252", errors="replace")


def main() -> int:
    dossier, plateforme = Path(sys.argv[1]), sys.argv[2]
    ext = ".exe" if sys.platform == "win32" else ""
    p4i = dossier / f"p4i{ext}"
    with tempfile.TemporaryDirectory() as home:
        assert "conformes" in lancer(p4i, "recipes", "lint")
        lancer(p4i, "--home", home, "import", str(DEPOT / "examples" / EXEMPLE[plateforme]))
        sortie = lancer(p4i, "--home", home, "plan", "--plateforme", plateforme, "--dry-run")
        assert "aucune commande" in sortie
        lancer(dossier / f"p4i-service{ext}", "--home", home, "--once")
        lancer(dossier / f"p4i-priv{ext}", "--help")
        lancer(p4i, "catalog", "build", "--out", str(Path(home) / "catalogue"))
    print("essai rapide : OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
