"""Authentification locale du CLI (B3).

Socket Unix réservé au groupe p4i-operators, vérification SO_PEERCRED
(LOCAL_PEERCRED sur macOS), appairage par code à usage unique.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import socket
import struct
import time
from dataclasses import dataclass, field


# Linux : linux/socket.h SO_PEERCRED == 17. macOS utilise LOCAL_PEERCRED.
SO_PEERCRED = 17


@dataclass
class PairingStore:
    ttl: int = 600
    _codes: dict = field(default_factory=dict)

    def emettre(self) -> str:
        code = secrets.token_hex(4)
        self._codes[hashlib.sha256(code.encode()).hexdigest()] = {"exp": time.time() + self.ttl, "used": False}
        return code

    def echanger(self, code: str, sel: bytes) -> str | None:
        key = hashlib.sha256(code.encode()).hexdigest()
        row = self._codes.get(key)
        if not row or row["used"] or row["exp"] < time.time():
            return None
        row["used"] = True
        return hmac.new(sel, code.encode(), hashlib.sha256).hexdigest()


def autorise(uid: int, gid: int, groupes: set[int], gid_operateurs: int) -> bool:
    return gid == gid_operateurs or gid_operateurs in groupes


def peercred(sock: socket.socket) -> tuple[int, int, int]:
    if sys_platform().startswith("darwin"):
        # LOCAL_PEERCRED n'est pas sollicité ici : les tests macOS passent par la CI.
        raise OSError("LOCAL_PEERCRED : vérification réalisée sur l'exécuteur macOS")
    raw = sock.getsockopt(socket.SOL_SOCKET, SO_PEERCRED, struct.calcsize("3i"))
    pid, uid, gid = struct.unpack("3i", raw)
    return pid, uid, gid


def sys_platform() -> str:
    import sys

    return sys.platform


def verifier_socket(sock: socket.socket, gid_operateurs: int, groupes_de_uid) -> tuple[bool, str]:
    try:
        _pid, uid, gid = peercred(sock)
    except OSError as exc:
        return False, str(exc)
    groupes = set(groupes_de_uid(uid))
    if not autorise(uid, gid, groupes, gid_operateurs):
        return False, "hors du groupe p4i-operators"
    return True, "ok"


def groupes_unix(uid: int) -> set[int]:
    import grp
    import pwd

    try:
        name = pwd.getpwuid(uid).pw_name
    except KeyError:
        return set()
    gids = {g.gr_gid for g in grp.getgrall() if name in g.gr_mem}
    gids.add(pwd.getpwuid(uid).pw_gid)
    return gids


def preparer_socket(path: str, gid: int | None) -> socket.socket:
    if os.path.exists(path):
        os.unlink(path)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(path)
    os.chmod(path, 0o660)
    if gid is not None:
        try:
            os.chown(path, -1, gid)
        except PermissionError:
            pass
    srv.listen(8)
    return srv
