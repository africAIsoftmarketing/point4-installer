#!/bin/sh
# Signature GPG détachée d'un artefact Linux (DEC-026, DEC-036).
# Sans clé du propriétaire : écrit <artefact>.UNSIGNED et ne prétend rien.
# Avec P4I_GPG_KEY_ID (clé déjà importée dans le trousseau par la CI) :
# produit <artefact>.asc et le vérifie.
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
if [ -z "${P4I_GPG_KEY_ID:-}" ]; then
  printf 'NON SIGNÉ\n%s\n' "$(basename "$artefact")" > "${artefact}.UNSIGNED"
  echo "aucune clé P4I_GPG_KEY_ID : ${artefact}.UNSIGNED écrit, rien n'a été signé"
  exit 0
fi
gpg --batch --yes --pinentry-mode loopback ${P4I_GPG_PASSPHRASE:+--passphrase "$P4I_GPG_PASSPHRASE"} \
  --local-user "$P4I_GPG_KEY_ID" --armor --detach-sign --output "${artefact}.asc" "$artefact"
gpg --batch --verify "${artefact}.asc" "$artefact"
echo "signé : ${artefact}.asc"
