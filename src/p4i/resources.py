"""Où trouver recettes/ et schemas/ (DEC-030).

Trois cas, dans cet ordre :
1. exécutable gelé par PyInstaller : sys._MEIPASS contient recipes/ et schemas/ ;
2. dépôt de développement (pip install -e) : racine du dépôt ;
3. wheel installé : p4i/_data/ contient recipes/ et schemas/.
"""

from __future__ import annotations

import sys
from pathlib import Path

_ICI = Path(__file__).resolve().parent


def _complet(base: Path) -> bool:
    return (base / "recipes").is_dir() and (base / "schemas").is_dir()


def racine() -> Path:
    gele = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and gele and _complet(Path(gele)):
        return Path(gele)
    depot = _ICI.parents[1]
    if _complet(depot):
        return depot
    paquet = _ICI / "_data"
    if _complet(paquet):
        return paquet
    raise FileNotFoundError(
        "recettes et schémas introuvables : ni exécutable gelé, ni dépôt, ni p4i/_data"
    )
