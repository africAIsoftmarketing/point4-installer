"""Dossier de travail par défaut de l'assistant (DEC-042).

L'assistant tourne avec les droits de la personne connectée (l'élévation est
demandée étape par étape) : son dossier de travail est donc dans le profil.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def home_par_defaut() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Point4" / "p4i"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Point4" / "p4i"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "point4" / "p4i"


def plateforme_courante() -> str:
    return {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
