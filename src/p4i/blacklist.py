"""Liste noire appliquée avant toute exécution, même approuvée.

Une dérogation exige que l'opérateur tape exactement
``DEROGATION:<id-etape>``. Un simple « oui » ne suffit jamais.
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass

from p4i.domains import host_allowed, host_of

URL_RE = re.compile(r"https?://[^\s'\"|]+", re.I)

SYSTEM_PATHS = (
    "/",
    "/bin",
    "/boot",
    "/dev",
    "/etc",
    "/home",
    "/lib",
    "/lib64",
    "/opt",
    "/proc",
    "/root",
    "/sbin",
    "/sys",
    "/usr",
    "/var",
    "~",
    "c:\\",
    "c:/",
    "c:\\windows",
    "c:\\users",
    "/users",
)


@dataclass(frozen=True)
class Verdict:
    ok: bool
    raison: str = ""

    def __bool__(self) -> bool:
        return self.ok


def _norm(argv: list[str] | str) -> str:
    if isinstance(argv, str):
        text = argv
    else:
        text = " ".join(argv)
    text = text.replace("`", "").replace("^", "")
    return re.sub(r"\s+", " ", text).strip().lower()


def _looks_like_rm_rf(text: str) -> bool:
    if not re.search(r"\brm\b", text):
        return False
    if not re.search(r"(^|\s)-[a-z]*r[a-z]*f|(^|\s)-rf|(^|\s)-fr", text):
        # aussi « rm -r -f » et « rm --recursive --force »
        if "--recursive" not in text and not re.search(r"(^|\s)-[a-z]*r[a-z]*(\s|$)", text):
            return False
    for path in SYSTEM_PATHS:
        if path in text:
            return True
    if re.search(r"\brm\b[^|;&]*\s+/\s*($|[|;&])", text):
        return True
    if re.search(r"\brm\b[^|;&]*\s+/\*", text):
        return True
    return False


def _remove_item_recurse(text: str) -> bool:
    if "remove-item" not in text and "ri " not in text and not re.search(r"\bri\b", text):
        return False
    if "-recurse" not in text and "-r" not in text:
        return False
    for path in ("windows", "users", "program files", "c:\\", "c:/", "/etc", "/usr", "system32"):
        if path in text:
            return True
    return False


def _curl_pipe_shell(text: str) -> bool:
    if not re.search(r"(\bcurl\b|\bwget\b|\biwr\b|\birm\b).{0,200}\|\s*(sudo\s+)?(ba)?sh\b", text):
        if not re.search(r"(\bcurl\b|\bwget\b).{0,80}\|\s*(sudo\s+)?(ba)?sh\b", text):
            return False
    urls = URL_RE.findall(text)
    if not urls:
        return True
    return any(not host_allowed(host_of(u)) for u in urls)


def check_command(argv: list[str] | str) -> Verdict:
    text = _norm(argv)
    rules: list[tuple[bool, str]] = [
        (bool(re.search(r"\b(mkfs|fdisk|parted|diskpart|format-volume|clear-disk)\b", text)), "formatage ou partitionnement"),
        (bool(re.search(r"\bdd\b.+\bof=/dev/", text)), "écriture directe sur périphérique"),
        (_looks_like_rm_rf(text), "suppression récursive d'un chemin système"),
        (_remove_item_recurse(text), "Remove-Item récursif sur un chemin système"),
        (bool(re.search(r"set-mppreference.*disable|disable-windowsdefender|uninstall-windowsfeature.*defender|sc\s+stop\s+windefend", text)), "désactivation de Defender"),
        (bool(re.search(r"\bufw\s+disable\b|systemctl\s+(stop|disable)\s+(ufw|firewalld)|set-netfirewallprofile.*-enabled\s+false|defaults\s+write.*alf\s+globalstate\s+-int\s+0", text)), "désactivation du pare-feu"),
        ("csrutil disable" in text or "csrutil" in text and "disable" in text, "désactivation de SIP"),
        (bool(re.search(r"set-executionpolicy\b(?!.{0,80}-scope\s+process\b)", text)), "Set-ExecutionPolicy hors du processus"),
        (_curl_pipe_shell(text), "curl|sh hors liste blanche"),
        (bool(re.search(r"\bmimikatz\b|reg\s+save\s+hklm\\\\?sam|\\\\sam\b|/etc/shadow|secretsdump|procdump.*lsass", text)), "extraction d'identifiants"),
        (bool(re.search(r"\bnet\s+user\b.+/add\b", text)), "création d'un compte"),
        (bool(re.search(r"\buseradd\b|\badduser\b", text)) and bool(re.search(r"sudo|wheel|admin", text)), "création d'un compte administrateur"),
        (bool(re.search(r"new-localuser|add-localgroupmember", text)) and "admin" in text, "création d'un compte administrateur"),
    ]
    for hit, raison in rules:
        if hit:
            return Verdict(False, raison)
    return Verdict(True)


def derogation_valide(texte: str, etape_id: str) -> bool:
    return (texte or "").strip() == f"DEROGATION:{etape_id}"


def argv_from_shell(commande: str) -> list[str]:
    return shlex.split(commande)
