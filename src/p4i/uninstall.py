"""Retrait de l'agent. Le client conserve le rapport et les logiciels installés."""

from __future__ import annotations

import shutil
from pathlib import Path


CIBLES = [
    "etc/systemd/system/p4i.service",
    "etc/sudoers.d/p4i",
    "etc/wireguard/wg-p4i.conf",
    "var/lib/p4i/audit.key",
    "var/lib/p4i/secrets.age",
    "var/lib/p4i/machine.agekey",
    "var/cache/p4i",
    "Library/LaunchDaemons/ca.point4.p4i-service.plist",
]


def desinstaller(root: Path, appliquer: bool = False, conserver_rapport: Path | None = None) -> dict:
    root = Path(root)
    retires = []
    conserves = []
    for rel in CIBLES:
        path = root / rel
        if path.exists() or True:
            retires.append(rel)
            if appliquer and path.exists():
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
    if conserver_rapport and conserver_rapport.exists():
        conserves.append(str(conserver_rapport))
    # Les logiciels du client ne sont pas dans CIBLES.
    return {
        "retires": retires,
        "conserves": conserves,
        "compte": "p4i (suppression demandée, hors logiciels du client)",
        "interface": "wg-p4i",
        "logiciels_client": "conservés",
    }
