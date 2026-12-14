# Point4InstallerService

Agent d'installation souverain de Point4. Il applique une ordonnance avec des recettes YAML versionnées. Il ne choisit pas les logiciels à la place de l'opérateur et n'invente pas de commande.

La licence du logiciel n'est pas choisie (décision réservée au propriétaire, DEC-011). Il n'y a pas de fichier `LICENSE`.

## État

Le détail vérifié / non vérifié est dans [docs/PROGRESS.md](docs/PROGRESS.md). En bref : les tests unitaires Linux de ce bac à sable passent ; les installations Windows, macOS et Ubuntu vierge ne sont pas vérifiées ici. Les workflows sont dans `.github/workflows/` : `ci.yml` (tests), `build.yml` (installateurs) et `install-recettes.yml` (installations réelles, déclenchement manuel).

## Commandes

```bash
pip install -e ".[dev]"
pytest tests -q
p4i --home var import examples/ordonnance-linux.json
p4i --home var plan --plateforme linux --dry-run
p4i recipes lint
```

`p4i apply` exécute de vraies commandes. Lisez [docs/OPERATOR_GUIDE.md](docs/OPERATOR_GUIDE.md) avant.

## Documents

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md)
- [docs/DECISIONS.md](docs/DECISIONS.md)
- [docs/RECIPES_GUIDE.md](docs/RECIPES_GUIDE.md)
- [docs/OPERATOR_GUIDE.md](docs/OPERATOR_GUIDE.md)

Le cahier des charges de la mission est [AGENTS.md](AGENTS.md).
