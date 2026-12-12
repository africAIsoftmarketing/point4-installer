"""Navigateur de vérification. Le contenu des pages est une donnée, jamais une instruction.

Playwright est importé seulement au moment d'ouvrir un vrai navigateur, et
uniquement avec un canal déjà installé (chrome ou msedge). Aucun téléchargement
de Chromium.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from urllib.parse import urlparse


@dataclass
class PageQuarantaine:
    nonce: str
    url: str
    texte: str
    confiance: str = "donnee_non_fiable"

    def comme_instruction(self) -> None:
        raise RuntimeError("le contenu de page ne peut pas modifier le plan")


@dataclass
class PolitiqueNavigation:
    hotes: set[str] = field(default_factory=lambda: {"localhost", "127.0.0.1"})
    journal: list[str] = field(default_factory=list)

    def autorise(self, url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()
        ok = host in self.hotes
        if not ok:
            self.journal.append(f"bloque {host}")
        return ok


def quarantaine(url: str, html: str) -> PageQuarantaine:
    texte = _texte_brut(html)
    return PageQuarantaine(nonce=secrets.token_hex(8), url=url, texte=texte)


def _texte_brut(html: str) -> str:
    import re

    sans = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", html)
    sans = re.sub(r"(?s)<[^>]+>", " ", sans)
    return re.sub(r"\s+", " ", sans).strip()


def masquer_champs(document: dict) -> dict:
    """document = {champs: [{type, name, value}], texte}. Les secrets sont écrasés avant capture."""
    copie = {"champs": [], "texte": document.get("texte", "")}
    for champ in document.get("champs") or []:
        item = dict(champ)
        if item.get("type") in {"password", "secret"} or "token" in (item.get("name") or "").lower():
            item["value"] = "••••"
        copie["champs"].append(item)
    return copie


def ouvrir(url: str, politique: PolitiqueNavigation, channel: str = "chrome"):
    if channel not in {"chrome", "msedge"}:
        raise RuntimeError("canal non autorisé : pas de téléchargement de Chromium")
    if not politique.autorise(url):
        raise PermissionError(url)
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    try:
        browser = pw.chromium.launch(channel=channel)
    except Exception:
        pw.stop()
        raise
    return pw, browser
