# Paquet RPM de p4i, à partir de dist/p4i (PyInstaller onedir, DEC-031).
# NON SIGNÉ par défaut : rpmsign n'est appelé par build.yml que si la clé
# GPG du propriétaire est fournie (DEC-036).
# La licence n'est pas choisie (DEC-011) : rpmbuild exige le champ License,
# donc build.yml ne construit ce paquet que si la variable P4I_LICENCE existe.
# Ne jamais remplacer p4i_licence par une licence devinée.
#
# rpmbuild -bb packaging/rpm/p4i.spec \
#   --define "p4i_version 0.2.0" --define "p4i_licence <SPDX>" \
#   --define "p4i_dist $PWD/dist/p4i" --define "p4i_depot $PWD"

%global debug_package %{nil}
%global __strip /bin/true
%global _build_id_links none

Name:           point4-installer
Version:        %{p4i_version}
Release:        1%{?dist}
Summary:        Agent d'installation souverain Point4
License:        %{p4i_licence}
URL:            https://www.point4.ca
ExclusiveArch:  x86_64 aarch64
AutoReqProv:    no
Requires:       sudo
Requires(pre):  shadow-utils

%description
Point4InstallerService (p4i). Runtime Python embarqué.
Paquet non signé tant qu'aucune clé du propriétaire n'est fournie.

%install
install -d %{buildroot}/opt/point4-installer %{buildroot}%{_bindir} \
  %{buildroot}%{_unitdir} %{buildroot}%{_sysconfdir}/sudoers.d \
  %{buildroot}/var/lib/p4i %{buildroot}/var/cache/p4i
cp -a %{p4i_dist}/. %{buildroot}/opt/point4-installer/
for b in p4i p4i-priv p4i-service; do
  ln -s /opt/point4-installer/$b %{buildroot}%{_bindir}/$b
done
install -m 0644 %{p4i_depot}/packaging/linux/p4i.service %{buildroot}%{_unitdir}/p4i.service
install -D -m 0644 %{p4i_depot}/packaging/linux/point4-assistant.desktop %{buildroot}%{_datadir}/applications/point4-assistant.desktop
install -m 0440 %{p4i_depot}/packaging/linux/sudoers-p4i %{buildroot}%{_sysconfdir}/sudoers.d/p4i

%pre
getent group p4i-operators >/dev/null || groupadd -r p4i-operators
getent group p4i >/dev/null || groupadd -r p4i
getent passwd p4i >/dev/null || useradd -r -g p4i -d /var/lib/p4i -s /sbin/nologin p4i
exit 0

%files
/opt/point4-installer
%{_bindir}/p4i
%{_bindir}/p4i-priv
%{_bindir}/p4i-service
%{_unitdir}/p4i.service
%{_datadir}/applications/point4-assistant.desktop
%config(noreplace) %attr(0440,root,root) %{_sysconfdir}/sudoers.d/p4i
%dir %attr(0750,p4i,p4i) /var/lib/p4i
%dir %attr(0750,p4i,p4i) /var/cache/p4i

%changelog
* Mon Dec 14 2026 Point4 - 0.2.0-1
- Construction depuis l'exécutable gelé ; licence en attente du propriétaire.
