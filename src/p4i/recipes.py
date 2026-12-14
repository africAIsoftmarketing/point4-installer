"""Chargement et lint des recettes YAML."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import yaml

from p4i.resources import racine

ROOT = racine()
SCHEMA_PATH = ROOT / "schemas" / "recette.schema.json"


class RecipeError(ValueError):
    pass


def schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def charger_fichier(path: Path) -> dict:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise RecipeError(f"{path} : recette illisible")
    jsonschema.validate(data, schema())
    return data


def lister(dossier: Path | None = None) -> dict[tuple[str, str], dict]:
    base = Path(dossier) if dossier else ROOT / "recipes"
    out: dict[tuple[str, str], dict] = {}
    if not base.exists():
        return out
    for path in sorted(base.glob("*/*.yaml")):
        data = charger_fichier(path)
        plateformes = data.get("plateformes") or [path.stem]
        for pf in plateformes:
            if pf == path.stem or path.stem in ("linux", "windows", "macos"):
                out[(data["cle"], path.stem)] = data
    return out


def lint(data: dict, strict_integrite: bool = False) -> list[str]:
    erreurs: list[str] = []
    version = str(data.get("version") or "")
    if not version or version in {"latest", "stable", "*"}:
        erreurs.append("version non épinglée")
    if version == "A_VERIFIER" and strict_integrite:
        erreurs.append("version A_VERIFIER")
    integ = data.get("integrite") or {}
    if not integ:
        erreurs.append("intégrité absente")
    valeur = str(integ.get("valeur") or integ.get("empreinte") or integ.get("sha256") or "")
    if not valeur:
        erreurs.append("intégrité sans valeur")
    if "A_VERIFIER" in valeur and strict_integrite:
        erreurs.append("intégrité A_VERIFIER")
    for etape in data.get("etapes") or []:
        if "retour_arriere" not in etape:
            erreurs.append(f"étape {etape.get('id')} sans retour_arriere")
        if etape.get("navigateur") and not etape.get("justification_navigateur"):
            erreurs.append(f"étape {etape.get('id')} : navigateur sans justification")
        if etape.get("retour_arriere") == "irreversible" and etape.get("risque") == "faible":
            erreurs.append(f"étape {etape.get('id')} irréversible marquée faible")
    if not data.get("telemetrie"):
        erreurs.append("champ telemetrie absent")
    return erreurs


def outils_connus(dossier: Path | None = None) -> set[str]:
    return {cle for cle, _pf in lister(dossier)}
