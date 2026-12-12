"""Textes français, anglais en option.

Les chaînes vivent dans locales/fr.json et locales/en.json (cahier §13).
Une langue inconnue retombe sur le français. Une clé absente retombe sur
le français, puis sur la clé elle-même.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_DIR = Path(__file__).resolve().parent / "locales"


@lru_cache(maxsize=4)
def _table(lang: str) -> dict[str, str]:
    path = _DIR / f"{lang}.json"
    if not path.is_file():
        path = _DIR / "fr.json"
    return json.loads(path.read_text(encoding="utf-8"))


def t(cle: str, lang: str = "fr", **kwargs) -> str:
    choisi = lang if (_DIR / f"{lang}.json").is_file() else "fr"
    table = _table(choisi)
    modele = table.get(cle)
    if modele is None:
        modele = _table("fr").get(cle, cle)
    return modele.format(**kwargs)
