# Architecture de Point4InstallerService

Version du code : 0.2.0. Cible déclarée : Python 3.12. Le code est compatible 3.10+ (DEC-001). Ce document décrit ce qui est dans le dépôt, pas une cible future.

## Rôle

`p4i` installe des logiciels du catalogue Point4 à partir d'une ordonnance JSON et de recettes YAML. L'opérateur approuve. L'agent n'improvise pas une installation. Sans modèle, le mode déterministe continue (scénario H, DEC-009).

## Choix de langage

Python, comme le recommande le cahier §4. Playwright est une dépendance optionnelle d'exécution, pas du paquet : le navigateur n'est ouvert que si un canal `chrome` ou `msedge` est déjà installé (M5). FastAPI sert la console locale. SQLite garde l'état mutable. Pydantic valide la suggestion du modèle. L'audit et le catalogue utilisent Ed25519 via `cryptography`. Les secrets au repos utilisent age via `pyrage` (DEC-016).

## Processus

```
opérateur
   │  CLI p4i  ou  console 127.0.0.1 (ou IP wg-p4i uniquement)
   ▼
p4i-service          utilisateur non privilégié `p4i`
   │  étape elevation=true
   ▼
sudo (NOPASSWD, ce binaire seul)
   ▼
p4i-priv             revérifie liste noire, puis signature de recette OU jeton
   │
   ▼
argv exact           jamais shell=True, jamais de mot de passe stocké
```

