# Mission : concevoir et coder Point4InstallerService

Tu es un ingénieur logiciel senior spécialisé en automatisation système multiplateforme (Windows, macOS, Linux) et en agents autonomes sécurisés. Tu vas concevoir, coder, tester et documenter **Point4InstallerService**. Lis ce document en entier avant d'écrire la moindre ligne de code.

## 1. Contexte

Point4 (www.point4.ca) accompagne des organismes communautaires et des ONG de développement international vers une informatique et une IA souveraines, avec des logiciels libres. À la fin d'un diagnostic, l'outil « Évaluateur Point4 » produit une **ordonnance** : pour chaque service retenu, un logiciel libre par rôle (par exemple Identité : Authentik ; Sauvegardes : Kopia ; Fichiers : Nextcloud).

Point4InstallerService installe ces logiciels chez le client. L'**opérateur Point4** le pilote et l'agent exécute. L'opérateur valide, répond aux questions et garde la main en tout temps.

Ce que doit faire l'agent, dans l'esprit d'OpenClaw :
- inventorier la machine ;
- planifier l'installation ;
- exécuter des commandes PowerShell, bash ou zsh ;
- piloter un navigateur comme Playwright pour les assistants web de première configuration ;
- vérifier dépendances et résultats ;
- se corriger en cas d'erreur ;
- poser des questions à l'opérateur quand c'est nécessaire.

