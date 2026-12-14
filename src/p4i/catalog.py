"""Catalogue signé minisign (B6), version croissante et date d'expiration."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from p4i.recipes import ROOT, lister
from p4i.signing import MinisignSecret, sha256_file, verify


def build(out: Path, secret: MinisignSecret | None = None, version: int | None = None, jours: int = 90) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    secret = secret or _charger_ou_creer(out)
    recettes = []
    for path in sorted((ROOT / "recipes").glob("*/*.yaml")):
        recettes.append({"chemin": path.relative_to(ROOT).as_posix(), "sha256": sha256_file(path)})
    version_path = out / "version.txt"
    precedente = int(version_path.read_text()) if version_path.exists() else 0
    num = version if version is not None else precedente + 1
    if num <= precedente:
        raise ValueError("la version du catalogue doit croître")
    index = {
        "version": num,
        "expire": (datetime.now(timezone.utc) + timedelta(days=jours)).date().isoformat(),
        "recettes": recettes,
    }
    brut = json.dumps(index, ensure_ascii=False, indent=2).encode("utf-8")
    (out / "index.json").write_bytes(brut)
    (out / "index.json.minisig").write_text(secret.sign(brut, f"p4i catalog {num}"), encoding="utf-8")
    secret.write_public(out / "catalog.pub")
    version_path.write_text(str(num), encoding="utf-8")
    return out / "index.json"


def verifier_index(out: Path, public: Path | None = None) -> bool:
    data = (out / "index.json").read_bytes()
    pub = (public or (out / "catalog.pub")).read_text(encoding="utf-8")
    sig = (out / "index.json.minisig").read_text(encoding="utf-8")
    if not verify(data, sig, pub):
        return False
    index = json.loads(data)
    if index["expire"] < datetime.now(timezone.utc).date().isoformat():
        return False
    for rec in index["recettes"]:
        if sha256_file(ROOT / rec["chemin"]) != rec["sha256"]:
            return False
    return True


def rotation(out: Path, ancienne: MinisignSecret, nouvelle: MinisignSecret) -> None:
    """L'ancienne clé ne valide plus le nouveau catalogue."""
    build(out, secret=nouvelle, version=_version(out) + 1)
    (out / "anciennes.pub").write_text(ancienne.public_line() + "\n", encoding="utf-8")


def _version(out: Path) -> int:
    p = out / "version.txt"
    return int(p.read_text()) if p.exists() else 0


def _charger_ou_creer(out: Path) -> MinisignSecret:
    return MinisignSecret.generate()


def recettes_indexees() -> int:
    return len(lister())
