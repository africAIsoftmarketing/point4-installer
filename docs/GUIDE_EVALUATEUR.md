# Guide de l'évaluateur : installer les logiciels avec l'assistant Point4

Ce guide est pour vous si vous faites le diagnostic chez le client et que vous n'êtes pas informaticien. L'assistant vous guide en six étapes. Il ne fait rien sans votre accord, et vous pouvez vous arrêter à tout moment : il reprendra où vous en étiez.

## Avant de commencer

- Le programme Point4 est installé sur l'ordinateur du client (l'opérateur Point4 l'a fait ou vous a remis l'installateur).
- Vous avez le fichier de l'ordonnance (il se termine par `.json`). Il se produit à la fin du questionnaire Express (version 4 ou plus) : section « Ordonnance pour l'assistant d'installation », indiquez les ordinateurs du client puis cliquez « Exporter l'ordonnance (JSON) ». Le questionnaire vous dit aussi quels logiciels l'assistant saura installer et lesquels restent à faire par l'opérateur Point4.
- La personne responsable chez le client est disponible pour valider la liste des logiciels.

## Ouvrir l'assistant

- **Windows** : menu Démarrer → Point4 → « Point4 - Assistant d'installation », ou l'icône « Point4 » sur le bureau. Une fenêtre noire s'ouvre : laissez-la ouverte, c'est le moteur de l'assistant.
- **Mac** : Applications → « Point4 Assistant ».
- **Linux** : menu des applications → « Point4 Assistant ».

L'assistant s'ouvre dans le navigateur. Si la page dit « Lien expiré », relancez simplement l'assistant.

## 1. Ordonnance

![Charger l'ordonnance](images/assistant-1-ordonnance.png)

Choisissez le fichier de l'ordonnance, puis « Charger ». Si le fichier n'est pas valide, l'assistant le dit clairement : demandez un nouveau fichier à Point4.

## 2. Vérification avec le client

![Vérifier la liste](images/assistant-2-verification.png)

L'assistant affiche ce qui sera installé. Parcourez la liste avec la personne responsable. Décochez un logiciel si le client n'en veut pas. « Voir les commandes exactes » montre ce que l'ordinateur fera : utile si un informaticien du client veut vérifier. Cochez la case de confirmation, puis « Approuver cette liste ».

## 3. Questions

![Questions](images/assistant-3-questions.png)

Toutes les questions arrivent ici, avant l'installation, pour que vous puissiez ensuite laisser l'ordinateur travailler. Aucune réponse n'est choisie à votre place. Si vous ne savez pas quoi répondre (un nom de domaine, par exemple), demandez à l'opérateur Point4 : l'installation attendra.

## 4. Installation

![Installation en cours](images/assistant-4b-installation-en-cours.png)

Cliquez sur « Lancer l'installation ». Chaque ligne passe au vert quand elle est terminée.

- **Windows** : une fenêtre « Voulez-vous autoriser cette application à apporter des modifications ? » peut apparaître pour chaque logiciel. Vérifiez qu'elle concerne Point4 (`p4i-priv`), puis acceptez. L'autorisation ne vaut que pour ce logiciel.
- **Mac** : aucune autorisation n'est demandée pour les logiciels de poste.

Si l'installation s'arrête, l'assistant explique pourquoi. « Réessayer » reprend sans refaire ce qui est déjà fait. Si le problème revient, appelez l'opérateur Point4. Si une nouvelle question apparaît (un logiciel déjà présent, par exemple), l'assistant vous renvoie à l'étape des questions.

## 5. Rapport et remise des accès

![Rapport](images/assistant-5-rapport.png)

« Produire le rapport », puis « Ouvrir le rapport » pour le montrer, l'imprimer ou l'enregistrer en PDF.

Les mots de passe créés pendant l'installation sont dans un coffre chiffré. Téléchargez les deux fichiers (le coffre et sa clé), remettez-les **en main propre** à la personne responsable, par exemple sur une clé USB, puis cochez la case et « Confirmer la remise ». L'assistant efface alors sa copie.

## 6. Fin de l'intervention

![Fin](images/assistant-6-fin.png)

- **Désinstaller un logiciel** : seulement si le client le demande. Retapez le nom exact du logiciel pour confirmer. Les données du logiciel peuvent être perdues.
- **Retirer l'agent Point4** : tapez `RETIRER`. Les clés et fichiers de travail de l'agent sont effacés ; le rapport reste. Retirez ensuite le programme lui-même comme indiqué sur la page.

Le bouton « Fermer l'assistant », en haut, arrête l'assistant. Sans activité pendant une heure, il s'arrête seul.

## En cas de doute

Arrêtez-vous et appelez l'opérateur Point4. Tout ce que fait l'assistant est inscrit dans un journal que l'on ne peut pas modifier : l'opérateur verra exactement ce qui s'est passé.
