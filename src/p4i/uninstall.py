"""Retrait de l'agent. Le client conserve le rapport et les logiciels installés.

Les binaires et raccourcis appartiennent au paquet (.deb, .rpm, MSI, .pkg) :
leur retrait passe par le gestionnaire de paquets. Ici on retire ce que
l'agent a créé pendant l'intervention : clés, secrets, cache, configuration
système et interface d'accès distant (DEC-039).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path


# Chemins relatifs à la racine du système (« / » ou « C:\ »).
CIBLES_SYSTEME = {
    "linux": [
        "etc/systemd/system/p4i.service",
        "etc/sudoers.d/p4i",
        "etc/wireguard/wg-p4i.conf",
        "var/lib/p4i/audit.key",
        "var/lib/p4i/secrets.age",
        "var/lib/p4i/machine.agekey",
        "var/cache/p4i",
    ],
    "macos": [
        "Library/LaunchDaemons/ca.point4.p4i-service.plist",
        "usr/local/etc/wireguard/wg-p4i.conf",
        "var/lib/p4i/audit.key",
        "var/lib/p4i/secrets.age",
        "var/lib/p4i/machine.agekey",
        "var/cache/p4i",
    ],
    "windows": [
        "ProgramData/Point4/p4i/audit.key",
        "ProgramData/Point4/p4i/secrets.age",
        "ProgramData/Point4/p4i/machine.agekey",
        "ProgramData/Point4/p4i/cache",
        # Emplacement du tunnel WireGuard sous Windows : A_VERIFIER (DEC-039).
    ],
}

# Fichiers de l'agent dans son dossier de travail, quel que soit le système.
CIBLES_TRAVAIL = ["audit.key", "secrets.age", "machine.agekey", "rapports/remise.key", "fs", "appairage", "console.json"]

# Compatibilité : ancienne liste unique (Linux + macOS).
CIBLES = CIBLES_SYSTEME["linux"] + ["Library/LaunchDaemons/ca.point4.p4i-service.plist"]


def plateforme_courante() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def desinstaller(
    root: Path,
    appliquer: bool = False,
    conserver_rapport: Path | None = None,
    plateforme: str | None = None,
    home: Path | None = None,
    inclure_systeme: bool = True,
) -> dict:
    """Retire l'agent. Sans « appliquer », dresse seulement la liste."""
    root = Path(root)
    plateforme = plateforme or plateforme_courante()
    chemins: list[tuple[str, Path]] = []
    if inclure_systeme:
        chemins = [(rel, root / rel) for rel in CIBLES_SYSTEME[plateforme]]
    if inclure_systeme and plateforme == "linux":
        # Compatibilité avec la liste historique, qui mêlait les deux systèmes.
        rel = "Library/LaunchDaemons/ca.point4.p4i-service.plist"
        chemins.append((rel, root / rel))
    if home is not None:
        chemins += [(f"<travail>/{rel}", Path(home) / rel) for rel in CIBLES_TRAVAIL]

    retires: list[str] = []
    absents: list[str] = []
    for nom, path in chemins:
        if not path.exists():
            absents.append(nom)
            continue
        retires.append(nom)
        if appliquer:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
    conserves = []
    if conserver_rapport and Path(conserver_rapport).exists():
        conserves.append(str(conserver_rapport))
    # Les logiciels du client ne sont jamais dans ces listes.
    return {
        "plateforme": plateforme,
        "applique": appliquer,
        "retires" if appliquer else "a_retirer": retires,
        "absents": absents,
        "conserves": conserves,
        "compte": "p4i (supprimé par le retrait du paquet, hors logiciels du client)",
        "interface": "wg-p4i",
        "logiciels_client": "conservés",
    }
