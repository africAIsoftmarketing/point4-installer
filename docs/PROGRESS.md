# Avancement

Date de ce fichier : 2026-12-11. Branche de travail locale, étiquette finale `m7-done`.

Rappel DEC-021 : le code a été écrit en une session continue, puis l'historique git a été découpé par jalon. **Seul l'arbre complet a été rejoué par pytest.** Les étiquettes `m1-done` à `m6-done` ne sont pas des checkouts retestés isolément.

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
