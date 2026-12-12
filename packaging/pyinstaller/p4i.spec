# -*- mode: python ; coding: utf-8 -*-
# Spec PyInstaller (DEC-015). Non exécutée ici : PyInstaller n'est pas une
# dépendance du bac à sable, et aucun binaire n'a été produit.
# Les recettes et locales doivent être ajoutées comme datas le jour du gel.

a = Analysis(
    ['../../src/p4i/cli.py'],
    pathex=['../../src'],
    binaries=[],
    datas=[
        ('../../src/p4i/locales/*.json', 'p4i/locales'),
        ('../../schemas/*', 'schemas'),
        ('../../recipes/*/*.yaml', 'recipes'),
    ],
    hiddenimports=['p4i'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name='p4i',
    console=True,
)
