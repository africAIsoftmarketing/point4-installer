"""Rapport de remise HTML et JSON, conforme à rapport.schema.json."""

from __future__ import annotations

import html
import json
from pathlib import Path

import jsonschema

from p4i.recipes import ROOT

SCHEMA = json.loads((ROOT / "schemas" / "rapport.schema.json").read_text(encoding="utf-8"))


def construire_rapport(
    client: str,
    intervention: str,
    installe: list[dict],
    verifications: list[dict],
    controles: list[str],
    secrets_mode: str,
    secrets_emplacement: str,
    secrets_hash: str,
    hash_final: str,
    cle_publique: str,
    actions: list[str],
    captures: list[dict] | None = None,
    constats: list[str] | None = None,
    note: str = "",
) -> dict:
    doc = {
        "version": 1,
        "client": client,
        "intervention": intervention,
        "installe": installe,
        "verifications": verifications,
        "controles_point4": controles,
        "secrets": {
            "mode": secrets_mode,
            "emplacement": secrets_emplacement,
            "hash_fichier": secrets_hash,
        },
        "audit": {"hash_final": hash_final, "cle_publique": cle_publique},
        "actions_restantes": actions,
        "captures": captures or [],
        "constats": constats or [],
        "note": note,
    }
    jsonschema.validate(doc, SCHEMA)
    return doc


def ecrire(dossier: Path, rapport: dict) -> tuple[Path, Path]:
    dossier.mkdir(parents=True, exist_ok=True)
    js = dossier / "rapport.json"
    ht = dossier / "rapport.html"
    js.write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    ht.write_text(_html(rapport), encoding="utf-8")
    return js, ht


def _html(r: dict) -> str:
    rows = "".join(
        f"<li>{html.escape(str(i.get('nom')))} — {html.escape(str(i.get('version')))}</li>"
        for i in r["installe"]
    )
    checks = "".join(
        f"<li>{html.escape(str(v.get('nom')))} : {html.escape(str(v.get('ok')))}</li>" for v in r["verifications"]
    )
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>Remise {html.escape(r['client'])}</title>
<style>
body{{font-family:Georgia,serif;background:#f6f3ec;color:#1c2430;margin:2rem}}
h1{{font-weight:500}} code{{font-family:ui-monospace,monospace}}
</style></head><body>
<h1>Rapport de remise</h1>
<p>{html.escape(r['client'])} — intervention <code>{html.escape(r['intervention'])}</code></p>
<h2>Installé</h2><ul>{rows}</ul>
<h2>Vérifications</h2><ul>{checks}</ul>
<h2>Audit</h2>
<p>Hash final<br><code>{html.escape(r['audit']['hash_final'])}</code></p>
<p>Clé publique<br><code>{html.escape(r['audit']['cle_publique'])}</code></p>
<p>Secrets ({html.escape(r['secrets']['mode'])}) : {html.escape(r['secrets']['emplacement'])}</p>
<p>{html.escape(r.get('note') or '')}</p>
</body></html>
"""
