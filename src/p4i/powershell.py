"""Analyse des scripts PowerShell avant exécution (B4).

Le drapeau -EncodedCommand est toujours rejeté. Invoke-Expression / iex
appliqués à du contenu téléchargé sont rejetés, y compris après suppression
des accents graves d'obfuscation. Sur Windows, si powershell est présent,
l'analyseur AST natif est en plus consulté.
"""

from __future__ import annotations

import base64
import re
import shutil
import subprocess

from p4i.blacklist import Verdict, check_command

DOWNLOAD = re.compile(
    r"invoke-webrequest|\biwr\b|invoke-restmethod|\birm\b|\bcurl\b|\bwget\b|"
    r"net\.webclient|downloadstring|downloadfile|start-bitstransfer|iwr\s",
    re.I,
)
IEX = re.compile(r"invoke-expression|(?<![\w-])iex(?![\w-])", re.I)
ENC = re.compile(r"(^|[\s(])-(encodedcommand|enc|ec)([\s:]|$)", re.I)
SCRIPTBLOCK = re.compile(r"scriptblock\]::create", re.I)


def _deobfuscate(script: str) -> str:
    text = script.replace("`", "").replace("^", "")
    # concaténations de chaînes simples 'i'+'ex'
    text = re.sub(r"'\s*\+\s*'", "", text)
    text = re.sub(r'"\s*\+\s*"', "", text)
    return text


def _decode_encoded(script: str) -> str:
    m = re.search(r"-(?:encodedcommand|enc|ec)\s+([A-Za-z0-9+/=]+)", script, re.I)
    if not m:
        return ""
    raw = m.group(1)
    try:
        data = base64.b64decode(raw + "=" * (-len(raw) % 4))
    except Exception:
        return ""
    for enc in ("utf-16-le", "utf-8"):
        try:
            return data.decode(enc)
        except Exception:
            continue
    return ""


def analyser(script: str) -> Verdict:
    """Retourne ok=False si le script doit être refusé."""
    if not script or not script.strip():
        return Verdict(True)
    base = check_command(script)
    if not base.ok:
        return base
    folded = _deobfuscate(script)
    decoded = _decode_encoded(folded)
    blob = folded + "\n" + decoded
    if ENC.search(folded) or ENC.search(script):
        return Verdict(False, "EncodedCommand rejeté")
    has_download = bool(DOWNLOAD.search(blob))
    has_iex = bool(IEX.search(blob))
    has_sb = bool(SCRIPTBLOCK.search(blob))
    if has_iex and has_download:
        return Verdict(False, "Invoke-Expression sur du contenu téléchargé")
    if has_sb and has_download:
        return Verdict(False, "ScriptBlock dynamique sur du contenu téléchargé")
    if re.search(r"\|\s*powershell\b", blob, re.I) and DOWNLOAD.search(blob):
        return Verdict(False, "pipe vers powershell depuis un téléchargement")
    # dot-source d'un téléchargement
    if re.search(r"(^|\n)\s*\.\s*\(?\s*(irm|iwr|invoke-)", blob, re.I):
        return Verdict(False, "dot-source d'un téléchargement")
    native = _ast_windows(script)
    if native is not None and not native.ok:
        return native
    return Verdict(True)


def _ast_windows(script: str) -> Verdict | None:
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if not exe:
        return None
    # Le script analysé est passé en argument, pas interpolé dans le code d'analyse.
    probe = r"""
$ErrorActionPreference='Stop'
$errs=$null
$ast=[System.Management.Automation.Language.Parser]::ParseInput($env:P4I_PS_SCRIPT,[ref]$null,[ref]$errs)
$bad=$false
foreach($c in $ast.FindAll({$args[0] -is [System.Management.Automation.Language.CommandAst]}, $true)){
  $name=$c.GetCommandName()
  if($name -match '^(Invoke-Expression|iex)$'){ $bad=$true }
}
if($env:P4I_PS_SCRIPT -match '(?i)(^|\s)-(EncodedCommand|enc|ec)(\s|$)'){ $bad=$true }
if($bad){ exit 2 } else { exit 0 }
"""
    try:
        proc = subprocess.run(
            [exe, "-NoProfile", "-NonInteractive", "-Command", probe],
            capture_output=True,
            text=True,
            timeout=20,
            env={"P4I_PS_SCRIPT": script, "PATH": "/usr/bin:/bin"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode == 2:
        return Verdict(False, "AST PowerShell : construction interdite")
    return Verdict(True)


def prefixe_processus() -> list[str]:
    """powershell -NoProfile -NonInteractive, politique limitée au processus."""
    return [
        "powershell",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
    ]
