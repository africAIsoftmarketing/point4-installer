"""Inventaire. Les constats de chiffrement ne contiennent jamais la clé elle-même."""

from __future__ import annotations

import os
import platform
import shutil
import socket
from pathlib import Path


def ports_occupes(ports: list[int], hote: str = "127.0.0.1") -> list[int]:
    """Ports où quelque chose écoute déjà. Une simple tentative de connexion."""
    occupes = []
    for port in sorted(set(int(p) for p in ports)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            if s.connect_ex((hote, port)) == 0:
                occupes.append(port)
    return occupes


def inventaire_local(ports: list[int] | None = None) -> dict:
    return {
        "os": platform.system().lower(),
        "version": platform.release(),
        "arch": platform.machine(),
        "python": platform.python_version(),
        "uid": os.getuid() if hasattr(os, "getuid") else None,
        "disque_libre_octets": shutil.disk_usage(Path.home().anchor or "/").free,
        "ports_occupes": ports_occupes(ports or []),
        "chiffrement": "non constaté par cet environnement",
        "note_cles": "La clé de récupération n'est jamais extraite ni journalisée.",
    }


def commandes_constat(plateforme: str) -> list[list[str]]:
    """Commandes de constat uniquement. Aucune ne corrige le système."""
    if plateforme == "windows":
        return [
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", "Get-BitLockerVolume | Select-Object MountPoint,ProtectionStatus,KeyProtector"],
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", "Get-MpComputerStatus | Select-Object AMServiceEnabled,AntivirusEnabled,RealTimeProtectionEnabled"],
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", "Get-NetFirewallProfile | Select-Object Name,Enabled"],
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", "(Get-Service wuauserv).Status"],
        ]
    if plateforme == "macos":
        return [
            ["fdesetup", "status"],
            ["defaults", "read", "/Library/Preferences/com.apple.alf", "globalstate"],
            ["csrutil", "status"],
            ["spctl", "--status"],
        ]
    return [
        ["cat", "/etc/os-release"],
        ["uname", "-m"],
    ]


def protection_systeme_windows_desactivee(sortie: str) -> bool:
    low = sortie.lower()
    return "disabled" in low or "désactiv" in low or "protection status : off" in low
