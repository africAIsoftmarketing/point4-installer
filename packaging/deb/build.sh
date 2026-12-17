#!/bin/sh
# Construit le .deb à partir de dist/p4i (PyInstaller onedir, DEC-031).
# Usage : packaging/deb/build.sh <dist/p4i> <dossier de sortie>
# Le paquet n'est PAS signé ici : voir packaging/sign.sh (DEC-026, DEC-036).
set -eu
src=$1
out=$2
ici=$(cd "$(dirname "$0")" && pwd)
depot=$(cd "$ici/../.." && pwd)
version=$(python3 "$depot/packaging/version.py")
arch=$(dpkg --print-architecture)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT

install -d "$stage/opt/point4-installer" "$stage/usr/bin" \
  "$stage/lib/systemd/system" "$stage/etc/sudoers.d" "$stage/DEBIAN"
cp -a "$src/." "$stage/opt/point4-installer/"
for b in p4i p4i-priv p4i-service; do
  ln -s "/opt/point4-installer/$b" "$stage/usr/bin/$b"
done
install -m 0644 "$depot/packaging/linux/p4i.service" "$stage/lib/systemd/system/p4i.service"
install -D -m 0644 "$depot/packaging/linux/point4-assistant.desktop" "$stage/usr/share/applications/point4-assistant.desktop"
install -m 0440 "$depot/packaging/linux/sudoers-p4i" "$stage/etc/sudoers.d/p4i"
# Un sudoers invalide casserait sudo sur la machine du client.
visudo -cf "$stage/etc/sudoers.d/p4i"

sed -e "s/^Version: .*/Version: $version/" -e "s/^Architecture: .*/Architecture: $arch/" \
  "$ici/DEBIAN/control" > "$stage/DEBIAN/control"
for s in postinst postrm; do
  install -m 0755 "$ici/DEBIAN/$s" "$stage/DEBIAN/$s"
done
printf '/etc/sudoers.d/p4i\n' > "$stage/DEBIAN/conffiles"

mkdir -p "$out"
deb="$out/point4-installer_${version}_${arch}.deb"
dpkg-deb --root-owner-group --build "$stage" "$deb"
echo "$deb"
