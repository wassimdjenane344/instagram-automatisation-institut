"""Regroupement des messages envoyés coup sur coup par une même cliente.

En DM Instagram, beaucoup de gens écrivent en plusieurs fois :

    "Bonjour"
    "vous êtes ouverte le samedi ?"

Sans regroupement, chaque message déclencherait sa propre réponse : le bot
répondrait « Bonjour, comment puis-je vous aider ? » pendant qu'elle tape encore
sa vraie question, puis une seconde fois. Ça fait robot, et ça coûte deux appels
à Claude au lieu d'un.

Principe : chaque message arrivé est déposé dans le panier de la cliente, puis on
patiente. Si un nouveau message arrive pendant l'attente, le tour précédent
abandonne et laisse le dernier arrivé répondre pour tout le panier. Le compte à
rebours repart donc de zéro à chaque message : trois messages d'affilée ne
déclenchent qu'une seule réponse, une fois qu'elle a fini.

⚠️ À ne jamais casser : ce panier vit en mémoire (RAM), dans UN SEUL processus.
Le serveur doit tourner avec un seul worker (voir le Dockerfile). Avec plusieurs
workers, deux messages d'une même cliente pourraient tomber dans deux processus
différents, chacun se croyant seul — et le bot répondrait deux fois, sans
qu'aucune erreur ne le signale.
"""

import asyncio

# { id_abonne: {"textes": [...], "numero_du_dernier": int} }
_paniers: dict[str, dict] = {}


def deposer_message(id_abonne: str, texte: str) -> int:
    """Dépose un message dans le panier de la cliente et renvoie le numéro de ce tour."""
    panier = _paniers.setdefault(id_abonne, {"textes": [], "numero_du_dernier": 0})
    panier["textes"].append(texte)
    panier["numero_du_dernier"] += 1
    return panier["numero_du_dernier"]


async def attendre_puis_recuperer(id_abonne: str, mon_numero: int, delai_secondes: float) -> str | None:
    """Patiente, puis renvoie tous les messages du panier réunis — ou None.

    None veut dire qu'un message plus récent est arrivé pendant l'attente : ce
    tour-ci n'a plus rien à faire, c'est le dernier arrivé qui répondra.

    Pas besoin de verrou : après le `sleep`, la vérification et le vidage du
    panier se font d'une traite, sans `await` entre les deux, donc aucun autre
    message ne peut s'intercaler au milieu.
    """
    await asyncio.sleep(delai_secondes)

    panier = _paniers.get(id_abonne)
    if panier is None or panier["numero_du_dernier"] != mon_numero:
        return None

    del _paniers[id_abonne]
    return "\n".join(panier["textes"])


def nombre_en_attente() -> int:
    """Nombre de clientes dont les messages attendent encore une réponse."""
    return len(_paniers)
