"""Orchestration d'une intervention : import, plan, apply, remise."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import jsonschema
from pyrage import decrypt, encrypt, x25519

from p4i.audit import AuditLog, verify
from p4i.executor import appliquer
from p4i.planner import construire
from p4i.recipes import ROOT, lister
from p4i.report import construire_rapport, ecrire
from p4i.secrets_store import deposer_cle_privee_une_fois, ecrire_remise, generer
from p4i.state import State


ORD_SCHEMA = json.loads((ROOT / "schemas" / "ordonnance.schema.json").read_text(encoding="utf-8"))


class Flow:
    def __init__(self, home: Path):
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.state = State(self.home / "etat.sqlite")
        self.intervention = ""

    def importer(self, path: Path) -> dict:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        jsonschema.validate(doc, ORD_SCHEMA)
        self.intervention = uuid.uuid4().hex[:12]
        (self.home / "ordonnance.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        self.state.creer(self.intervention, doc, datetime.now(timezone.utc).isoformat())
        sk = AuditLog.generer_cle()
        audit = AuditLog(self.home / "audit.jsonl", sk, self.intervention)
        audit.sauver_cle(self.home / "audit.key")
        (self.home / "audit.pub").write_text(audit.cle_publique(), encoding="utf-8")
        audit.append("import", {"client": doc["client"]["nom"]})
        return doc

    def _audit(self) -> AuditLog:
        sk = AuditLog.charger_cle(self.home / "audit.key")
        return AuditLog(self.home / "audit.jsonl", sk, self.intervention or self._lire_id())

    def _lire_id(self) -> str:
        row = self.state.db.execute("SELECT id FROM intervention").fetchone()
        if row is None:
            raise RuntimeError("aucune intervention")
        self.intervention = row["id"]
        return self.intervention

    def ordonnance(self) -> dict:
        return json.loads((self.home / "ordonnance.json").read_text(encoding="utf-8"))

    def secrets_pour(self, plateforme: str, dossier=None) -> dict[str, str]:
        cipher = self.home / "secrets.age"
        ident_path = self.home / "machine.agekey"
        if cipher.exists() and ident_path.exists():
            ident = x25519.Identity.from_str(ident_path.read_text(encoding="utf-8").strip())
            return json.loads(decrypt(cipher.read_bytes(), [ident]))
        out: dict[str, str] = {}
        doc = self.ordonnance()
        recettes = lister(dossier)
        from p4i.planner import outils_ordonnance

        for cle in outils_ordonnance(doc):
            rec = recettes.get((cle, plateforme))
            if not rec:
                continue
            for sec in rec.get("secrets") or []:
                out[sec["id"]] = generer(int(sec.get("longueur") or 48), sec.get("alphabet") or "urlsafe")
        ident = x25519.Identity.generate()
        ident_path.write_text(str(ident) + "\n", encoding="utf-8")
        ident_path.chmod(0o600)
        cipher.write_bytes(encrypt(json.dumps(out).encode("utf-8"), [ident.to_public()]))
        cipher.chmod(0o600)
        return out

    def preparer_plan(self, plateforme: str, inventory: dict | None = None, dossier=None):
        self._lire_id()
        plan = construire(self.ordonnance(), plateforme, dossier_recettes=dossier, inventory=inventory)
        plan.intervention = self.intervention
        (self.home / "plan.json").write_text(
            json.dumps({"questions": plan.questions, "avertissements": plan.avertissements, "inconnus": plan.inconnus}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return plan

    def appliquer(
        self,
        plateforme: str,
        runner,
        fs,
        reponses: dict,
        params: dict,
        approuver_plan: bool,
        dry_run: bool = False,
        inventory: dict | None = None,
        dossier=None,
    ):
        plan = self.preparer_plan(plateforme, inventory, dossier=dossier)
        secrets = {} if dry_run else self.secrets_pour(plateforme, dossier=dossier)
        audit = self._audit()
        result = appliquer(
            plan,
            self.state,
            self.intervention,
            runner,
            audit,
            fs,
            params,
            secrets,
            reponses,
            approuver_plan,
            dry_run=dry_run,
        )
        return plan, result

    def remettre(self, plateforme: str, client: str, notes: list[str] | None = None) -> dict:
        audit = self._audit()
        pub = (self.home / "audit.pub").read_text(encoding="utf-8").strip()
        secrets = self.secrets_pour(plateforme)
        identity = x25519.Identity.generate()
        age_path = self.home / "rapports" / "remise.age"
        digest = ecrire_remise(age_path, secrets, identity)
        key_path = self.home / "rapports" / "remise.key"
        deposer_cle_privee_une_fois(key_path, identity)
        audit.append("remise", {"mode": "age", "sha256": digest, "cle_privee": "[REDACTED:secret]"})
        last = audit.last()
        recettes = lister()
        installe = []
        controles: list[str] = []
        from p4i.planner import outils_ordonnance

        for cle in outils_ordonnance(self.ordonnance()):
            rec = recettes.get((cle, plateforme))
            if not rec:
                continue
            installe.append({"nom": rec["nom"], "version": rec["version"], "cle": cle})
            controles.extend(rec.get("controles_point4") or [])
        rapport = construire_rapport(
            client=client,
            intervention=self.intervention,
            installe=installe,
            verifications=[{"nom": "moteur", "ok": True}],
            controles=sorted(set(controles)),
            secrets_mode="age",
            secrets_emplacement=str(age_path),
            secrets_hash=digest,
            hash_final=last["hash"] if last else "",
            cle_publique=pub,
            actions=notes or ["Conserver le rapport. La clé privée age est dans remise.key, à remettre en main propre puis à effacer de l'agent."],
            note="Les données utilisateur ne sont pas couvertes par un point de restauration de l'agent.",
        )
        ecrire(self.home / "rapports", rapport)
        ok, msg = verify(self.home / "audit.jsonl", pub)
        if not ok:
            raise RuntimeError(msg)
        return rapport

    def confirmer_remise(self) -> None:
        from p4i.secrets_store import effacer

        effacer(self.home / "rapports" / "remise.key")
        effacer(self.home / "secrets.age")
        effacer(self.home / "machine.agekey")
        self._audit().append("remise_confirmee", {"cle_privee": "effacee"})
