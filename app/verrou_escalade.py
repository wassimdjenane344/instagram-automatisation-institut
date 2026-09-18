"""Verrou d'escalade : le bot se tait sur une conversation après une escalade.

Quand une conversation est passée à l'esthéticienne (sujet sensible, rendez-vous
à confirmer, information manquante), le bot ne doit pas reprendre la parole au
message suivant — sinon il enchaîne gaiement sur les tarifs en pleine
réclamation, pendant qu'elle est justement en train de s'en occuper. Et comme il
ne voit jamais ce qu'elle écrit, il pourrait la contredire.

ManyChat sait mettre le bot en pause quand elle répond, mais uniquement si elle
répond depuis l'application ManyChat : une réponse envoyée depuis Instagram
n'est pas détectée. Ce verrou-ci ne dépend pas de ça : il se pose au moment même
de l'escalade, et se lève tout seul après DUREE_VERROU_HEURES.

Les verrous sont enregistrés sur disque (base_donnees.py) : un redémarrage du
serveur ne les efface pas.
"""

import os
import time
from contextlib import closing

from app.base_donnees import ouvrir_base


def verrouiller_conversation(id_abonne: str) -> None:
    """Rend le bot muet sur cette conversation pendant la durée configurée."""
    duree_heures = float(os.environ.get("DUREE_VERROU_HEURES", "24"))
    with closing(ouvrir_base()) as base, base:
        base.execute(
            "INSERT INTO verrous (id_abonne, fin) VALUES (?, ?) "
            "ON CONFLICT(id_abonne) DO UPDATE SET fin = excluded.fin",
            (id_abonne, time.time() + duree_heures * 3600),
        )


def conversation_verrouillee(id_abonne: str) -> bool:
    """Renvoie True si le bot doit encore se taire sur cette conversation."""
    with closing(ouvrir_base()) as base:
        ligne = base.execute("SELECT fin FROM verrous WHERE id_abonne = ?", (id_abonne,)).fetchone()
    return ligne is not None and time.time() < ligne[0]


def purger_verrous_expires() -> None:
    """Supprime les verrous déjà levés (simple ménage)."""
    with closing(ouvrir_base()) as base, base:
        base.execute("DELETE FROM verrous WHERE fin <= ?", (time.time(),))
