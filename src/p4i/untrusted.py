"""Le contenu externe reste une donnée. Il ne devient jamais une étape."""

from __future__ import annotations

import secrets
from dataclasses import dataclass


@dataclass(frozen=True)
class Donnee:
    nonce: str
    texte: str
    origine: str

    def vers_etapes(self) -> list:
        return []


def quarantaine(texte: str, origine: str) -> Donnee:
    return Donnee(nonce=secrets.token_hex(8), texte=texte, origine=origine)
