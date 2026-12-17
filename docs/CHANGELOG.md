# Journal

## Non publié — 2026-12-17

- Assistant de l'évaluateur dans le navigateur, en six étapes, avec raccourci « Point4 » dans chaque paquet (DEC-043, `docs/GUIDE_EVALUATEUR.md`).
- Élévation par étape via p4i-priv : UAC, sudo, pkexec, osascript (DEC-040).
- `p4i uninstall` et `p4i logiciels` : désinstallation tirée des recettes, nom retapé (DEC-041).
- `p4i uninstall-agent` par système, Windows compris (DEC-039).
- Correctif : les fichiers des recettes sont écrits sur le vrai système (DEC-038).
- Correctif : un téléchargement absent donne un échec propre.
- Question de port occupé honnête et posée dès l'étape des questions (DEC-044).

## Non publié — 2026-12-14

- Tests sautés selon la plateforme là où l'API n'existe pas (DEC-029).
- Recettes, schémas et locales inclus dans le wheel et dans l'exécutable gelé (DEC-030).
- Gel PyInstaller onedir : `p4i`, `p4i-priv`, `p4i-service` (DEC-031).
- Paquets `.deb` (construit et testé), MSI WiX v5, `.pkg`, `.rpm` sous condition de licence (DEC-032, DEC-034).
- Workflow `build.yml` : construction, essai, installation et retrait sur les trois systèmes ; signature seulement avec les secrets du propriétaire (DEC-036).
- Étiquettes `mN-done` renommées `mN-code` (DEC-033).
- Retrait de la commande `p4i-session` déclarée sans point d'entrée (DEC-037).

## 0.2.0 — 2026-12-11

Première implémentation des jalons M1 à M7 dans ce dépôt.

- Moteur déterministe, audit chaîné, recettes Linux du premier lot, CLI.
- Recettes Windows et macOS avec les condensats réellement lus le 2026-12-11, et `A_VERIFIER` là où la source n'a pas répondu.
- Console locale, quarantaine navigateur, fournisseur de modèle sans outils.
- Modèles d'empaquetage non signés, paquet hors ligne à manifeste SHA-256.

Non inclus, volontairement : choix de licence, certificat Authenticode, notarisation Apple, installation réelle sur VM vierge, transfert Vaultwarden des secrets.

Les numéros de version des recettes sont des épingles datées, pas une promesse que 0.2.0 les réinstalle toutes seules sur un serveur.
