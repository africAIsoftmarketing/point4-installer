"""Affiche la version déclarée dans pyproject.toml (source unique)."""
import pathlib
import tomllib

racine = pathlib.Path(__file__).resolve().parents[1]
print(tomllib.loads((racine / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"])
