# Guide de l'opérateur Point4

Public : opérateur Point4, pas le client final. Les messages du CLI sont en français. Ajoutez `--lang en` pour l'anglais.

Ce guide décrit le comportement du code 0.2.0. Il ne décrit pas une installation déjà réussie sur une VM vierge : cette installation n'a pas été faite ici. Voir `docs/PROGRESS.md`.

## 1. Installer l'agent pour un essai

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
p4i --help
```

Python 3.10 ou plus récent. Les recettes Linux visent Ubuntu 24.04. Le service de production doit tourner sous l'utilisateur `p4i`, pas sous root. Les étapes privilégiées passent par `p4i-priv` (voir `packaging/linux/`).

Ne lancez pas `p4i apply` sur une machine dont vous n'acceptez pas de modifier les paquets. `plan --dry-run` n'exécute rien.

## 2. Importer une ordonnance

```bash
p4i --home var import examples/ordonnance-linux.json
```

Le fichier est validé contre `schemas/ordonnance.schema.json`. Une clé d'outil sans recette pour la plateforme donne un avertissement. Rien n'est improvisé à la place.

## 3. Lire le plan

```bash
p4i --home var plan --plateforme linux --dry-run
```

La sortie liste les commandes qui seraient lancées et le nombre de questions groupées. Aucune n'est exécutée. Relisez chaque ligne. Une recette marquée `A_VERIFIER` (WireGuard, AnythingLLM, certaines bouteilles Homebrew) ne doit pas être appliquée sur un client tant que la version et le condensat n'ont pas été revus à la source officielle.

## 4. Répondre

Les questions sont posées avant les étapes. Sans réponse, l'exécution s'arrête. Il n'y a pas de oui par défaut.

Créez un fichier JSON :

```json
{
  "reponses": {
    "q-risque-wireguard-paquet": { "option": "oui" }
  },
  "params": {}
}
```

Les identifiants réels sont ceux affichés par le plan (préfixe `q-risque-` pour une étape moyenne, élevée, irréversible ou réseau). Pour une étape irréversible, le champ `texte` doit être exactement l'identifiant de l'étape, pas le mot oui.

Les étapes à risque faible (la plupart des étapes Docker, Vaultwarden, CrowdSec, restic) exigent en plus l'approbation du plan :

```bash
p4i --home var apply --plateforme linux --approuver-plan --reponses reponses.json
```

`--approuver-plan` ne répond pas aux questions de risque moyen ou élevé. Il ne contourne pas la liste noire. Un « oui » sur une commande interdite échoue. Seule la chaîne `DEROGATION:<id d'étape>`, tapée dans `texte`, est une dérogation, et elle est journalisée.

`apply` utilise le vrai sous-processus. Sur ce dépôt, les tests passent par un faux exécuteur. Ne confondez pas les deux.

## 5. Reprendre après un incident

- Coupure réseau pendant une étape : statut `pause`. Corrigez le réseau, relancez `apply`. L'idempotence (code 0) saute ce qui est déjà fait.
- Redémarrage au milieu d'une étape : l'étape reste `en_cours`. `p4i-service --home var --once` l'affiche et ne la marque pas réussie.
- Deux échecs identiques : pause, à vous de trancher. Le retour arrière déclaré est tenté avant la pause.
- Hachage incorrect : échec dur. Ne forcez pas.
- Disque plein : échec, retour arrière, pas de nouvelle tentative silencieuse au-delà de deux fois.

Vérifier le journal :

```bash
p4i --home var audit verify
```

Un journal modifié sans la clé privée ne passe pas la vérification.

## 6. Remettre au client

Le flux de remise est dans l'API Python `Flow.remettre` puis `Flow.confirmer_remise` (pas encore une sous-commande CLI dédiée). Il écrit :

- `var/rapports/rapport.json` et `rapport.html` ;
- `var/rapports/remise.age` (secrets chiffrés) ;
- `var/rapports/remise.key` (clé privée age, une seule fois, mode restreint).

Remettez `remise.key` en main propre, hors du rapport HTML. Ensuite seulement, confirmez la remise : la clé, `secrets.age` et `machine.agekey` sont effacés. Le rapport et les logiciels du client restent.

Le rapport ne contient pas les clés de récupération BitLocker ou FileVault : seulement un constat (chiffrement actif ou non, emplacement du protecteur).

Le dépôt dans Vaultwarden via l'API n'est pas branché. N'annoncez pas ce transfert comme fait.

## 7. Retirer l'agent

```bash
p4i --home var uninstall-agent
p4i --home var uninstall-agent --root / --appliquer
```

Sans `--appliquer`, la commande liste ce qui serait retiré. Elle vise l'unité systemd, le sudoers, la configuration `wg-p4i`, les clés et le cache de l'agent. Elle ne désinstalle pas Docker, Vaultwarden, CrowdSec, restic, ni les logiciels du poste. Le rapport est conservé.

`--root /` sur une machine réelle efface ces chemins s'ils existent. Ne le lancez pas pour essayer.

## 8. Console locale et assistant

Pour un évaluateur qui n'est pas informaticien : `docs/GUIDE_EVALUATEUR.md` (raccourci « Point4 », six étapes). Pour l'opérateur distant : `p4i console --wg-ip <IP wg-p4i>` affiche un code d'appairage à usage unique.

### Détails (ancienne section)

```bash
python -m p4i.console
```

L'écoute par défaut est `127.0.0.1:8765`. Un bind sur `0.0.0.0` est refusé par le code. L'accès distant prévu est l'adresse de `wg-p4i`, passée explicitement, pas une IP quelconque. Le code d'appairage est affiché au démarrage. La session tombe après 15 minutes sans activité.

## 9. Ce que vous ne devez pas faire

- Accepter une recette `A_VERIFIER` pour un client.
- Coller une sortie de commande ou une page web dans le plan.
- Envoyer l'ordonnance ou les secrets à un modèle cloud non convenu. Le défaut est : pas de modèle.
- Signer un paquet avec une clé qui n'est pas celle du propriétaire. Les modèles d'installeur sont marqués NON SIGNÉ.
