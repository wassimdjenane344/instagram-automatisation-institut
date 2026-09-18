"""Chargement de la base de connaissances métier (base_connaissances.json).

Une seule responsabilité : lire le fichier une fois et le tenir à disposition
du reste du code. Si demain on veut brancher un Google Sheet à la place, c'est
la seule fonction à changer : `charger_connaissances()`.
"""

import json
from pathlib import Path

# Le fichier vit à la racine du projet, à côté de ce dossier `app/`.
_CHEMIN_FICHIER = Path(__file__).resolve().parent.parent / "base_connaissances.json"

# Cache mémoire : on ne relit pas le fichier à chaque message.
_cache = None


def charger_connaissances(chemin=None):
    """Lit un fichier de connaissances et renvoie un dictionnaire Python.

    - Sans argument : lit base_connaissances.json (la vraie base) et met en cache.
    - Avec `chemin` : lit ce fichier-là directement (utile pour tester sur une
      base fictive), sans passer par le cache.
    """
    if chemin is not None:
        with open(chemin, "r", encoding="utf-8") as fichier:
            return json.load(fichier)

    global _cache
    if _cache is None:
        with open(_CHEMIN_FICHIER, "r", encoding="utf-8") as fichier:
            _cache = json.load(fichier)
    return _cache


def message_presentation(connaissances: dict) -> str:
    """Phrase par laquelle l'assistante se présente au premier échange d'une conversation.

    Obligatoire : depuis le 2 août 2026 (AI Act, article 50), une cliente doit savoir
    qu'elle échange avec une IA. C'est un texte fixe, jamais rédigé par Claude, pour
    qu'il ne puisse pas être oublié.
    """
    institut = connaissances.get("institut", {})
    modele = connaissances.get("assistante_virtuelle", {}).get(
        "presentation", "Bonjour ! Je suis l'assistante virtuelle de {institut}."
    )
    return (
        modele.replace("{institut}", institut.get("nom", "l'institut"))
        .replace("{estheticienne}", institut.get("estheticienne", "l'esthéticienne"))
    )
