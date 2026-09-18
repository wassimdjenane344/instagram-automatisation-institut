"""Mise en forme des messages au format attendu par ManyChat.

Sert à deux endroits :
- la réponse immédiate à l'appel de ManyChat, toujours vide : on accuse
  réception, et la vraie réponse part plus tard (voir envoi_manychat.py) ;
- le contenu envoyé ensuite via l'API ManyChat.

Chaque texte devient une bulle séparée sur Instagram (par exemple la présentation
de l'assistante, puis sa réponse). Aucun texte = ManyChat n'envoie rien du tout.
"""


def formater_reponse_pour_manychat(*textes: str) -> dict:
    """Emballe un ou plusieurs textes au format ManyChat : une bulle par texte non vide."""
    messages = [{"type": "text", "text": texte} for texte in textes if texte]
    return {
        "version": "v2",
        # "type": "instagram" est OBLIGATOIRE pour Instagram : sans lui, ManyChat
        # renvoie une erreur "Internal error".
        "content": {"type": "instagram", "messages": messages},
    }
