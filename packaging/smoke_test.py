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


def essai_assistant(p4i: Path, home: Path) -> None:
    """La console démarre, sert ses fichiers statiques et demande l'appairage."""
    import time
    import urllib.request

    port = 8799
    proc = subprocess.Popen([str(p4i), "--home", str(home), "assistant", "--port", str(port), "--sans-navigateur"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/sante", timeout=1) as r:
                    if b"p4i-console" in r.read():
                        break
            except OSError:
                time.sleep(0.5)
        else:
            raise SystemExit("échec : la console de l'assistant n'a pas démarré")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/static/style.css", timeout=5) as r:
            assert b"--pin" in r.read(), "feuille de style absente de l'exécutable gelé"
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
            assert "Appairage" in r.read().decode("utf-8")
        assert list((home / "appairage").iterdir()), "aucun code d'appairage déposé"
        print("assistant : console démarrée, fichiers statiques servis, appairage exigé")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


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
        essai_assistant(p4i, Path(home) / "assistant")
    print("essai rapide : OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
