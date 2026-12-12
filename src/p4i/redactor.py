"""Masque secrets, jetons, courriels, IP publiques et noms configurés.

Le résultat est idempotent : réappliquer le filtre ne change rien.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

EMAIL = re.compile(r"\b[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}\b", re.I)
# IPv4 publique : on exclut les plages privées, loopback, lien-local et 0.0.0.0
IPV4 = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")
TOKEN = re.compile(
    r"("
    r"Bearer\s+[A-Za-z0-9\-._~+/]+=*"
    r"|sk-[A-Za-z0-9]{16,}"
    r"|gh[pousr]_[A-Za-z0-9]{20,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|age1[0-9a-z]{20,}"
    r"|AGE-SECRET-KEY-1[A-Z0-9]+"
    r"|xox[baprs]-[A-Za-z0-9\-]+"
    r"|eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"
    r")"
)
PRIVATE_NET = (
    re.compile(r"^10\."),
    re.compile(r"^192\.168\."),
    re.compile(r"^172\.(1[6-9]|2\d|3[0-1])\."),
    re.compile(r"^127\."),
    re.compile(r"^0\."),
    re.compile(r"^169\.254\."),
)


@dataclass
class Redactor:
    secrets: list[str] = field(default_factory=list)
    noms: list[str] = field(default_factory=list)

    def masquer(self, texte: str) -> str:
        if texte is None:
            return ""
        out = str(texte)
        for secret in sorted((s for s in self.secrets if s), key=len, reverse=True):
            if len(secret) < 4:
                continue
            out = out.replace(secret, "[REDACTED:secret]")
        out = TOKEN.sub("[REDACTED:jeton]", out)
        out = EMAIL.sub("[REDACTED:courriel]", out)
        out = IPV4.sub(self._ip, out)
        for nom in sorted((n for n in self.noms if n and len(n) >= 3), key=len, reverse=True):
            out = re.sub(re.escape(nom), "[REDACTED:nom]", out, flags=re.I)
        return out

    @staticmethod
    def _ip(match: re.Match[str]) -> str:
        ip = match.group(0)
        if any(p.match(ip) for p in PRIVATE_NET):
            return ip
        return "[REDACTED:ip]"
