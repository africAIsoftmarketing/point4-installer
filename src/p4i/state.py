"""État SQLite de l'intervention. Le journal d'audit, lui, est un fichier en ajout seul."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS intervention (
  id TEXT PRIMARY KEY,
  ordonnance TEXT NOT NULL,
  statut TEXT NOT NULL,
  cree_le TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS etape (
  intervention TEXT NOT NULL,
  id TEXT NOT NULL,
  statut TEXT NOT NULL,
  detail TEXT,
  PRIMARY KEY (intervention, id)
);
CREATE TABLE IF NOT EXISTS reponse (
  intervention TEXT NOT NULL,
  question TEXT NOT NULL,
  valeur TEXT NOT NULL,
  PRIMARY KEY (intervention, question)
);
CREATE TABLE IF NOT EXISTS approbation (
  intervention TEXT NOT NULL,
  etape TEXT NOT NULL,
  jeton TEXT NOT NULL,
  PRIMARY KEY (intervention, etape)
);
CREATE TABLE IF NOT EXISTS echec (
  intervention TEXT NOT NULL,
  signature TEXT NOT NULL,
  n INTEGER NOT NULL,
  PRIMARY KEY (intervention, signature)
);
"""


class State:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    def creer(self, intervention: str, ordonnance: dict, cree_le: str) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO intervention VALUES (?,?,?,?)",
            (intervention, json.dumps(ordonnance), "en_cours", cree_le),
        )
        self.db.commit()

    def set_etape(self, intervention: str, etape: str, statut: str, detail: str = "") -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO etape VALUES (?,?,?,?)",
            (intervention, etape, statut, detail),
        )
        self.db.commit()

    def etapes(self, intervention: str) -> dict[str, tuple[str, str]]:
        rows = self.db.execute(
            "SELECT id, statut, detail FROM etape WHERE intervention=?", (intervention,)
        ).fetchall()
        return {r["id"]: (r["statut"], r["detail"] or "") for r in rows}

    def oublier_recette(self, intervention: str, cle: str) -> None:
        """Après désinstallation : une réinstallation repart de zéro."""
        self.db.execute(
            "DELETE FROM etape WHERE intervention=? AND (id LIKE ? OR id LIKE ?)",
            (intervention, f"{cle}/%", f"desinstaller/{cle}/%"),
        )
        self.db.commit()

    def reponses(self, intervention: str) -> dict[str, dict]:
        rows = self.db.execute(
            "SELECT question, valeur FROM reponse WHERE intervention=?", (intervention,)
        ).fetchall()
        return {r["question"]: json.loads(r["valeur"]) for r in rows}

    def statut_etape(self, intervention: str, etape: str) -> str | None:
        row = self.db.execute(
            "SELECT statut FROM etape WHERE intervention=? AND id=?",
            (intervention, etape),
        ).fetchone()
        return None if row is None else row["statut"]

    def repondre(self, intervention: str, question: str, valeur: dict) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO reponse VALUES (?,?,?)",
            (intervention, question, json.dumps(valeur)),
        )
        self.db.commit()

    def reponse(self, intervention: str, question: str) -> dict | None:
        row = self.db.execute(
            "SELECT valeur FROM reponse WHERE intervention=? AND question=?",
            (intervention, question),
        ).fetchone()
        return None if row is None else json.loads(row["valeur"])

    def approuver(self, intervention: str, etape: str, jeton: str) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO approbation VALUES (?,?,?)",
            (intervention, etape, jeton),
        )
        self.db.commit()

    def jeton(self, intervention: str, etape: str) -> str | None:
        row = self.db.execute(
            "SELECT jeton FROM approbation WHERE intervention=? AND etape=?",
            (intervention, etape),
        ).fetchone()
        return None if row is None else row["jeton"]

    def bump_echec(self, intervention: str, signature: str) -> int:
        row = self.db.execute(
            "SELECT n FROM echec WHERE intervention=? AND signature=?",
            (intervention, signature),
        ).fetchone()
        n = 1 if row is None else row["n"] + 1
        self.db.execute(
            "INSERT OR REPLACE INTO echec VALUES (?,?,?)",
            (intervention, signature, n),
        )
        self.db.commit()
        return n
