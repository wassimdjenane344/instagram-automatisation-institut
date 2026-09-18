"""Logique d'escalade vers l'humain (esthéticienne).

Approche hybride décidée avec le CLAUDE.md :

1. Ici, une règle SIMPLE en amont : si le message contient un mot-clé sensible
   (réclamation, allergie, remboursement...), on ne fait même pas appel à l'IA,
   on transmet directement à l'esthéticienne. C'est le garde-fou sécurité/légal.

2. Les cas ambigus/hors-cadre restants sont gérés par Claude lui-même via le
   prompt système (voir generation_ia.py), à qui on demande de transmettre
   plutôt que d'inventer.
"""

import unicodedata


def _sans_accents_minuscules(texte: str) -> str:
    """Enlève les accents et met en minuscules, pour comparer sans surprise."""
    decompose = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn")


def doit_escalader(texte: str, connaissances: dict) -> bool:
    """Renvoie True si le message contient un mot-clé qui impose l'humain."""
    mots_cles = connaissances.get("regles_escalade", {}).get("mots_cles_vers_humain", [])
    texte_normalise = _sans_accents_minuscules(texte)

    for mot in mots_cles:
        if _sans_accents_minuscules(mot) in texte_normalise:
            return True
    return False


def message_escalade(connaissances: dict) -> str:
    """Le message écrit à l'avance, envoyé quand on transmet à l'esthéticienne.

    Utilisé sur les sujets sensibles (l'IA n'est jamais appelée) et en repli si
    Claude est en panne.
    """
    regles = connaissances.get("regles_escalade", {})
    modele = regles.get(
        "message_escalade",
        "Je transmets tout de suite votre message à {estheticienne}, elle revient vers vous très vite.",
    )
    prenom_esthe = connaissances.get("institut", {}).get("estheticienne", "l'esthéticienne")
    return modele.replace("{estheticienne}", prenom_esthe)
