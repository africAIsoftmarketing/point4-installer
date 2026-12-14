# Décisions

Les décisions réservées au propriétaire ne sont pas tranchées : licence de p4i (DEC-011), certificat Authenticode (DEC-012), compte Apple Developer (DEC-013).

Le texte intégral des revues B1 à B6 et des scénarios F et G n'était pas dans l'archive livrée. Les lignes B1 à B6 ci-dessous reprennent le prompt opérationnel de la mission, pas un document de revue absent. F et G ne sont pas inventés.

| ID | Décision | Statut |
|---|---|---|
| DEC-001 | Python, cible 3.12, code compatible 3.10 parce que ce bac à sable n'a pas de venv 3.12 utilisable. | prise |
| DEC-002 | B1. `p4i-service` sous l'utilisateur `p4i`. Toute élévation passe par `p4i-priv`, seul binaire dans sudoers NOPASSWD. Pas de `shell=True`. Pas de mot de passe stocké. | prise |
| DEC-003 | B2. Journal JSONL en ajout seul, chaîne SHA-256, signature Ed25519 par événement. SQLite est l'état, pas l'audit. `verify()` échoue si on recalcule les hachages sans la clé (signature). | prise |
| DEC-004 | Console FastAPI sans ressources externes. Bind `127.0.0.1`, `::1`, ou uniquement l'IP `wg-p4i` configurée. Jamais `0.0.0.0`. CSRF, CSP, nosniff, DENY, no-referrer, no-store, inactivité 15 min. OpenAPI désactivé. | prise |
| DEC-005 | B3. Socket Unix mode 0660, groupe `p4i-operators`, `SO_PEERCRED` (constante 17). Code d'appairage à usage unique, session HMAC. Un uid hors groupe ne peut pas approuver. `LOCAL_PEERCRED` macOS n'a pas été exécuté ici. | prise |
| DEC-006 | B4. PowerShell : `-ExecutionPolicy Bypass` limité au processus, plus analyseur. `-EncodedCommand` / `-enc` / `-ec` toujours refusés. `iex`, scriptblock et dot-source combinés à un téléchargement, y compris avec accents graves, refusés. AST natif seulement si powershell/pwsh existe. | prise |
| DEC-007 | B5. Redacteur : secrets connus, bearer, `sk-`, `gh_`, `AKIA`, age, JWT, courriels, IPv4 publiques. Conserve RFC1918, loopback, lien-local. Idempotent. Couverture de tests 100 %. | prise |
| DEC-008 | B6. Catalogue signé Ed25519 au format minisign (implémentation dans `signing.py`, aller-retour testé). Le binaire officiel `minisign` n'était pas présent : interop `A_VERIFIER`. | prise |
| DEC-009 | Scénarios F et G : texte absent, non inventés. Scénario H implémenté : modèle indisponible, lent ou incohérent → suggestion déterministe, pas de blocage, pas d'outil. | prise |
| DEC-010 | Le cahier §15 demande de soumettre l'architecture avant de coder. Le prompt opérationnel demande de ne pas attendre. Les documents sont dans le dépôt ; le code de la session précédente n'a pas attendu une revue humaine. Ce dépôt reconstitue l'ordre documentaire dans git (DEC-021). | prise |
| DEC-011 | Licence de p4i. | **réservée au propriétaire** |
| DEC-012 | Certificat Authenticode. | **réservé au propriétaire** |
| DEC-013 | Compte Apple Developer / notarisation. | **réservé au propriétaire** |
| DEC-014 | BitLocker / FileVault : le rapport ne contient que le statut et l'emplacement du protecteur. Aucune clé de récupération n'est extraite. | prise |
| DEC-015 | Empaquetage gelé : PyInstaller, pas Nuitka. Voir DEC-031 pour le mode et les binaires produits. | prise (révisée le 2026-12-14) |
| DEC-016 | Secrets au repos : age (`pyrage`), pas DPAPI ni Trousseau dans cette version. Remise : `remise.age` + `remise.key` une fois. L'API `bw` / Vaultwarden pour le transfert n'est pas câblée. | prise |
| DEC-017 | Traductions : `src/p4i/locales/fr.json` et `en.json`, chargées par `i18n.py`. | prise |
| DEC-018 | WireGuard : le nom de paquet Ubuntu est `wireguard`. La version noble et l'empreinte n'ont pas été lues (packages.ubuntu.com injoignable le 2026-12-11). Version et intégrité `A_VERIFIER`. Risque moyen, donc question. L'interface `wg-p4i` est risque élevé + réseau. | prise |
| DEC-019 | Nextcloud : Compose avec digest épinglé, pas AIO. Les images AIO ne sont pas épinglées par digest. Port publié 8081 pour ne pas prendre le 8080 de Vaultwarden. Configuration par `occ`. Étape OIDC `si_recette: authentik`. | prise |
| DEC-020 | Authentik : ne pas monter `docker.sock` (l'exemple amont le fait). Bootstrap par `AUTHENTIK_BOOTSTRAP_*` puis API. | prise |
| DEC-021 | L'historique git est reconstitué par jalons après une session de code continue. Seul l'arbre `m7-done` a été rejoué par pytest dans ce bac à sable. Les étiquettes intermédiaires ne doivent pas être décrites comme des commits vérifiés isolément. | prise |
| DEC-022 | CrowdSec : ports non publiés. Les ports d'écoute n'ont pas été affirmés (`A_VERIFIER`). | prise |
| DEC-023 | AnythingLLM : identifiant winget et condensat `A_VERIFIER` (chemin winget-pkgs absent le 2026-12-11). Le cask Homebrew a `sha256 no_check` et une URL `/latest/`. Risque élevé. Ne pas installer tant qu'un condensat réel n'est pas écrit. | prise |
| DEC-024 | `HOMEBREW_NO_ANALYTICS=1` est passé par l'argument `env` des argv, pas par un export de shell. | prise |
| DEC-025 | Winget : seul `--disable-interactivity` est émis. La clé `telemetry.disable` n'a pas été revalidée. | prise |
| DEC-026 | Sans clé du propriétaire, chaque paquet `.deb`, `.rpm`, MSI et pkg est accompagné d'un fichier `.UNSIGNED`. Aucune signature n'est prétendue. Voir DEC-036. | prise (révisée le 2026-12-14) |
| DEC-027 | Les contrôles Point4 01 à 06 ne sont pas numérotés dans les recettes : la valeur est `A_VERIFIER` plutôt qu'un numéro inventé. | prise |
| DEC-028 | Ubuntu 22.04 et Debian 12 : mêmes noms de paquets Docker que noble, versions non recopiées depuis le fichier Packages de ces suites. `A_VERIFIER`. | prise |
| DEC-029 | Tests dépendants du système : le test socket Unix et SO_PEERCRED est sauté sous Windows (pas d'`AF_UNIX` ni d'`os.getuid`) et sous macOS (SO_PEERCRED propre à Linux, LOCAL_PEERCRED non implémenté, `A_VERIFIER`). La vérification du mode 0600 est sautée sous Windows, où l'isolement passe par l'ACL du tube nommé, qui reste testée. Les règles d'autorisation et l'appairage sont extraits dans un test qui tourne partout. | prise |
| DEC-030 | `recipes/` et `schemas/` restent à la racine du dépôt (cahier §12). `p4i.resources.racine()` les cherche dans l'exécutable gelé (`sys._MEIPASS`), puis dans le dépôt, puis dans `p4i/_data/` d'un wheel installé, où `pyproject.toml` les copie. Les chemins du catalogue et du paquet hors ligne sont écrits avec des `/` sur tous les systèmes. | prise |
| DEC-031 | Gel PyInstaller en mode onedir (et non onefile) : trois exécutables `p4i`, `p4i-priv` et `p4i-service` partagent un dossier, ce qui permet de signer chaque binaire et évite l'extraction dans un dossier temporaire à chaque lancement. Les paquets installent ce dossier sous `/opt/point4-installer` (Linux), `/usr/local/point4-installer` (macOS) et `C:\Program Files\Point4Installer` (Windows), avec des liens dans le PATH sous Linux et macOS. | prise |
| DEC-032 | MSI construit avec WiX v5.0.2 (outil dotnet épinglé ; v6 et suivantes demandent l'acceptation d'un contrat). UpgradeCode fixé une fois pour toutes à `C23B536E-CEC4-4C35-91D7-79033BF8969C` : c'est un identifiant technique, pas une décision du propriétaire. Le MSI n'ajoute pas p4i au PATH système et n'enregistre pas encore le service (compte virtuel, M2). | prise |
| DEC-033 | Les étiquettes `m1-done` à `m7-done` sont renommées `m1-code` à `m7-code` : le code est écrit, mais le plan exige une CI verte et le critère de fin atteint. Les `mN-done` seront reposées jalon par jalon quand ce sera le cas. | prise |
| DEC-034 | Le `.rpm` n'est construit que si la variable de dépôt `P4I_LICENCE` (identifiant SPDX) existe : `rpmbuild` exige un champ License et la licence est réservée au propriétaire (DEC-011). | prise |
| DEC-035 | Les paquets créent les comptes et dossiers de travail (Linux : utilisateur `p4i`, groupe `p4i-operators`) mais n'activent ni ne démarrent le service. Le démarrage est un geste de l'opérateur. Sous macOS le LaunchDaemon est déposé mais pas chargé, et le compte `_p4i` n'est pas créé. La purge Linux conserve `/var/lib/p4i` (rapports et audit du client). | prise |
| DEC-036 | Signature Linux : signature GPG détachée (`.asc`) du `.deb` et du `.rpm` par `packaging/sign.sh`, avec la clé fournie en secret CI. Sans clé, un `.UNSIGNED` accompagne chaque paquet. Windows : signtool sur les exécutables puis le MSI. macOS : codesign avec runtime renforcé, pkgbuild signé, notarytool et stapler. Ces branches signées n'ont pas été exécutées faute de secrets. | prise |
| DEC-037 | `p4i` remplace les caractères non encodables au lieu d'échouer quand sa sortie est redirigée dans une page de code Windows. La commande `p4i-session` est retirée de `pyproject.toml` : `session.py` n'a pas de `main` et la commande installée aurait échoué à l'appel. | prise |
