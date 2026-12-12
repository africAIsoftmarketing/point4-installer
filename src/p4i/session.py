"""p4i-session : canal local authentifié pour les installations par utilisateur.

Linux et macOS : socket Unix 0600 et jeton HMAC.
Windows : tube nommé dont l'ACL est limitée à SYSTEM et au SID de l'utilisateur,
plus le même jeton HMAC. L'ACL réelle n'est pas appliquée depuis Linux.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from pathlib import Path


def nouveau_jeton(sel: bytes | None = None) -> tuple[bytes, str]:
    sel = sel or secrets.token_bytes(32)
    jeton = hmac.new(sel, b"p4i-session", hashlib.sha256).hexdigest()
    return sel, jeton


def jeton_valide(sel: bytes, jeton: str) -> bool:
    attendu = hmac.new(sel, b"p4i-session", hashlib.sha256).hexdigest()
    return hmac.compare_digest(attendu, jeton)


def preparer_socket_session(path: Path) -> None:
    """Crée un socket fichier en 0600. Le serveur réel est ouvert par p4i-service."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    fd = os.open(path, os.O_CREAT | os.O_WRONLY, 0o600)
    os.close(fd)
    os.chmod(path, 0o600)


def acl_tube_windows(sid_utilisateur: str) -> str:
    """Descripteur SDDL : SYSTEM et le SID donné, personne d'autre."""
    if not sid_utilisateur.startswith("S-1-"):
        raise ValueError("SID invalide")
    return f"D:(A;;GA;;;SY)(A;;GA;;;{sid_utilisateur})"
