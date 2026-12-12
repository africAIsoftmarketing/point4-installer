"""Signatures minisign (Ed25519) pour le catalogue et les recettes (B6).

Format compatible avec l'outil minisign de Frank Denis :
clé publique = base64( « Ed » || keynum[8] || pk[32] ).
"""

from __future__ import annotations

import base64
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


ALG = b"Ed"


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(data: str) -> bytes:
    return base64.b64decode(data)


@dataclass
class MinisignSecret:
    keynum: bytes
    sk: Ed25519PrivateKey

    @staticmethod
    def generate() -> "MinisignSecret":
        return MinisignSecret(os.urandom(8), Ed25519PrivateKey.generate())

    def public_line(self) -> str:
        pk = self.sk.public_key().public_bytes_raw()
        return _b64(ALG + self.keynum + pk)

    def write_public(self, path: Path, comment: str = "minisign public key") -> None:
        path.write_text(f"untrusted comment: {comment}\n{self.public_line()}\n", encoding="utf-8")

    def sign(self, data: bytes, trusted_comment: str) -> str:
        sig = self.sk.sign(data)
        global_raw = ALG + self.keynum + sig
        comment_bytes = trusted_comment.encode("utf-8")
        comment_sig = self.sk.sign(sig + comment_bytes)
        return (
            "untrusted comment: signature from minisign secret key\n"
            f"{_b64(global_raw)}\n"
            f"trusted comment: {trusted_comment}\n"
            f"{_b64(comment_sig)}\n"
        )


def parse_public(text: str) -> tuple[bytes, Ed25519PublicKey]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    raw = _unb64(lines[-1] if lines[0].startswith("untrusted") else lines[0])
    if raw[:2] != ALG or len(raw) != 2 + 8 + 32:
        raise ValueError("clé minisign invalide")
    keynum, pk = raw[2:10], raw[10:]
    return keynum, Ed25519PublicKey.from_public_bytes(pk)


def verify(data: bytes, signature_text: str, public_text: str) -> bool:
    keynum, pk = parse_public(public_text)
    lines = [ln.rstrip("\n") for ln in signature_text.splitlines() if ln.strip()]
    try:
        i_un = next(i for i, ln in enumerate(lines) if ln.startswith("untrusted comment:"))
        global_b64 = lines[i_un + 1]
        trusted = next(ln for ln in lines if ln.startswith("trusted comment:"))
        trusted_body = trusted.split(": ", 1)[1]
        comment_b64 = lines[lines.index(trusted) + 1]
    except (StopIteration, IndexError, ValueError):
        return False
    try:
        global_raw = _unb64(global_b64)
        comment_sig = _unb64(comment_b64)
    except Exception:
        return False
    if len(global_raw) != 2 + 8 + 64 or global_raw[:2] != ALG or global_raw[2:10] != keynum:
        return False
    sig = global_raw[10:]
    try:
        pk.verify(sig, data)
        pk.verify(comment_sig, sig + trusted_body.encode("utf-8"))
    except Exception:
        return False
    return True


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()
