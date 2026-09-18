"""Réception et normalisation des messages envoyés par ManyChat.

ManyChat appelle notre endpoint avec un corps JSON qu'on définit nous-mêmes
côté ManyChat (voir README). Ici on transforme ce corps en un objet simple et
prévisible, quelle que soit la façon dont ManyChat l'a rempli.
"""

from dataclasses import dataclass

# Remplace le texte quand la cliente envoie une photo, un message vocal ou un fichier :
# le bot ne peut pas les lire, et la consigne du prompt lui dit quoi faire.
MENTION_PIECE_JOINTE = "[photo, message vocal ou fichier envoyé]"


@dataclass
class MessageEntrant:
    """Un message reçu, réduit à l'essentiel."""
    texte: str          # ce que la cliente a écrit
    prenom: str         # son prénom Instagram (pour personnaliser)
    id_abonne: str      # identifiant ManyChat de l'abonnée
    canal: str          # "dm" (message privé) ou "commentaire" (sous un post/reel)


def recevoir_message_manychat(corps: dict) -> MessageEntrant:
    """Transforme le JSON brut de ManyChat en un MessageEntrant propre.

    On reste tolérant : si un champ manque, on met une valeur par défaut
    plutôt que de planter.
    """
    texte = (corps.get("message") or "").strip()
    # Photo, vocal ou fichier : ManyChat transmet un texte vide ou un simple lien.
    # À confirmer sur le compte de test, d'où cette détection volontairement large.
    if not texte or (texte.startswith("http") and " " not in texte):
        texte = MENTION_PIECE_JOINTE

    prenom = (corps.get("prenom") or "").strip()
    id_abonne = str(corps.get("id_abonne") or "").strip()
    # Par défaut on considère un DM ; ManyChat envoie "commentaire" pour les posts/reels.
    canal = (corps.get("canal") or "dm").strip().lower()

    return MessageEntrant(texte=texte, prenom=prenom, id_abonne=id_abonne, canal=canal)
