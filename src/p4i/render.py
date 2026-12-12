"""Substitution ${param:x} et ${secret:y}. Les secrets sont masqués à l'affichage."""

from __future__ import annotations

import re

TOKEN = re.compile(r"\$\{(param|secret):([a-zA-Z0-9_]+)\}")


def render_argv(argv: list[str], params: dict, secrets: dict, afficher: bool = False) -> list[str]:
    def repl(match: re.Match[str]) -> str:
        kind, key = match.group(1), match.group(2)
        if kind == "secret":
            if afficher:
                return "[REDACTED:secret]"
            if key not in secrets:
                raise KeyError(f"secret manquant : {key}")
            return str(secrets[key])
        if key not in params:
            raise KeyError(f"paramètre manquant : {key}")
        return str(params[key])

    return [TOKEN.sub(repl, part) for part in argv]


def a_des_secrets(argv: list[str]) -> bool:
    return any("${secret:" in part for part in argv)
