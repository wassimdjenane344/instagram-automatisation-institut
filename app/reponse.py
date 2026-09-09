"""Mise en forme de la réponse pour ManyChat.

Notre endpoint est appelé par ManyChat en mode « External Request » configuré
comme un Dynamic Block : on doit renvoyer le texte dans le format JSON que
ManyChat sait interpréter et renvoyer tel quel sur Instagram.

Quand il y a escalade, on ajoute une action qui pose un tag `a_traiter_humain`.
La cliente ne voit rien de ce tag : côté ManyChat, il sert à prévenir
l'esthéticienne en coulisses (Notify Admins) et/ou à mettre le bot en pause.

Quand `repondre=False` (commentaire injurieux/inutile qu'on ignore), on renvoie
une liste de messages VIDE : ManyChat ne poste et n'envoie alors rien du tout.
"""

# Nom du tag posé côté ManyChat quand une conversation doit être reprise par l'humaine.
TAG_ESCALADE = "a_traiter_humain"


def formater_reponse_pour_manychat(repondre: bool, texte: str, escalade: bool = False) -> dict:
    """Emballe le texte (et le signal d'escalade éventuel) au format ManyChat.

    Si `repondre` est False, on renvoie une liste de messages vide : ManyChat
    ne doit rien poster ni envoyer (cas d'un commentaire ignoré volontairement).
    """
    messages = [{"type": "text", "text": texte}] if repondre else []

    reponse = {
        "version": "v2",
        # "type": "instagram" est OBLIGATOIRE pour Instagram : sans lui, ManyChat
        # renvoie une erreur "Internal error" côté Dynamic Block.
        "content": {"type": "instagram", "messages": messages},
    }

    if escalade:
        reponse["content"]["actions"] = [
            {"action": "add_tag", "tag_name": TAG_ESCALADE}
        ]

    return reponse
