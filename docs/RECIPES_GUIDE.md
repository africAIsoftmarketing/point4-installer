# Écrire une recette

Objectif : une recette nouvelle, lintée, en moins d'une heure, sans inventer d'identifiant.

## 1. Vérifier la source avant d'écrire

À la source officielle, le jour même, relevez :

- l'identifiant exact (paquet apt, image et digest OCI, identifiant winget, cask ou formule Homebrew, URL de release) ;
- la version épinglée (pas `latest`, pas une plage) ;
- le SHA-256, l'empreinte GPG, ou la signature attendue.

Si vous ne pouvez pas le lire, écrivez `A_VERIFIER` dans `version` ou `integrite.valeur`, mettez `risque: moyen` au minimum, et ne lancez pas `p4i recipes lint --strict` en prétendant que c'est prêt. Le lint ordinaire accepte `A_VERIFIER` pour ne pas bloquer la CI sur ce qui est encore ouvert. Le lint strict doit échouer sur ces recettes. C'est voulu.

Notez la date, l'URL et la commande dans `commentaire_verification`.

Ne recopiez pas un identifiant « de mémoire ». Les erreurs déjà évitées :

- le premier enregistrement du fichier Packages Docker noble n'est pas la version à épingler ;
- le tri alphabétique des versions winget n'est pas un tri semver ;
- AnythingLLM n'avait pas de manifeste winget au chemin attendu le 2026-12-11.

## 2. Créer le fichier

Chemin : `recipes/<cle>/<plateforme>.yaml` avec `<plateforme>` parmi `linux`, `windows`, `macos`.

Champs minimaux : `cle`, `nom`, `licence`, `depot`, `controles_point4`, `plateformes`, `version`, `source`, `integrite`, `prerequis`, `etapes` avec `id`, `description`, `argv` ou `outil`, `elevation`, `risque`, `idempotence`, `delai`, `retour_arriere`.

`controles_point4` : mettez `A_VERIFIER` tant que la grille Point4 01–06 n'est pas fournie (DEC-027). N'inventez pas les numéros.

Chaque étape a un retour arrière réel, ou le mot `irreversible` (l'opérateur devra retaper l'identifiant). Une étape sans retour arrière silencieux est un défaut.

`sha256` sur une étape de téléchargement : l'échec est dur.

`si_recette` : l'étape est sautée si cette autre recette n'est pas dans le plan.

`navigateur: true` seulement avec `justification_navigateur` qui dit pourquoi `occ` ou l'API ne suffit pas. Le navigateur sert d'abord à vérifier.

## 3. Télémétrie

`telemetrie.agent` doit être `desactivee`. Pour Homebrew, l'argv doit fixer l'environnement, pas un script :

```yaml
argv: ["env", "HOMEBREW_NO_ANALYTICS=1", "brew", "install", "--cask", "bitwarden"]
```

Pour winget, gardez `--disable-interactivity`. Ne promettez pas que la télémétrie éditeur est coupée si vous ne l'avez pas lu.

## 4. Lint et essai à sec

```bash
p4i recipes lint
p4i recipes lint --strict
p4i --home /tmp/p4i-essai import examples/ordonnance-linux.json
p4i --home /tmp/p4i-essai plan --plateforme linux --dry-run
```

Ajoutez la clé à une ordonnance de test. Une clé inconnue doit produire l'avertissement, pas une commande.

## 5. Test d'idempotence

Dans `tests/`, un `MapRunner` dont la sonde d'idempotence retourne le code 0 doit laisser l'étape `fait` sans appeler la commande d'installation. Le second `apply` ne doit ajouter aucun appel. Ne remplacez pas ce test par un `apt-get` réel dans la CI par défaut.

## 6. Liste noire et domaines

L'argv passe par `check_command` même si la recette est signée. `curl | sh` hors domaines de `src/p4i/domains.py` est refusé. Ajouter un domaine est une décision : le dépôt officiel du logiciel, pas un miroir anonyme.

## 7. Ne pas faire

- Monter `docker.sock` parce que l'exemple amont le fait.
- Publier un port que vous n'avez pas lu dans l'image.
- Copier un secret de récupération de disque dans `note_remise`.
- Laisser `version: latest`.
