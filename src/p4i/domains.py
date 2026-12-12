"""Liste blanche des domaines de téléchargement.

Les hôtes ci-dessous sont ceux cités par les recettes vérifiées ou par les
dépôts officiels des gestionnaires. Un hôte non listé bloque `curl|sh`.
"""

from __future__ import annotations

from urllib.parse import urlparse

# Hôtes officiels réellement utilisés ou documentés par les recettes.
# Ne pas y ajouter un domaine « au cas où ».
WHITELIST = frozenset(
    {
        "github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
        "ghcr.io",
        "docker.io",
        "registry-1.docker.io",
        "download.docker.com",
        "deb.debian.org",
        "archive.ubuntu.com",
        "security.ubuntu.com",
        "packages.microsoft.com",
        "formulae.brew.sh",
        "github.com",
        "bitwarden.com",
        "ollama.com",
        "docs.goauthentik.io",
        "goauthentik.io",
        "nextcloud.com",
        "download.nextcloud.com",
        "cdn.anythingllm.com",
        "point4.ca",
        "www.point4.ca",
    }
)


def host_of(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def host_allowed(host: str) -> bool:
    host = host.lower().rstrip(".")
    if host in WHITELIST:
        return True
    return any(host == d or host.endswith("." + d) for d in WHITELIST if d.count(".") >= 1 and host.endswith("." + d))
