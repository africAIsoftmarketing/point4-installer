"""Pré-vol. Le point de restauration Windows ne couvre pas les données utilisateur."""

from __future__ import annotations


NOTE_RESTAURATION = (
    "Le point de restauration Windows ne couvre pas les fichiers personnels "
    "de l'utilisateur. C'est un filet pour le système, pas une sauvegarde."
)


def point_de_restauration(protection_active: bool) -> dict:
    if protection_active:
        return {
            "commande": [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Checkpoint-Computer -Description 'p4i' -RestorePointType MODIFY_SETTINGS",
            ],
            "demander": False,
            "note": NOTE_RESTAURATION,
        }
    return {
        "commande": None,
        "demander": True,
        "question": "La protection du système est désactivée. L'activer avant de créer un point de restauration ?",
        "note": NOTE_RESTAURATION,
    }
