"""Journal d'audit en ajout seul, chaîné SHA-256 et signé Ed25519 (B2)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)

from p4i.canon import canon


def _b64(data: bytes) -> str:
    import base64

    return base64.b64encode(data).decode("ascii")


def _unb64(data: str) -> bytes:
    import base64

    return base64.b64decode(data)


class AuditLog:
    def __init__(self, path: Path, private_key: Ed25519PrivateKey, intervention_id: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.sk = private_key
        self.intervention_id = intervention_id
        if not self.path.exists():
            self.path.touch()
            os.chmod(self.path, 0o640)

    @staticmethod
    def generer_cle() -> Ed25519PrivateKey:
        return Ed25519PrivateKey.generate()

    @staticmethod
    def cle_publique_b64(sk: Ed25519PrivateKey) -> str:
        return _b64(sk.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))

    def cle_publique(self) -> str:
        return self.cle_publique_b64(self.sk)

    def sauver_cle(self, dest: Path) -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(self.sk.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
        os.chmod(dest, 0o600)

    @staticmethod
    def charger_cle(dest: Path) -> Ed25519PrivateKey:
        return Ed25519PrivateKey.from_private_bytes(dest.read_bytes())

    def last(self) -> dict | None:
        last = None
        if not self.path.exists():
            return None
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                last = json.loads(line)
        return last

    def append(self, kind: str, payload: dict) -> dict:
        prev = self.last()
        body = {
            "index": 0 if prev is None else prev["index"] + 1,
            "ts": datetime.now(timezone.utc).isoformat(),
            "intervention": self.intervention_id,
            "kind": kind,
            "payload": payload,
            "prev": "" if prev is None else prev["hash"],
        }
        digest = _sha(canon(body))
        sig = self.sk.sign(bytes.fromhex(digest))
        event = {**body, "hash": digest, "signature": _b64(sig)}
        line = json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
        fd = os.open(self.path, os.O_APPEND | os.O_WRONLY)
        try:
            os.write(fd, line.encode("utf-8"))
        finally:
            os.close(fd)
        return event

    def checkpoint(self, label: str) -> dict:
        return self.append("checkpoint", {"label": label})


def _sha(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def verify(path: Path, public_b64: str) -> tuple[bool, str]:
    """Vérifie la chaîne ET les signatures. Recalculer les hachages sans la clé échoue."""
    try:
        pk = Ed25519PublicKey.from_public_bytes(_unb64(public_b64))
    except Exception:
        return False, "clé publique illisible"
    prev = ""
    index = 0
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if not any(l.strip() for l in lines):
        return False, "journal vide"
    for line in lines:
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            return False, "ligne illisible"
        body = {
            "index": ev.get("index"),
            "ts": ev.get("ts"),
            "intervention": ev.get("intervention"),
            "kind": ev.get("kind"),
            "payload": ev.get("payload"),
            "prev": ev.get("prev"),
        }
        expect = _sha(canon(body))
        if ev.get("hash") != expect:
            return False, f"hachage incohérent à l'index {ev.get('index')}"
        if ev.get("prev") != prev or ev.get("index") != index:
            return False, f"chaîne brisée à l'index {ev.get('index')}"
        try:
            pk.verify(_unb64(ev["signature"]), bytes.fromhex(ev["hash"]))
        except (InvalidSignature, KeyError, ValueError):
            return False, f"signature invalide à l'index {index} (chaîne recalculée sans la clé ?)"
        prev = ev["hash"]
        index += 1
    return True, "ok"
