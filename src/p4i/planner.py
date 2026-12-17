"""Plan déterministe : dépendances, questions groupées, aucune improvisation."""

from __future__ import annotations

from dataclasses import dataclass, field

from p4i.recipes import lister


@dataclass
class EtapePlan:
    recette: str
    id: str
    description: str
    argv: list[str]
    outil: str
    elevation: bool
    risque: str
    delai: int
    idempotence: list[str] | None
    retour_arriere: list[str] | None
    irreversible: bool
    reseau: bool
    contenu: str | None = None
    destination: str | None = None
    telechargement: bool = False
    navigateur: bool = False
    justification_navigateur: str = ""
    question_id: str | None = None
    sha256: str | None = None
    si_recette: str | None = None


@dataclass
class Plan:
    intervention: str
    etapes: list[EtapePlan] = field(default_factory=list)
    questions: list[dict] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)
    inconnus: list[str] = field(default_factory=list)

    def commandes_seches(self) -> list[str]:
        lignes = []
        for e in self.etapes:
            if e.argv:
                lignes.append(" ".join(e.argv))
            elif e.outil == "fs.write_template":
                lignes.append(f"# écrire {e.destination}")
        return lignes


def _topo(cles: list[str], recettes: dict[tuple[str, str], dict], plateforme: str) -> list[str]:
    deps = {}
    for cle in cles:
        rec = recettes.get((cle, plateforme))
        deps[cle] = [d for d in (rec or {}).get("prerequis", {}).get("recettes", []) if d in cles]
    ordre: list[str] = []
    vus: set[str] = set()

    def visit(c: str) -> None:
        if c in vus:
            return
        vus.add(c)
        for d in deps.get(c, []):
            visit(d)
        ordre.append(c)

    for c in cles:
        visit(c)
    return ordre


def outils_ordonnance(ordonnance: dict) -> list[str]:
    vus: list[str] = []
    for lot in ordonnance.get("lots", []):
        for service in lot.get("services", []):
            for role in service.get("roles", []):
                cle = role["outil"]
                if cle not in vus:
                    vus.append(cle)
    return vus


def construire(ordonnance: dict, plateforme: str, dossier_recettes=None, inventory: dict | None = None) -> Plan:
    inventory = inventory or {}
    recettes = lister(dossier_recettes)
    plan = Plan(intervention="")
    cles = outils_ordonnance(ordonnance)
    for cle in cles:
        if (cle, plateforme) not in recettes:
            plan.inconnus.append(cle)
            plan.avertissements.append(
                f"Aucune recette pour « {cle} » sur {plateforme}. Rien ne sera improvisé."
            )
    ordre = _topo([c for c in cles if (c, plateforme) in recettes], recettes, plateforme)
    ports_vus: set[tuple[str, int]] = set()
    for cle in ordre:
        rec = recettes[(cle, plateforme)]
        for param in rec.get("parametres") or []:
            if param.get("requis") and param.get("defaut") in (None, ""):
                qid = f"q-{cle}-{param['id']}"
                plan.questions.append(
                    {
                        "id": qid,
                        "etape": f"{cle}/{plateforme}/{param['id']}",
                        "contexte": f"Paramètre requis pour {rec['nom']}.",
                        "question": param.get("question") or param["id"],
                        "options": param.get("options") or [],
                        "reponse_libre": True,
                        "bloquante": True,
                        "cle_param": param["id"],
                        "recette": cle,
                    }
                )
        ports = (rec.get("prerequis") or {}).get("ports") or []
        occupes = inventory.get("ports_occupes") or []
        for port in ports:
            if port in occupes and (cle, port) not in ports_vus:
                ports_vus.add((cle, port))
                qid = f"q-port-{cle}-{port}"
                plan.questions.append(
                    {
                        "id": qid,
                        "etape": f"{cle}/{plateforme}/port-{port}",
                        "contexte": f"Le port {port} est déjà utilisé.",
                        "question": f"Comment exposer {rec['nom']} ?",
                        "options": [
                            # DEC-044 : aucun mécanisme ne change le port d'une recette ;
                            # on ne propose donc que ce qui est réellement appliqué.
                            {"id": "a", "libelle": "Le port a été libéré (l'autre programme est arrêté) : continuer", "risque": "moyen"},
                            {"id": "b", "libelle": "Ne pas installer ce logiciel", "risque": "faible", "recommande": True},
                        ],
                        "reponse_libre": True,
                        "bloquante": True,
                        "recette": cle,
                    }
                )
        for etape in rec.get("etapes") or []:
            irreversible = etape.get("retour_arriere") in (None, "irreversible")
            item = EtapePlan(
                recette=cle,
                id=f"{cle}/{etape['id']}",
                description=etape["description"],
                argv=list(etape.get("argv") or []),
                outil=etape.get("outil") or "shell",
                elevation=bool(etape.get("elevation")),
                risque=etape.get("risque") or "faible",
                delai=int(etape.get("delai") or 60),
                idempotence=(etape.get("idempotence") or {}).get("argv"),
                retour_arriere=None
                if irreversible
                else list((etape.get("retour_arriere") or {}).get("argv") or []),
                irreversible=irreversible,
                reseau=bool(etape.get("reseau")),
                contenu=etape.get("contenu"),
                destination=etape.get("destination"),
                telechargement=bool(etape.get("telechargement")),
                navigateur=bool(etape.get("navigateur")),
                justification_navigateur=etape.get("justification_navigateur") or "",
                sha256=etape.get("sha256"),
                si_recette=etape.get("si_recette"),
            )
            if item.risque in {"moyen", "eleve"} or item.irreversible or item.reseau:
                qid = f"q-risque-{item.id.replace('/', '-')}"
                plan.questions.append(
                    {
                        "id": qid,
                        "etape": item.id,
                        "contexte": item.description,
                        "question": _question_risque(item),
                        "options": [
                            {"id": "oui", "libelle": "Oui, exécuter cette étape", "risque": item.risque},
                            {"id": "non", "libelle": "Ne pas exécuter cette étape"},
                        ],
                        "reponse_libre": item.irreversible,
                        "bloquante": True,
                        "recette": cle,
                        "irreversible": item.irreversible,
                    }
                )
                item.question_id = qid
            plan.etapes.append(item)
    return plan


def _question_risque(etape: EtapePlan) -> str:
    if etape.irreversible:
        return f"Étape irréversible « {etape.id} ». Retapez exactement son identifiant pour confirmer."
    if etape.reseau:
        return f"Modifier le réseau ({etape.id}) ?"
    return f"Approuver l'étape à risque {etape.risque} « {etape.id} » ?"