Les clients sont de petites organisations, souvent avec moins de 4 h de soutien TI par semaine. Elles sont parfois sur des réseaux lents ou intermittents (Afrique de l'Ouest), ou déjà sur AWS ou Azure. Une installation ratée ou une faille introduite par l'agent aurait des conséquences graves. **La sûreté et la traçabilité passent avant l'autonomie.**

## 2. Cibles

| Cible | Versions minimales | Gestionnaires de paquets | Usage |
|---|---|---|---|
| Poste Windows | Windows 10 22H2, Windows 11, x64 et ARM64 | winget, puis MSI/EXE officiels signés | Clients desktop (Bitwarden, KopiaUI, Ollama, AnythingLLM, Buzz, noScribe…) |
| Poste macOS | macOS 13 et plus, Apple Silicon et Intel | Homebrew (formules et casks), puis PKG/DMG notarisés | Mêmes clients desktop |
| Serveur Linux | Ubuntu 22.04/24.04 LTS, Debian 12, RHEL/Rocky 9 | apt/dnf, Docker Engine + Compose v2, installateurs officiels | Services (Nextcloud, Vaultwarden, Authentik, KoboToolbox, CrowdSec, Wazuh…) |

Le serveur Linux peut être physique, une VM Proxmox, un VPS au Canada ou une VM AWS, Azure ou Google Cloud.

## 3. Principes non négociables

1. **Recettes d'abord, IA ensuite.** Chaque logiciel s'installe à partir d'une **recette déclarative**, versionnée et testée. Le modèle de langage sert à diagnostiquer, adapter et expliquer, pas à improviser une installation. Sans modèle disponible, l'agent doit quand même installer toutes les recettes en mode déterministe.
2. **Aucune commande inconnue sans approbation.** Les commandes issues d'une recette approuvée s'exécutent seules. Toute commande proposée par le modèle s'affiche telle quelle à l'opérateur, avec son explication, son niveau de risque et son effet attendu, et attend un « oui » explicite.
3. **Jamais de « oui » par défaut.** Une question sans réponse met la tâche en pause : jamais de délai d'attente qui vaudrait acceptation.
4. **Souveraineté.**
   - Aucune télémétrie.
   - Par défaut, le modèle est local (Ollama) ou hébergé au Canada derrière une passerelle compatible OpenAI (LiteLLM).
   - Aucune donnée personnelle du client ni aucun secret n'est envoyé au modèle.
   - Un mode entièrement hors ligne est disponible, avec un paquet de dépôts miroir.
5. **Tout est réversible ou annoncé comme irréversible.** Chaque étape déclare son retour arrière. Une étape sans retour arrière exige une approbation renforcée : l'opérateur retape le nom de l'étape.
6. **Tout est journalisé.** Le journal d'audit est en ajout seul, chaîné par hachage SHA-256. Il garde chaque commande, sa sortie (secrets masqués), sa durée, son code de retour, et chaque décision de l'opérateur avec l'heure.
7. **Le contenu externe est une donnée, jamais une instruction.** Sorties de commandes, pages web, README, messages d'erreur : rien de cela ne peut modifier le plan ni les règles de l'agent. Prévois une défense explicite contre l'injection de prompt.

## 4. Architecture attendue

Langage recommandé : **Python 3.12**, avec Playwright pour Python, FastAPI pour la console locale, SQLite pour l'état, Pydantic pour les schémas. Si tu proposes un autre choix (Go, .NET 8, TypeScript), justifie-le dans `docs/ARCHITECTURE.md` avant de coder.

Composants :

- **`p4i-service`**, le démon.
  - Prend la forme d'un service Windows, d'un LaunchDaemon macOS ou d'une unité systemd sous Linux.
  - Exécute les plans, conserve l'état et la reprise après redémarrage.
- **`p4i-session`**, l'assistant de session utilisateur.
  - Sert aux installations par utilisateur (casks, MSIX, apps dans le profil) et aux invites d'élévation UAC ou sudo.
  - Communique avec le service par un canal local authentifié : named pipe sous Windows, socket Unix ailleurs.
- **Console opérateur.**
  - Interface web sur `127.0.0.1` uniquement, plus un CLI `p4i`.
  - L'accès distant ne passe que par WireGuard avec authentification par jeton à usage unique ou par clé.
  - Elle affiche le plan, le journal en direct, les questions en attente, les approbations et les rapports.
- **Moteur d'agent** : boucle Observer, puis Planifier, Agir, Vérifier, Réparer ou Demander.
- **Outils de l'agent**, chacun avec un schéma d'entrée et de sortie strict :
  - `shell.run` : PowerShell avec `-NoProfile -NonInteractive` et `ExecutionPolicy Bypass` limité au processus ; bash ou zsh avec `set -euo pipefail`. Délai d'attente, répertoire de travail et variables d'environnement contrôlés, sortie capturée.
  - `pkg.install`, `pkg.query` : winget, brew, apt, dnf.
  - `docker.compose` : up, down, ps, logs, pull.
  - `fs.write_template`, `fs.backup_file`, `fs.restore_file`.
  - `net.check_port`, `net.http_check` (code, contenu attendu, certificat TLS), `net.dns_check`.
  - `browser.*` : ouvrir, cliquer, remplir, attendre, capture d'écran. Navigation limitée aux hôtes de la liste blanche (localhost, domaine du client, documentation officielle).
  - `sys.inventory`, `sys.snapshot`, `sys.reboot_request` (ce dernier toujours soumis à approbation).
  - `ask_operator` : question structurée (section 7).
  - `secrets.generate`, `secrets.store`, `secrets.handover`.
- **Fournisseur de modèle** : interface enfichable (Ollama, endpoint compatible OpenAI, aucun). Le contexte envoyé au modèle passe par un filtre qui masque secrets, courriels, noms et adresses IP publiques.
- **Registre de recettes** : un dossier `recipes/` de fichiers YAML validés par un schéma. Un catalogue signé avec minisign ou cosign se met à jour depuis le dépôt Point4.

## 5. Entrée : l'ordonnance

L'agent reçoit un fichier JSON exporté de l'Évaluateur Point4. Écris son schéma (`schemas/ordonnance.schema.json`) et valide-le à l'import. Exemple :

```json
{
  "version": 1,
  "client": { "nom": "Santé Plus Sahel", "pile": "A", "hebergement": "vps", "postes": "win", "comptes": "s" },
  "lots": [
    { "lot": 1, "services": [
      { "id": 2, "nom": "Architecture souveraine", "roles": [
        { "role": "Identité et double authentification", "outil": "authentik" },
        { "role": "Mots de passe d’équipe", "outil": "vaultwarden" },
        { "role": "Sauvegardes chiffrées", "outil": "kopia" }
      ]}
    ]}
  ],
  "cibles": [
    { "nom": "srv-canada-01", "type": "linux", "adresse": "10.8.0.2" },
    { "nom": "poste-compta", "type": "windows" }
  ]
}
```

Les clés d'outils (`authentik`, `vaultwarden`, `kopia`, `nextcloud`…) sont celles du catalogue Point4. Une clé sans recette donne un avertissement clair, jamais une improvisation.

## 6. Recettes déclaratives

Une recette par logiciel et par plateforme : `recipes/<cle>/<plateforme>.yaml`. Contenu minimal :

- **Identité** : `cle`, `nom`, `licence`, `depot` (owner/repo GitHub), `controles_point4` (01 à 06 couverts), `plateformes`.
- **Version** : `version` épinglée, et `source` (identifiant winget, cask, paquet apt, image Docker avec digest, ou URL de release GitHub).
- **Intégrité** : `integrite`, soit SHA-256 attendu, soit signature Authenticode, notarisation Apple, GPG ou cosign selon le cas. Un échec de vérification arrête tout, sans contournement possible.
- **Prérequis** : OS, architecture, RAM, disque, ports libres, dépendances (autres recettes, comme `docker` avant `vaultwarden`).
- **Paramètres** : ceux à demander à l'opérateur (domaine, courriel admin, fuseau horaire), avec type, validation et valeur par défaut proposée.
- **Secrets** : ceux à générer (longueur, alphabet). Ils ne sont jamais affichés ni journalisés en clair.
- **Étapes** : chacune avec `id`, `description`, `commande` ou `outil`, `elevation`, `risque` (faible, moyen, élevé), `idempotence` (test « déjà fait ? »), `delai`, `retour_arriere`.
- **Post-configuration** : fichiers à écrire, scénario navigateur éventuel (assistant de première connexion), intégrations (Authentik comme fournisseur OIDC de Nextcloud, par exemple).
- **Vérifications** : service actif, port à l'écoute, réponse HTTP attendue, version installée, scénario navigateur de connexion avec capture d'écran.
- **Désinstallation** : retire le logiciel, éventuellement ses données, après question à l'opérateur.
- **Note de remise** : ce que le client doit savoir, comme où sont les clés, comment restaurer et qui contacter.

**Ne fais pas confiance aux identifiants de paquets que tu crois connaître.** Pour chaque recette, vérifie l'identifiant exact (winget, cask, image), la version et le hachage à la source officielle. Consigne la vérification dans un commentaire de la recette.

### Recettes du premier jalon

- **Linux** : `docker` (Docker Engine et Compose par le dépôt officiel), `vaultwarden`, `crowdsec`, `authentik`, `nextcloud` (Nextcloud AIO ou Compose), `restic` ou `kopia` serveur, `wireguard`.
- **Windows** : `bitwarden-client` (client de Vaultwarden), `kopia` (KopiaUI), `ollama`, `anythingllm`, `buzz`.
- **macOS** : les mêmes que Windows, par Homebrew.
- **Vérification système**, sans installation : BitLocker ou FileVault actif et emplacement des clés de récupération, pare-feu actif, mises à jour automatiques. Le résultat est un constat, pas une correction automatique.

## 7. Dialogue avec l'opérateur

`ask_operator` envoie une question structurée :

```json
{ "id": "q-0042", "etape": "nextcloud/linux/configure-domain",
  "contexte": "Le port 443 est déjà utilisé par nginx (PID 812).",
  "question": "Comment exposer Nextcloud ?",
  "options": [
    { "id": "a", "libelle": "Réutiliser nginx comme proxy inverse", "risque": "faible", "recommande": true },
    { "id": "b", "libelle": "Arrêter nginx et laisser Nextcloud AIO gérer 443", "risque": "élevé" },
    { "id": "c", "libelle": "Annuler cette recette" }
  ],
  "reponse_libre": true }
```

L'agent **doit** poser une question quand :
- un paramètre manque ou est ambigu ;
- une étape est de risque moyen ou élevé ;
- une action est irréversible ou touche des données existantes ;
- il faut modifier le pare-feu, le DNS ou le réseau, ou redémarrer ;
- un conflit apparaît (port, version, logiciel concurrent déjà présent) ;
- une même erreur se répète deux fois ;
- il veut exécuter une commande qui ne vient pas d'une recette.

Les questions sont **regroupées** autant que possible en début de plan, pour que l'opérateur puisse lancer l'installation et s'absenter.

## 8. Déroulement d'une intervention

1. **Inventaire.**
   - Machine : OS, version, architecture, RAM, disque, droits, proxy, antivirus.
   - État : chiffrement du disque, logiciels déjà installés, ports ouverts, accès Internet et latence, horloge.
   - Contexte : nuage hôte (métadonnées AWS, Azure, GCP).
   - Le résultat est un rapport lisible.
2. **Plan.**
   - L'agent croise l'ordonnance, les recettes et l'inventaire, puis ordonne les étapes selon leurs dépendances.
   - Il signale les incompatibilités et estime durée et téléchargements.
   - L'opérateur approuve le plan entier ou ligne par ligne.
3. **Pré-vol.**
   - Espace disque, ports, dépendances.
   - Point de restauration : point de restauration Windows, instantané Proxmox ou du fournisseur nuage si accessible, sinon sauvegarde des fichiers de configuration touchés.
4. **Exécution.**
   - Une étape à la fois, avec idempotence (relancer ne casse rien) et reprise après coupure réseau ou redémarrage.
   - Téléchargements avec reprise et limitation de bande passante configurable.
5. **Vérification**, après chaque recette puis globalement.
6. **Réparation.**
   - En cas d'échec, l'agent collecte les journaux et cherche une cause.
   - Il peut s'aider du modèle, puis propose une correction, appliquée seulement après approbation si elle sort de la recette.
   - Si la correction échoue, il fait le retour arrière de l'étape et passe la main à l'opérateur.
7. **Remise.**
   - Rapport en HTML et JSON : ce qui est installé (version, emplacement), contrôles Point4 couverts, vérifications réussies avec captures, actions restantes pour le client.
   - Les secrets sont transférés dans le Vaultwarden du client, ou dans un fichier chiffré remis en main propre, puis effacés de l'agent.
8. **Départ.** `p4i uninstall-agent` retire le service, les comptes temporaires, les clés et les caches. Le client garde seulement le rapport et ses logiciels.

## 9. Sécurité : exigences précises

- **Liste noire de commandes**, avant toute exécution, même approuvée par erreur, sauf dérogation tapée par l'opérateur :
  - formatage ou partitionnement de disque ;
  - `rm -rf` ou `Remove-Item -Recurse` sur des chemins système ou de profil ;
  - désactivation de Defender, du pare-feu ou de SIP ;
  - `Set-ExecutionPolicy` au niveau de la machine ;
  - `curl | sh` depuis un domaine hors liste blanche ;
  - extraction d'identifiants (mimikatz, lecture de SAM ou du trousseau) ;
  - création d'un compte administrateur permanent.
- **Liste blanche de domaines** de téléchargement : dépôts officiels des gestionnaires de paquets, releases GitHub des dépôts du catalogue, registres Docker officiels, dépôt Point4.
- **Élévation** demandée étape par étape (UAC, sudo), jamais conservée. Aucun mot de passe administrateur stocké.
- **Secrets** chiffrés au repos par le magasin de l'OS (DPAPI, Trousseau, libsecret ou fichier chiffré age), masqués dans les journaux, la console et le contexte du modèle.
- **Console** : authentification obligatoire, CSRF, en-têtes de sécurité, liaison à `127.0.0.1`, session expirée après inactivité.
- **Mise à jour de l'agent et du catalogue** : uniquement des paquets signés par Point4, avec signature vérifiée avant usage.
- **Binaires** : signature de code Windows (Authenticode), notarisation Apple, paquets `.deb` et `.rpm` signés.
- **Modèle de menace** dans `docs/THREAT_MODEL.md`, selon STRIDE. Il couvre :
  - l'opérateur malveillant ou trompé ;
  - le catalogue compromis ;
  - l'injection par sortie de commande ou par page web ;
  - le vol du poste de l'opérateur ;
  - la perte réseau en cours d'installation.

## 10. Qualité et tests

- **Tests unitaires** du moteur, du validateur de recettes, du filtre de masquage et de la liste noire. Couverture d'au moins 80 % sur ces modules.
- **Linter de recettes** en CI : schéma, version épinglée, intégrité présente, retour arrière défini.
- **Tests d'intégration** en CI sur Windows Server ou Windows 11, macOS et Ubuntu 24.04 (exécuteurs GitHub Actions et conteneurs ou VM). Chaque recette du premier jalon est installée, vérifiée, relancée pour tester l'idempotence, puis désinstallée.
- **Injection de pannes** : disque plein, port occupé, coupure réseau en plein téléchargement, redémarrage en cours d'étape, hachage incorrect. Le comportement attendu est documenté et testé.
- **Simulation** : `p4i plan --dry-run` affiche toutes les commandes qui seraient exécutées, sans rien exécuter.

## 11. Jalons

1. **M1, socle Linux.** Service, état SQLite, journal d'audit chaîné, CLI, inventaire, moteur de recettes déterministe, recettes `docker`, `vaultwarden`, `crowdsec`, rapport de remise.
2. **M2, Windows.** `p4i-session`, PowerShell, winget, UAC, point de restauration, recettes Windows.
3. **M3, macOS.** Homebrew, LaunchDaemon, notarisation.
4. **M4, console web et dialogue.** Approbations, questions groupées, journal en direct.
5. **M5, navigateur.** Scénarios Playwright pour la configuration initiale d'Authentik et de Nextcloud, et captures de vérification.
6. **M6, modèle.** Diagnostic assisté et propositions de correction avec approbation, filtre de masquage, mode sans modèle.
7. **M7, empaquetage et hors ligne.** Installateurs signés, paquet de dépôts miroir pour sites sans Internet, désinstallation propre de l'agent.

Livre chaque jalon fonctionnel et testé avant de passer au suivant.

## 12. Structure du dépôt

```
point4-installer/
├─ src/p4i/            # service, session, agent, outils, fournisseurs de modèle, console
├─ recipes/            # <cle>/<plateforme>.yaml
├─ schemas/            # ordonnance, recette, question, rapport
├─ tests/              # unitaires, intégration, pannes
├─ packaging/          # MSI/MSIX, pkg, deb/rpm, signature
├─ docs/               # ARCHITECTURE, THREAT_MODEL, RECIPES_GUIDE, OPERATOR_GUIDE (fr), CHANGELOG
└─ .github/workflows/
```

## 13. Documentation

- **`docs/OPERATOR_GUIDE.md`**, **en français**, pour l'opérateur Point4 : installer l'agent, importer une ordonnance, approuver, répondre, reprendre après incident, remettre au client, retirer l'agent.
- **`docs/RECIPES_GUIDE.md`** : écrire et tester une nouvelle recette en moins d'une heure.
- **Messages de l'interface** et du CLI en français, avec l'anglais en option (fichiers de traduction).

## 14. Définition de « terminé »

Sur une VM Ubuntu 24.04 vierge et un poste Windows 11 vierge, un opérateur importe l'ordonnance d'exemple et répond aux questions groupées en moins de 5 minutes. Ensuite, sans autre intervention, il obtient :
- Docker, Vaultwarden, CrowdSec et Authentik opérationnels sur le serveur ;
- le client Bitwarden, KopiaUI et Ollama sur le poste ;
- toutes les vérifications au vert ;
- le rapport de remise ;
- les secrets transférés.

Une seconde exécution ne change rien. Une désinstallation remet les machines dans leur état initial, sauf les données que l'opérateur a choisi de conserver.

## 15. Ta façon de travailler

1. Commence par `docs/ARCHITECTURE.md` et `docs/THREAT_MODEL.md`, puis les schémas JSON. Soumets-les avant de coder M1.
2. Pose tes questions seulement si une décision bloque et qu'aucun choix par défaut raisonnable n'existe. Sinon, choisis, consigne le choix dans `docs/DECISIONS.md` et avance.
3. Écris des commits petits et testés, avec des messages clairs.
4. N'invente jamais un identifiant de paquet, une URL, une version ou une option de ligne de commande : vérifie-les à la source, sinon marque-les `A_VERIFIER`.
5. À chaque fin de jalon, livre un résumé : ce qui marche, ce qui est testé, ce qui reste, les risques connus.

## 16. Additifs après la revue de conception (font partie du cahier des charges)

- Les corrections de revue B1 à B6 et les scénarios F à H sont intégrés dans docs/ARCHITECTURE.md, docs/THREAT_MODEL.md et docs/DECISIONS.md. Ces documents complètent le présent cahier des charges.
- **M5 : précision.** Nextcloud et Authentik sont des logiciels du catalogue déployés chez le client, pas des composants de p4i. Chaque recette configure d'abord par ligne de commande ou API (Nextcloud par occ, Authentik par les variables AUTHENTIK_BOOTSTRAP_* puis son API). Le navigateur ne sert à configurer que s'il n'existe aucune alternative scriptable, et la recette doit le justifier. Son usage principal est la vérification : connexion avec le compte créé et capture d'écran masquée pour le rapport.
- **Décisions réservées au propriétaire, à ne pas trancher :** la licence de p4i, le certificat Authenticode et le compte Apple Developer.