`p4i-session` prépare un canal local : socket Unix 0600 hors Linux Windows, ou descripteur SDDL du tube nommé (SYSTEM + SID de l'utilisateur). L'ACL Windows n'est pas appliquée depuis ce bac à sable.

## Boucle

Observer (inventaire) → Planifier (`planner.construire`) → Agir (`executor.appliquer`) → Vérifier → Réparer ou Demander.

Une question sans réponse met l'étape en `pause`. Il n'y a pas de délai qui vaut un oui.

Les questions sont calculées avant toute étape : paramètres requis, ports déjà occupés, risque moyen ou élevé, étape irréversible, étape réseau. Les étapes à risque faible exigent `--approuver-plan` (ou l'équivalent console). Une étape irréversible exige que l'opérateur retape l'identifiant de l'étape.

## Données

| Chemin sous `--home` | Rôle |
|---|---|
| `ordonnance.json` | Copie validée par `schemas/ordonnance.schema.json` |
| `etat.sqlite` | État mutable (étapes, réponses, compteurs d'échec). Ce n'est pas le journal. |
| `audit.jsonl` | Ajout seul, chaîne SHA-256, signature Ed25519 par événement |
| `audit.key` / `audit.pub` | Clé d'audit, mode 0600 pour la privée |
| `machine.agekey` | Identité age de la machine, mode 0600 |
| `secrets.age` | Secrets générés, chiffrés pour cette identité |
| `rapports/rapport.json` + `.html` | Remise |
| `rapports/remise.age` + `remise.key` | Remise en main propre. `confirmer_remise` efface la clé, `secrets.age` et `machine.agekey` |

Le transfert des secrets vers l'API Vaultwarden n'est pas câblé. Le chemin livré est age (DEC-016).

## Recettes

`recipes/<cle>/<plateforme>.yaml`, validées par `schemas/recette.schema.json`. Le linter (`p4i recipes lint`) exige le schéma, une version, une valeur d'intégrité et un retour arrière. `A_VERIFIER` n'est une erreur que si `--strict` / `strict_integrite=True` (DEC-018 et suivantes). Une clé d'ordonnance sans recette produit un avertissement et aucune commande inventée.

Les étapes `si_recette` sont sautées si cette recette n'est pas dans le plan (OIDC Nextcloud seulement si Authentik est présent).

## Outils réellement branchés

Le cahier liste des outils (`shell.run`, `pkg.install`, `docker.compose`, `browser.*`, …). L'exécuteur distingue aujourd'hui :

- argv de shell, avec élévation via `p4i-priv` ;
- `powershell` : préfixe de processus et analyseur avant exécution (DEC-006) ;
- `verifier_sha256` : écart = échec dur, pas de dérogation ;
- `fs.write_template` : écriture dans le `FakeFS` jail en tests, système de fichiers réel sinon ;
- `browser.verifier` : refusé sans justification ; en exécution réelle il enregistre une vérification, il ne transforme pas la page en étapes.

Les autres noms d'outils du cahier ne sont pas des classes séparées : une recette qui en aurait besoin doit passer par un `argv` explicite, revu par la liste noire.

## Console et assistant de l'évaluateur (DEC-004, DEC-043)

FastAPI, `docs_url`, `redoc_url` et `openapi_url` désactivés. `assert_bind_host` n'accepte que `127.0.0.1`, `::1` et l'adresse `wg-p4i` configurée ; `0.0.0.0` est refusé. En-têtes : CSP `default-src 'none'` sans script ni style en ligne, `nosniff`, `DENY`, `no-referrer`, `no-store`. Appairage à usage unique, cookie HttpOnly SameSite=Strict, jeton CSRF sur chaque POST, inactivité 15 minutes. Aucune ressource externe. Toute valeur affichée est échappée ; le script de suivi n'insère que du texte.

`p4i assistant` (raccourci « Point4 ») dépose l'empreinte d'un code neuf dans le dossier de travail (0600), démarre la console et ouvre `/entrer?code=…`. `p4i console` sert l'opérateur distant (code affiché dans le terminal). Parcours : ordonnance → vérification (approbation en bloc, logiciels décochables) → questions groupées (plan calculé avec l'inventaire réel) → installation en arrière-plan avec suivi en direct → rapport et remise des secrets → désinstallation ou retrait de l'agent. Un seul écrivain à la fois : les actions sont bloquées pendant une installation, pour ne pas fourcher la chaîne d'audit.

## Élévation (B1, DEC-040)

La console et le CLI tournent avec les droits de la personne connectée. Chaque étape `elevation: true` lance `p4i-priv` élevé pour elle seule (UAC, `sudo -n`, `pkexec` ou `osascript`), avec une requête et un fichier de résultat dans un dossier temporaire. p4i-priv revérifie liste noire et jeton. Rien n'est conservé entre deux étapes.

## Modèle (M6)

Fournisseurs : `AucunFournisseur` (défaut), `OllamaFournisseur`, `OpenAICompatible`. Sortie unique : `DiagnosticSuggestion`. Pas d'outils. Le contexte est préfixé « DONNEE NON FIABLE » et passe par le redacteur. Indisponible, lent ou JSON incohérent : suggestion déterministe, l'intervention n'est pas bloquée. Une action suggérée est jugée par la liste noire et n'est pas exécutée sans un oui explicite, qui ne contourne pas la liste noire. Seule la chaîne exacte `DEROGATION:<id d'étape>` le peut.

## Catalogue et hors ligne (M7)

`p4i catalog build` écrit un index et une signature minisign (Ed25519, format compatible, DEC-008). La version est monotone. Une clé ancienne ne vérifie pas un catalogue signé par la clé nouvelle. L'interopérabilité avec le binaire `minisign` officiel n'a pas été exécutée ici (`A_VERIFIER`).

`p4i bundle create` produit un tar.gz avec manifeste SHA-256 (ordonnance + recettes + cache optionnel). Les binaires absents du cache restent absents : l'installeur ne les invente pas. L'installation hors ligne complète n'a pas été exécutée.

## Ce qui n'est pas dans le processus

- Aucune télémétrie de l'agent.
- Homebrew est invoqué avec `HOMEBREW_NO_ANALYTICS=1` via l'argument `env` des recettes macOS (DEC-024).
- Winget n'a que `--disable-interactivity`. La clé `telemetry.disable` de `settings.json` n'a pas été re-téléchargée (`A_VERIFIER`, DEC-025).
- Les clés de récupération BitLocker / FileVault ne sont pas lues ni copiées. Le constat porte sur le statut et l'emplacement du protecteur (DEC-014).

## Vérification

Les tests unitaires (`tests/`) tournent avec un `MapRunner` et un `FakeFS`. Ils ne prouvent pas qu'une VM Ubuntu 24.04 vierge ou un Windows 11 vierge a été installé. Voir `docs/PROGRESS.md`.
