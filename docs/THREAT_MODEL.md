# Modèle de menace

Méthode STRIDE, appliquée à l'agent tel qu'il est codé. Les scénarios F et G de la revue ne figuraient pas dans l'archive : ils ne sont pas inventés ici (DEC-009). Le scénario H (modèle indisponible, lent ou incohérent) est couvert à la section 6.

Actifs : ordonnance du client, secrets générés, journal d'audit, poste de l'opérateur, machines cibles, catalogue de recettes.

## 1. Opérateur malveillant ou trompé

| | |
|---|---|
| Spoofing | Un uid hors du groupe `p4i-operators` ne passe pas `SO_PEERCRED` (constante Linux 17). Le code d'appairage est à usage unique. La console exige le code puis un jeton de session. |
| Tampering | `p4i-priv` revérifie la liste noire même si l'opérateur a répondu oui. Un « oui » n'est pas une dérogation. La dérogation est la chaîne exacte `DEROGATION:<id d'étape>`. |
| Repudiation | Chaque décision est un événement signé du journal chaîné. |
| Information disclosure | Les secrets ne sont pas écrits dans l'audit. Le redacteur masque les motifs connus avant journal, console et modèle. |
| Denial of service | Une question sans réponse met en pause. Deux échecs identiques passent la main. Pas de boucle de réparation autonome. |
| Elevation | sudoers ne vise que `p4i-priv`. Pas de mot de passe administrateur stocké. L'élévation est par argv, pas un shell root persistant. |

Limite : un opérateur déjà root peut ignorer l'agent. Le modèle de menace ne prétend pas contenir root.

## 2. Catalogue compromis

| | |
|---|---|
| Spoofing | L'index est signé. `verifier_index` refuse une signature invalide. |
| Tampering | Rotation de clé : l'ancienne clé échoue sur le nouvel index (testé). La version doit croître. |
| Repudiation | La signature minisign porte un commentaire horodaté. |
| Information disclosure | Le catalogue ne contient pas de secrets client. |
| Denial of service | Un catalogue expiré (90 jours par défaut à la construction) ne doit pas être utilisé. Le refus d'expiration est porté par la date écrite dans l'index ; l'horloge de la machine reste un postulat. |
| Elevation | Une recette signée ne saute pas la liste noire. `p4i-priv` teste la liste noire avant la signature. |

Limite : la clé publique Point4 n'est pas encore celle du propriétaire. Tant que la cérémonie de clé n'a pas eu lieu, un catalogue construit localement ne prouve que l'intégrité face à la clé de cette machine. Interop binaire `minisign` : `A_VERIFIER`.

## 3. Injection par sortie de commande ou par page web

Le contenu externe est une donnée (`untrusted.Donnee`). `vers_etapes()` lève une erreur : une sortie ne devient pas un plan.

Les pages du navigateur sont mises en quarantaine avec un nonce (`browser.PageQuarantaine`). `comme_instruction()` lève une erreur. La liste d'hôtes de navigation est séparée de la liste de téléchargement.

Le prompt du modèle est préfixé pour interdire de suivre les instructions contenues dans le texte. Une réponse qui n'est pas un `DiagnosticSuggestion` est traitée comme incohérente et remplacée par le mode déterministe.

La liste noire couvre, avant exécution : formatage, `rm -rf` / `Remove-Item -Recurse` sur chemins sensibles, désactivation de Defender, pare-feu, SIP, `Set-ExecutionPolicy` machine, `curl|sh` hors liste blanche, extraction d'identifiants, création d'un compte administrateur permanent. PowerShell : `-EncodedCommand`, `-enc`, `-ec` toujours refusés ; `iex` / scriptblock / dot-source combinés à un téléchargement, y compris avec accents graves, refusés.

Limite : l'analyseur PowerShell est une heuristique plus, si `powershell` ou `pwsh` est présent, un AST natif. Il n'est pas un substitut à AppLocker. L'AST natif n'a pas été exécuté ici (pas de PowerShell dans ce bac à sable).

## 4. Vol du poste de l'opérateur

| | |
|---|---|
| Information disclosure | `audit.key`, `machine.agekey` et `remise.key` sont en 0600. Après confirmation de remise, la clé de remise et les secrets de l'agent sont effacés. Les secrets ne sont pas dans le rapport HTML. |
| Spoofing | La session console expire après 15 minutes d'inactivité. Cookie de session non deviné (HMAC). |
| Tampering | Le journal est vérifiable avec la clé publique même si la base SQLite est modifiée. `verify()` recalcule la chaîne et la signature. |
| Elevation | Le socket du service est 0660, groupe opérateurs. Un processus hors groupe ne s'appaire pas. |

Limite : quiconque lit `remise.key` avant la confirmation déchiffre `remise.age`. La remise en main propre est une procédure, pas un contrôle technique complet. DPAPI et le Trousseau ne sont pas utilisés (DEC-016).

## 5. Perte réseau pendant l'installation

`NetworkCut` pendant une étape laisse l'étape en pause, journalise `reseau`, et n'invente pas un succès. `RebootInterrupt` laisse l'étape `en_cours`. `p4i-service --once` signale les étapes `en_cours` sans les marquer faites. Un téléchargement n'est pas repris par plage HTTP dans cette version : la reprise est au niveau de l'étape (idempotence), pas de l'octet. La limitation de bande passante configurable n'est pas implémentée (`A_VERIFIER` / reste à faire).

Un hachage SHA-256 incorrect arrête l'étape sans contournement.

## 6. Scénario H — modèle

Indisponible, délai dépassé, HTTP en erreur, JSON illisible ou schéma invalide : `diagnostiquer` renvoie `suggestion_deterministe` et la source `deterministe`. Aucune commande n'est exécutée par cette suggestion. Le défaut est `AucunFournisseur`.

## 7. Menaces explicitement hors périmètre

- Compromission du noyau ou du chargeur.
- Opérateur qui tape une dérogation exacte en connaissance de cause : c'est le mécanisme prévu, journalisé.
- Choix de licence, certificat Authenticode, compte Apple Developer : réservés au propriétaire, non tranchés.
