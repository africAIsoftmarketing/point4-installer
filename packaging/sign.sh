#!/bin/sh
# Marque un artefact comme NON SIGNÉ si aucune clé du propriétaire n'est fournie.
# N'invente pas une signature. Ne supprime pas le marqueur.
# Usage : packaging/sign.sh chemin/vers/artefact
set -eu
if [ "$#" -ne 1 ]; then
  echo "usage: sign.sh <artefact>" >&2
  exit 2
fi
artefact=$1
if [ ! -f "$artefact" ]; then
  echo "fichier absent: $artefact" >&2
  exit 2
fi
if [ -z "${P4I_GPG_KEY:-}" ]; then
  printf 'NON SIGNÉ\n%s\n' "$(basename "$artefact")" > "${artefact}.UNSIGNED"
  echo "aucune clé P4I_GPG_KEY : ${artefact}.UNSIGNED écrit, rien n'a été signé"
  exit 0
fi
echo "P4I_GPG_KEY est posée mais ce script ne signe pas encore : cérémonie réservée au propriétaire" >&2
exit 3
