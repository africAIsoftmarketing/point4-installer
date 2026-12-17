#!/bin/sh
# Construit le .pkg macOS à partir de dist/p4i (PyInstaller onedir, DEC-031).
# Usage : packaging/macos/build-pkg.sh <dist/p4i> <dossier de sortie>
# Signature et notarisation : seulement si P4I_APPLE_INSTALLER_IDENTITY est posée
# (secrets du propriétaire, DEC-013). Sinon un .UNSIGNED accompagne le paquet.
set -eu
src=$1
out=$2
ici=$(cd "$(dirname "$0")" && pwd)
depot=$(cd "$ici/../.." && pwd)
version=$(python3 "$depot/packaging/version.py")
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT

mkdir -p "$stage/usr/local/point4-installer" "$stage/usr/local/bin" "$stage/Library/LaunchDaemons"
cp -a "$src/." "$stage/usr/local/point4-installer/"
for b in p4i p4i-priv p4i-service; do
  ln -s "/usr/local/point4-installer/$b" "$stage/usr/local/bin/$b"
done
cp "$ici/ca.point4.p4i-service.plist" "$stage/Library/LaunchDaemons/"
# Application « Point4 Assistant » : lance l'assistant de l'évaluateur (DEC-043).
app="$stage/Applications/Point4 Assistant.app/Contents"
mkdir -p "$app/MacOS"
sed -e "s|<string>0.0.0</string>|<string>$version</string>|g" "$ici/app/Info.plist" > "$app/Info.plist"
install -m 0755 "$ici/app/point4-assistant" "$app/MacOS/point4-assistant"
plutil -lint "$app/Info.plist"
chmod 0644 "$stage/Library/LaunchDaemons/ca.point4.p4i-service.plist"
plutil -lint "$stage/Library/LaunchDaemons/ca.point4.p4i-service.plist"

mkdir -p "$out"
pkg="$out/point4-installer-${version}.pkg"
set -- --root "$stage" --identifier ca.point4.p4i --version "$version" \
  --install-location / --scripts "$ici/scripts"
if [ -n "${P4I_APPLE_INSTALLER_IDENTITY:-}" ]; then
  set -- "$@" --sign "$P4I_APPLE_INSTALLER_IDENTITY" --timestamp
fi
pkgbuild "$@" "$pkg"
if [ -z "${P4I_APPLE_INSTALLER_IDENTITY:-}" ]; then
  printf 'NON SIGNÉ, NON NOTARISÉ\n%s\n' "$(basename "$pkg")" > "${pkg}.UNSIGNED"
fi
echo "$pkg"
