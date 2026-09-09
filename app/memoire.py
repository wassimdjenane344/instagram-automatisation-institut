"""Mémoire de conversation à court terme, par cliente (id_abonne).

Sans mémoire, chaque message serait traité isolément et l'IA perdrait le fil
d'une conversation en plusieurs messages (ex: le bot demande "quel soin ?" et
la cliente répond juste "le premier" — sans contexte, ce message paraît vague
et l'IA peut le traiter comme du bruit au lieu d'y répondre).

On garde ici les derniers échanges de chaque cliente, en mémoire (RAM).

Limite connue et acceptée : cette mémoire est perdue si le serveur redémarre,
et elle n'est pas partagée entre plusieurs instances du serveur. Largement
suffisant pour le volume d'un seul institut ; à revoir (base de données) si le
projet passe à l'échelle avec beaucoup de trafic simultané.
"""

# Nombre max de messages gardés par cliente (cliente + bot confondus).
NB_MAX_MESSAGES = 10

# { id_abonne: [ {"role": "user"/"assistant", "content": "..."}, ... ] }
_historiques: dict[str, list[dict]] = {}


def recuperer_historique(id_abonne: str) -> list[dict]:
    """Renvoie l'historique existant d'une cliente (liste vide si nouvelle ou inconnue)."""
    return list(_historiques.get(id_abonne, []))


def ajouter_echange(id_abonne: str, message_cliente: str, reponse_bot: str) -> None:
    """Ajoute le dernier échange à l'historique, et ne garde que les N derniers messages."""
    if not id_abonne:
        return
    historique = _historiques.setdefault(id_abonne, [])
    historique.append({"role": "user", "content": message_cliente})
    historique.append({"role": "assistant", "content": reponse_bot})
    # On ne garde que les derniers messages pour ne pas grossir indéfiniment.
    del historique[:-NB_MAX_MESSAGES]
