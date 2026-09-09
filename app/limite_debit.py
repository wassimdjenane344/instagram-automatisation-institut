"""Garde-fou anti-abus : limite le nombre de messages traités par cliente.

Sans ça, un bug ou un abus (spam de messages) pourrait déclencher des dizaines
d'appels à l'API Claude (donc des coûts) ou noyer l'esthéticienne de
notifications en quelques secondes. On limite simplement le nombre de messages
traités par cliente sur une fenêtre glissante d'une heure.

Au-delà de la limite, on ignore silencieusement les messages en trop (pas de
réponse, pas de notification) plutôt que de laisser l'abus continuer.
"""

import time

# Nombre max de messages traités par cliente et par heure.
MAX_MESSAGES_PAR_HEURE = 20

# { id_abonne: [timestamp1, timestamp2, ...] }
_horodatages: dict[str, list[float]] = {}


def depasse_la_limite(id_abonne: str) -> bool:
    """Enregistre ce message et renvoie True si la cliente dépasse la limite horaire."""
    if not id_abonne:
        return False

    maintenant = time.time()
    une_heure = 3600
    horodatages = _horodatages.setdefault(id_abonne, [])

    # On ne garde que les messages de la dernière heure glissante.
    horodatages[:] = [h for h in horodatages if maintenant - h < une_heure]

    horodatages.append(maintenant)
    return len(horodatages) > MAX_MESSAGES_PAR_HEURE
