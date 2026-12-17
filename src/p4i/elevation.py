"""Élévation étape par étape, jamais conservée (cahier §9, B1, DEC-040).

Chaque étape `elevation: true` produit une requête PrivRequest. Ce module la
transmet à `p4i-priv`, lancé avec les droits d'administrateur pour cette seule
étape, puis rend le résultat. p4i-priv revérifie la liste noire et
l'approbation avant d'exécuter l'argv exact.

Transport, dans l'ordre :
- processus déjà administrateur (opérateur qui a lancé le CLI élevé) :
  évaluation dans le processus, aucune invite ;
- Linux et macOS : `sudo -n p4i-priv` (sudoers B1, ou jeton sudo en cours) ;
- Linux avec session graphique : `pkexec p4i-priv` (invite polkit) ;
- macOS : `osascript … with administrator privileges` (invite système) ;
- Windows : ShellExecuteEx « runas » sur p4i-priv.exe (invite UAC).
Aucun mot de passe ne transite par p4i ni n'est conservé.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from p4i.priv import PrivRequest, executer as priv_executer
from p4i.runner import Result


def est_administrateur() -> bool:
    if sys.platform == "win32":
        try:
            import ctypes

            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False
    return hasattr(os, "geteuid") and os.geteuid() == 0


def commande_priv() -> list[str]:
    """Chemin de p4i-priv : binaire gelé voisin, sinon module Python."""
    if getattr(sys, "frozen", False):
        ext = ".exe" if sys.platform == "win32" else ""
        return [str(Path(sys.executable).resolve().parent / f"p4i-priv{ext}")]
    installe = shutil.which("p4i-priv")
    if installe and sys.platform != "win32":
        return [installe]
    return [sys.executable, "-m", "p4i.priv"]


def _lire_resultat(path: Path, code_processus: int) -> Result:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return Result(int(data["code"]), data.get("stdout") or "", data.get("stderr") or "")
    except (OSError, ValueError, KeyError):
        return Result(code_processus or 126, "", "élévation refusée ou interrompue : aucun résultat de p4i-priv")


class ElevationLocale:
    """Transport choisi selon le système. `runner` sert au cas déjà administrateur."""

    def __init__(self, runner, plateforme: str | None = None, sudo_ok: bool | None = None):
        self.runner = runner
        self.plateforme = plateforme or {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
        self._sudo_ok = sudo_ok

    def sudo_disponible(self) -> bool:
        if self._sudo_ok is None:
            if not shutil.which("sudo"):
                self._sudo_ok = False
            else:
                try:
                    test = subprocess.run(["sudo", "-n", "-l"] + commande_priv()[:1], capture_output=True, timeout=10)
                    self._sudo_ok = test.returncode == 0
                except (OSError, subprocess.SubprocessError):
                    self._sudo_ok = False
        return self._sudo_ok

    def argv_eleve(self, requete: Path, resultat: Path) -> tuple[str, list[str]]:
        """Méthode et argv utilisés (exposé pour les tests)."""
        priv = commande_priv() + ["run", "--request", str(requete), "--resultat", str(resultat)]
        if self.plateforme == "windows":
            return "uac", priv
        if self.sudo_disponible():
            return "sudo", ["sudo", "-n"] + priv
        if self.plateforme == "linux" and shutil.which("pkexec") and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            return "pkexec", ["pkexec"] + priv
        if self.plateforme == "macos":
            script = " ".join(shlex.quote(x) for x in priv)
            # Seul l'argv de p4i-priv passe à osascript ; la commande de l'étape
            # reste dans le fichier de requête, revérifié par p4i-priv.
            return "osascript", ["osascript", "-e", f"do shell script {json.dumps(script)} with administrator privileges"]
        return "aucune", []

    def executer(self, req: PrivRequest, delai: int = 600) -> Result:
        if est_administrateur():
            return priv_executer(req, self.runner)
        with tempfile.TemporaryDirectory(prefix="p4i-priv-") as tmp:
            requete = Path(tmp) / "requete.json"
            resultat = Path(tmp) / "resultat.json"
            requete.write_text(req.to_json(), encoding="utf-8")
            methode, argv = self.argv_eleve(requete, resultat)
            if methode == "aucune":
                return Result(126, "", "aucun moyen d'élévation : lancez p4i en administrateur ou configurez sudoers (B1)")
            if methode == "uac":
                code = _runas_windows(argv, delai)
                return _lire_resultat(resultat, code)
            try:
                proc = subprocess.run(argv, capture_output=True, text=True, timeout=delai + 120)
            except subprocess.TimeoutExpired:
                return Result(124, "", "délai dépassé pendant l'élévation")
            res = _lire_resultat(resultat, proc.returncode)
            if res.code == 126 and not res.stderr.strip() and proc.stderr:
                return Result(126, "", proc.stderr[-500:])
            return res


def _runas_windows(argv: list[str], delai: int) -> int:
    """ShellExecuteExW avec le verbe runas, puis attente du code de sortie."""
    import ctypes
    from ctypes import wintypes

    class SHELLEXECUTEINFOW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("fMask", ctypes.c_ulong),
            ("hwnd", wintypes.HWND),
            ("lpVerb", wintypes.LPCWSTR),
            ("lpFile", wintypes.LPCWSTR),
            ("lpParameters", wintypes.LPCWSTR),
            ("lpDirectory", wintypes.LPCWSTR),
            ("nShow", ctypes.c_int),
            ("hInstApp", wintypes.HINSTANCE),
            ("lpIDList", ctypes.c_void_p),
            ("lpClass", wintypes.LPCWSTR),
            ("hkeyClass", wintypes.HKEY),
            ("dwHotKey", wintypes.DWORD),
            ("hIconOrMonitor", wintypes.HANDLE),
            ("hProcess", wintypes.HANDLE),
        ]

    SEE_MASK_NOCLOSEPROCESS = 0x00000040
    SEE_MASK_NO_CONSOLE = 0x00008000
    info = SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = SEE_MASK_NOCLOSEPROCESS | SEE_MASK_NO_CONSOLE
    info.lpVerb = "runas"
    info.lpFile = argv[0]
    info.lpParameters = subprocess.list2cmdline(argv[1:])
    info.nShow = 0  # SW_HIDE : l'invite UAC reste visible, pas la console
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
        return 1223  # ERROR_CANCELLED : l'utilisateur a refusé l'invite
    kernel32 = ctypes.windll.kernel32
    kernel32.WaitForSingleObject(info.hProcess, ctypes.c_uint32((delai + 120) * 1000))
    code = wintypes.DWORD()
    kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
    kernel32.CloseHandle(info.hProcess)
    return int(code.value)
