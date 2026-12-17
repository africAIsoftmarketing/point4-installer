"""Lanceur de l'assistant de l'évaluateur (`p4i assistant`, DEC-043).

Un double-clic sur « Point4 » :
1. dépose dans le dossier de travail l'empreinte d'un code d'appairage neuf
   (fichier 0600, lisible par la seule personne connectée) ;
2. démarre la console sur 127.0.0.1 si elle ne tourne pas déjà ;
3. ouvre le navigateur sur /entrer?code=…, qui consomme le code.
Le code n'apparaît ni dans la ligne de commande ni à l'écran. La console tourne
avec les droits de la personne connectée : l'élévation est demandée par
logiciel (DEC-040).
"""

from __future__ import annotations

import json
import secrets
import socket
import urllib.request
import webbrowser
from pathlib import Path

from p4i.chemins import home_par_defaut
from p4i.console import deposer_code, servir


def _console_presente(port: int) -> str:
    """'p4i' si notre console répond, 'autre' si le port est pris, '' s'il est libre."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        if s.connect_ex(("127.0.0.1", port)) != 0:
            return ""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/sante", timeout=2) as rep:
            data = json.loads(rep.read().decode("utf-8"))
            return "p4i" if data.get("service") == "p4i-console" else "autre"
    except Exception:
        return "autre"


def lancer(port: int = 8765, home: Path | None = None, ouvrir: bool = True, _servir=servir, _ouvrir=webbrowser.open) -> int:
    home = Path(home) if home else home_par_defaut()
    home.mkdir(parents=True, exist_ok=True)
    code = secrets.token_urlsafe(24)
    url = f"http://127.0.0.1:{port}/entrer?code={code}"
    etat = _console_presente(port)
    if etat == "autre":
        print(f"Le port {port} est déjà utilisé par un autre programme. Fermez-le ou contactez l'opérateur Point4.")
        return 4
    deposer_code(home, code)
    if etat == "p4i":
        print("L'assistant Point4 est déjà ouvert : ouverture d'une nouvelle fenêtre du navigateur.")
        if ouvrir:
            _ouvrir(url)
        return 0
    print("Assistant Point4 : il s'ouvre dans votre navigateur.")
    print("Laissez cette fenêtre ouverte pendant l'intervention ; fermez-la pour quitter.")
    print(f"Dossier de travail : {home}")
    _servir("127.0.0.1", port, home=home, au_demarrage=(lambda: _ouvrir(url)) if ouvrir else None)
    return 0
