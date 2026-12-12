"""Secrets : génération, chiffrement age (pyrage) et remise.

La clé privée age n'est jamais écrite dans l'audit. Après confirmation de
remise elle est effacée du disque. Si Vaultwarden fait partie de
l'intervention, le transfert API est différé jusqu'à la fin du plan.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
from pathlib import Path

from pyrage import decrypt, encrypt, x25519

ALPHABETS = {
    "urlsafe": "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_",
    "hex": "0123456789abcdef",
}


def generer(longueur: int = 48, alphabet: str = "urlsafe") -> str:
    chars = ALPHABETS[alphabet]
    return "".join(secrets.choice(chars) for _ in range(longueur))


def chiffrer_age(plaintext: bytes, recipient: x25519.Recipient) -> bytes:
    return encrypt(plaintext, [recipient])


def dechiffrer_age(ciphertext: bytes, identity: x25519.Identity) -> bytes:
    return decrypt(ciphertext, [identity])


def ecrire_remise(path: Path, secrets_map: dict[str, str], identity: x25519.Identity) -> str:
    """Écrit le fichier age. Retourne le SHA-256 du fichier. Ne stocke pas la clé privée."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(secrets_map, ensure_ascii=False).encode("utf-8")
    blob = chiffrer_age(body, identity.to_public())
    path.write_bytes(blob)
    os.chmod(path, 0o600)
    return hashlib.sha256(blob).hexdigest()


def deposer_cle_privee_une_fois(path: Path, identity: x25519.Identity) -> None:
    path.write_text(str(identity) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)


def effacer(path: Path) -> None:
    if path.exists():
        path.write_bytes(b"\0" * path.stat().st_size)
        path.unlink()
