# Avancement

Date de ce fichier : 2026-12-14. Étiquettes `m1-code` à `m7-code` (DEC-033) : le code de chaque jalon est écrit, mais aucun critère de fin n'est encore vérifié en CI. Les `mN-done` seront posées jalon par jalon quand ce sera le cas.

Rappel DEC-021 : le code a été écrit en une session continue, puis l'historique git a été découpé par jalon. **Seul l'arbre complet a été rejoué par pytest.** Les étiquettes `m1-code` à `m6-code` ne sont pas des checkouts retestés isolément.

Environnement de la vérification : Python 3.10.22, venv `/tmp/p4venv` (ce bac à sable n'a pas de venv 3.12). La cible déclarée reste 3.12 (DEC-001). Les workflows GitHub n'ont pas été lancés.

## Tests sur l'arbre final

Commande :

```bash
cd point4-installer
PYTHONPATH=src python -m pytest tests -q --tb=line \
  --cov=p4i.blacklist --cov=p4i.redactor --cov=p4i.recipes \
  --cov=p4i.planner --cov=p4i.executor --cov-report=term-missing
```

Résultat : 41 tests, sortie 0. Avertissements FastAPI (OpenTelemetry, httpx) seulement.

| Module | Couverture |
|---|---|
| blacklist | 82 % |
| redactor | 100 % |
| recipes | 82 % |
| planner | 98 % |
| executor | 90 % |
| total mesuré | 91 % |

Seuils du cahier (≥ 80 % moteur, recettes, redacteur, liste noire ; redacteur ≥ 90 %) : tenus sur ces modules.

`p4i recipes lint` : conforme. `p4i recipes lint --strict` : code 1, comme prévu, sur `wireguard/linux`, `anythingllm/windows`, `anythingllm/macos`, `ollama/macos`.

## M1 — socle Linux

Ce qui est dans le code : import d'ordonnance, plan, apply avec faux exécuteur, audit chaîné signé, idempotence par sonde et par état `fait`, secrets age absents du journal, confirmation de remise qui efface la clé, `uninstall-agent` qui ne retire pas les logiciels du client. Recettes : `docker`, `vaultwarden`, `crowdsec`, `restic`, `system-check`, `wireguard`.

Commande sûre :

```bash
p4i --home var import examples/ordonnance-linux.json
p4i --home var plan --plateforme linux --dry-run
```

Critère de fin du prompt (Ubuntu 24.04 vierge, vrais `apt` et conteneurs, questions en moins de 5 minutes, second run sans changement sur la machine, désinstallation réelle) : **non vérifié, CI à lancer.**

`A_VERIFIER` : version et intégrité WireGuard ; versions Docker Ubuntu 22.04 et Debian 12 (DEC-028) ; ports CrowdSec (DEC-022) ; contrôles Point4 (DEC-027).

Risque : `p4i apply` sans faux exécuteur lance de vrais processus. Ne pas le confondre avec le test.

## M2 — Windows

Code : `p4i-session` (SDDL du tube, jeton HMAC), préfixe PowerShell par processus, analyseur (commandes encodées, iex+téléchargement, accents graves), point de restauration qui prévient que les données utilisateur ne sont pas couvertes, recettes `bitwarden-client`, `kopia`, `ollama`, `anythingllm`, `buzz`, `system-check`.

Tests unitaires de l'analyseur : verts ici, sans binaire `powershell`. AST natif : **non vérifié**. Installation winget sur Windows 11 : **non vérifié, CI à lancer** (`.github/workflows/install-recettes.yml`, `workflow_dispatch`).

`A_VERIFIER` : identifiant et SHA AnythingLLM ; identifiant winget de Buzz (le SHA de `Buzz-1.4.5-windows.exe` a été calculé, le test d'install non) ; clé `telemetry.disable` (DEC-025). ARM64 KopiaUI : `A_VERIFIER` si le manifeste ne fournit pas d'installeur.

## M3 — macOS

Recettes Homebrew des mêmes logiciels, `HOMEBREW_NO_ANALYTICS=1` dans l'argv. LaunchDaemon modèle dans `packaging/macos/`. Notarisation : non faite (DEC-013).

`brew` n'a pas été exécuté. **Non vérifié, CI à lancer.**

`A_VERIFIER` : bouteille Ollama ; AnythingLLM (`sha256 no_check`, URL `/latest/`) ; Buzz x64 (le DMG n'a pas été haché, trop gros). Le cask Bitwarden 2026.11.0 et KopiaUI 0.23.1 arm64 ont un SHA lu le 2026-12-11 ; ce n'est pas une installation vérifiée.

`LOCAL_PEERCRED` : non exécuté.

## M4 — console

`create_app` : pas d'OpenAPI, CSP, CSRF, appairage, 15 minutes, refus de `0.0.0.0`. Testé avec `TestClient`, pas avec un navigateur sur une machine opérateur. Le journal « en direct » est l'état relu, pas un flux websocket. **UI navigateur non vérifiée.**

## M5 — navigateur

Authentik et Nextcloud sont des recettes client, pas des composants de p4i. Configuration prévue par variables de bootstrap / API et par `occ`. L'étape navigateur sans justification est refusée. Les champs mot de passe sont masqués avant capture. Playwright n'a pas été lancé (pas de Chrome dans ce bac à sable). **Non vérifié.**

Décisions : DEC-019 (Compose, pas AIO), DEC-020 (pas de `docker.sock`).

## M6 — modèle

Défaut : aucun modèle. Ollama et endpoint compatible OpenAI ne renvoient qu'un `DiagnosticSuggestion`. Scénario H testé par exception et réponse incohérente : repli déterministe. Les actions suggérées passent par la liste noire et ne s'exécutent pas toutes seules.

Le nom du modèle Ollama local est `A_VERIFIER` (aucun tag tiré d'un serveur Ollama).

Scénarios F et G : texte absent, non implémentés sous ces noms (DEC-009).

## M7 — empaquetage et hors ligne

Présents, non construits : unité systemd, sudoers, contrôle Debian, spec RPM, WiX, LaunchDaemon, spec PyInstaller, `packaging/sign.sh` qui écrit `*.UNSIGNED` s'il n'y a pas de clé.

`p4i bundle create` et `p4i catalog build` sont testés en unitaire (manifeste, signature, rotation de clé). L'installation hors ligne complète n'a pas été exécutée. Aucun paquet signé. Interop `minisign` officiel : `A_VERIFIER`.

## En attente du propriétaire

- DEC-011 licence de p4i
- DEC-012 certificat Authenticode
- DEC-013 compte Apple Developer

## Reste ouvert, non bloquant pour le code de test

- Transfert des secrets vers l'API Vaultwarden (seul age est livré, DEC-016).
- Reprise HTTP par plage et limite de bande passante.
- Gel PyInstaller / MSI / pkg / deb / rpm réellement produits.
- Exécution des workflows sur `ubuntu-24.04`, `windows-latest`, `macos-latest`.
- Versions apt hors Ubuntu 24.04 noble pour Docker.
- WireGuard noble.
- AnythingLLM.
- Scénarios de revue F et G, s'ils existent ailleurs.


## Session du 2026-12-14 : prêt pour le build GitHub

Constat de départ (Python 3.13, Linux) : 41 tests verts, couverture 91 %, lint conforme, lint strict refusé comme prévu. Mais :
- le CI échouait sous Windows et macOS (socket Unix, `os.getuid`, SO_PEERCRED, mode 0600) ;
- un `pip install` non éditable plantait au premier appel (recettes, schémas et locales absents du wheel) ;
- le spec PyInstaller ne produisait aucun exécutable (pas de `COLLECT`) et écrasait les recettes de même nom ;
- aucun workflow ne construisait de paquet ;
- `p4i-session` était déclaré sans fonction `main`.

### Vérifié ici (Linux, Python 3.13)

| Quoi | Commande | Résultat |
|---|---|---|
| Tests | `python -m pytest tests -q` | 43 verts |
| Wheel installé hors du dépôt | `python -m build --wheel` puis `p4i recipes lint`, `import`, `plan --dry-run` dans un venv vierge | vert |
| Gel PyInstaller | `pyinstaller --noconfirm packaging/pyinstaller/p4i.spec` | `dist/p4i/` avec `p4i`, `p4i-priv`, `p4i-service` |
| Essai de l'exécutable gelé | `python packaging/smoke_test.py dist/p4i linux` | vert |
| Paquet .deb | `packaging/deb/build.sh dist/p4i out` ; `dpkg -i` ; `p4i recipes lint` ; `sudo -l -U p4i` ; `dpkg -r` puis `--purge` | installé, compte `p4i` et sudoers valides (`visudo -c`), retrait propre |
| Signature GPG | `packaging/sign.sh` avec une clé jetable | `.asc` produit et vérifié ; sans clé, `.UNSIGNED` |
| Workflows | `actionlint .github/workflows/*.yml` | aucune erreur |

### Vérifié en CI GitHub Actions (dépôt africAIsoftmarketing/point4-installer, commit 388ec11)

| Workflow | ubuntu-24.04 | windows-latest | macos-latest (Apple Silicon) |
|---|---|---|---|
| `ci` (tests, couverture ≥ 80 %, lint) | vert | vert (couverture 88 %) | vert |
| `build` : gel, essai de l'exécutable | vert | vert | vert |
| `build` : paquet | `.deb` 47 Mo | MSI 39 Mo | `.pkg` 38 Mo |
| `build` : installation, essai, retrait | vert (`apt-get install`, compte `p4i`, sudoers, `remove`) | vert (`msiexec /i`, essai depuis `C:\Program Files\Point4Installer`, `msiexec /x`, dossier vide) | vert (`installer -pkg`, `plutil`, essai, retrait) |

Corrigé grâce à ces exécutions : `FakeFS` refusait les chemins POSIX sous Windows ; le MSI était construit vide parce que WiX résout `Files/@Include` depuis le dossier du `.wxs` (chemin absolu et garde-fou de taille ajoutés).

Toujours non vérifié :
- `.rpm` : non construit, en attente de la variable `P4I_LICENCE` (DEC-034).
- Branches signées Authenticode, codesign, notarisation et GPG en CI : aucun secret fourni (DEC-036). Les trois paquets sortent avec un `.UNSIGNED`.
- `install-recettes.yml` (installations réelles des logiciels) : pas encore lancé.
- Les étiquettes `m1-code` à `m7-code` existent dans l'archive locale mais n'ont pas pu être poussées depuis la session de travail (refus du proxy).

## Session du 2026-12-17 : assistant de l'évaluateur et quatre manques

Demande du propriétaire : une interface graphique simple pour l'évaluateur Point4, qui n'est pas informaticien, qui couvre charger l'ordonnance, lancer l'installation, remettre le rapport, désinstaller et retirer l'agent. Forme : page dans le navigateur. Élévation : par logiciel, jamais conservée (choix du propriétaire, DEC-040).

Défauts trouvés en chemin et corrigés :
- `p4i apply` écrivait les fichiers des recettes dans un faux système de fichiers, même hors simulation : une vraie installation de Vaultwarden aurait échoué (DEC-038).
- p4i-priv était évalué dans le même processus : aucune élévation réelle (DEC-040).
- Un fichier téléchargé absent faisait planter l'exécuteur au lieu d'un échec propre.
- La console laissait croire qu'une commande hors recette était « enregistrée pour exécution » et insérait le script sans échappement.
- Le conflit de port n'était détecté qu'à l'installation (inventaire ignoré) et proposait « choisir un autre port », que rien n'applique (DEC-044).

### Vérifié ici (Linux, Python 3.13)

| Quoi | Commande | Résultat |
|---|---|---|
| Tests | `python -m pytest tests -q` | tous verts ; couverture console 80 %, flow 94 %, executor 92 % |
| Parcours complet de l'assistant | `tests/test_console.py::test_parcours_complet` | import → approbation → questions → installation → rapport → remise → désinstallation → retrait, chaîne d'audit valide |
| Sécurité de la console | `tests/test_console.py` | 401 sans session, 403 sans CSRF, code à usage unique et expiré, échappement, CSP sans `unsafe-inline` |
| Navigateur réel | Chrome piloté par Playwright, 6 étapes, bureau et mobile 390 px | aucune erreur JavaScript ; captures dans `docs/images/` |
| Exécutable gelé | `python packaging/smoke_test.py dist/p4i linux` | la console démarre, sert ses fichiers statiques, exige l'appairage |
| Paquet .deb | `packaging/deb/build.sh` | contient `console_static/` et `point4-assistant.desktop` |

### Vérifié en CI GitHub Actions (commit 1b45535, 2026-12-17)

`ci` et `build` verts sur ubuntu-24.04, windows-latest et macos-latest (Apple Silicon) : tests, exécutable gelé avec démarrage de la console, paquets installés puis retirés, raccourcis du MSI présents puis supprimés, `Point4 Assistant.app` valide, `desktop-file-validate` vert.

### Non vérifié

- Invite UAC réelle sous Windows (`ShellExecuteEx runas`) et `osascript` sous macOS : jamais exécutés avec une personne devant l'écran. Le test `test_elevation_sudo_reelle_si_disponible` fait un vrai aller-retour `sudo -n` sur les exécuteurs Linux et macOS.
- Désinstallation réelle des logiciels : `packaging/ci_desinstaller.py` dans `install-recettes.yml`, à lancer à la main.

### Reprendre ici

1. Pousser les étiquettes `m1-code` à `m7-code` depuis un poste de l'équipe (`git push origin --tags`).
2. Fait le 2026-12-17 : `p4i console`, `p4i assistant`, `p4i uninstall`, `p4i logiciels`, cibles Windows du retrait de l'agent, raccourcis dans les paquets.
3. Service : `p4i-service` ne fait qu'un constat de reprise puis s'arrête ; ce n'est pas un démon. L'enregistrer comme service Windows ou LaunchDaemon chargé n'a pas de sens avant qu'il ait une boucle. Pour l'évaluateur, l'assistant le remplace.
4. Rapport client : le rapport HTML reste sommaire (« moteur : True ») ; le réécrire en langage simple, avec les notes de remise des recettes.
5. Traduction anglaise de l'assistant (DEC-043).
6. `p4i-session` : écrire le serveur (socket 0600 macOS et Linux, tube nommé Windows) et son point d'entrée.
7. LOCAL_PEERCRED macOS (`A_VERIFIER`).
8. Lancer `install-recettes.yml` (saisir `EXECUTER`) et archiver les exécutions.
