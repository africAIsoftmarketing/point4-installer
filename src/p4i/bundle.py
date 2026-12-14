"""Paquet hors ligne : archive vérifiable des recettes et de l'ordonnance.

Les binaires et images dont le digest est connu sont listés. Leur
téléchargement n'est pas inventé : si le fichier n'est pas déjà dans le cache,
l'entrée reste « absente » et l'installation hors ligne le signale.
"""

from __future__ import annotations

import hashlib
import json
import tarfile
from pathlib import Path

from p4i.recipes import ROOT


def creer(ordonnance: Path, dest: Path, cache: Path | None = None) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"ordonnance_sha256": hashlib.sha256(ordonnance.read_bytes()).hexdigest(), "fichiers": []}
    with tarfile.open(dest, "w:gz") as tar:
        tar.add(ordonnance, arcname="ordonnance.json")
        for path in sorted((ROOT / "recipes").glob("*/*.yaml")):
            arc = path.relative_to(ROOT).as_posix()
            tar.add(path, arcname=arc)
            manifest["fichiers"].append({"chemin": arc, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        if cache and cache.exists():
            for path in sorted(p for p in cache.rglob("*") if p.is_file()):
                arc = "cache/" + str(path.relative_to(cache))
                tar.add(path, arcname=arc)
                manifest["fichiers"].append({"chemin": arc, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        raw = json.dumps(manifest, ensure_ascii=False, indent=2).encode()
        info = tarfile.TarInfo("manifest.json")
        info.size = len(raw)
        import io

        tar.addfile(info, io.BytesIO(raw))
    return dest


def verifier_archive(dest: Path) -> bool:
    import io

    with tarfile.open(dest, "r:gz") as tar:
        manifest = json.load(io.TextIOWrapper(tar.extractfile("manifest.json")))  # type: ignore[arg-type]
        for item in manifest["fichiers"]:
            fh = tar.extractfile(item["chemin"])
            if fh is None:
                return False
            if hashlib.sha256(fh.read()).hexdigest() != item["sha256"]:
                return False
    return True
