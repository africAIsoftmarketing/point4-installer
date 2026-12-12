# Modèle RPM. Non construit ici. NON SIGNÉ.
# License est exigé par rpmbuild ; la licence de p4i n'est pas choisie (DEC-011).
# Ne pas remplacer A_VERIFIER par une licence devinée.
Name:           point4-installer
Version:        0.2.0
Release:        1%{?dist}
Summary:        Agent d'installation souverain Point4 (NON SIGNÉ)
License:        A_VERIFIER
URL:            https://www.point4.ca
BuildArch:      noarch

# Pas de %build : le gel binaire n'est pas fait ici (DEC-015).

%description
PAQUET NON SIGNÉ. La clé RPM du propriétaire n'est pas configurée.

%files
# /usr/bin/p4i
# /usr/bin/p4i-priv
# /usr/bin/p4i-service
# /usr/lib/systemd/system/p4i.service
# /etc/sudoers.d/p4i

%changelog
* Thu Dec 11 2026 Point4 - 0.2.0-1
- Modèle initial, non signé, non construit dans le bac à sable.
