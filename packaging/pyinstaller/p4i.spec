# -*- mode: python ; coding: utf-8 -*-
# Spec PyInstaller (DEC-015, DEC-031). Mode onedir : trois exécutables
# (p4i, p4i-priv, p4i-service) partagent un seul dossier dist/p4i/.
# Construire depuis la racine du dépôt :
#   pyinstaller --noconfirm packaging/pyinstaller/p4i.spec
# Les ressources sont trouvées par p4i.resources.racine() via sys._MEIPASS.
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

DEPOT = os.path.abspath(os.path.join(SPECPATH, '..', '..'))
ICI = SPECPATH

datas = [
    (os.path.join(DEPOT, 'src', 'p4i', 'locales'), os.path.join('p4i', 'locales')),
    (os.path.join(DEPOT, 'src', 'p4i', 'console_static'), os.path.join('p4i', 'console_static')),
    (os.path.join(DEPOT, 'schemas'), 'schemas'),
    # Dossier entier : la hiérarchie recipes/<logiciel>/<plateforme>.yaml est conservée.
    (os.path.join(DEPOT, 'recipes'), 'recipes'),
]
datas += collect_data_files('jsonschema_specifications')
hidden = collect_submodules('p4i') + collect_submodules('uvicorn')


def analyse(nom):
    return Analysis(
        [os.path.join(ICI, f'entry_{nom}.py')],
        pathex=[os.path.join(DEPOT, 'src')],
        datas=datas,
        hiddenimports=hidden,
        noarchive=False,
    )


def exe(a, nom):
    return EXE(
        PYZ(a.pure),
        a.scripts,
        exclude_binaries=True,
        name=nom,
        console=True,
        # Signature Authenticode / codesign : faite après coup par build.yml,
        # seulement si les secrets du propriétaire existent (DEC-012, DEC-013).
        codesign_identity=None,
    )


a_cli = analyse('cli')
a_priv = analyse('priv')
a_srv = analyse('service')

coll = COLLECT(
    exe(a_cli, 'p4i'),
    exe(a_priv, 'p4i-priv'),
    exe(a_srv, 'p4i-service'),
    a_cli.binaries + a_priv.binaries + a_srv.binaries,
    a_cli.datas + a_priv.datas + a_srv.datas,
    name='p4i',
)
