"""Messages Discord : alertes quand quelque chose échoue, et résumé du soir.

Avec l'envoi asynchrone, un échec ne se voit nulle part : ManyChat ne signale
rien, et la cliente ne reçoit tout simplement pas de réponse. Plutôt que des logs
qu'il faudrait penser à aller lire, on envoie une notification sur Discord.

Sans WEBHOOK_DISCORD dans le .env, les messages sont seulement écrits dans les logs.
"""

import os

import httpx


def envoyer_alerte_discord(texte: str) -> None:
    """Signale un problème : écrit dans les logs et poste sur Discord."""
    print(f"[alerte] {texte}")
    envoyer_sur_discord(f"ALERTE — {texte}")


def envoyer_sur_discord(texte: str) -> None:
    """Poste un message sur le salon Discord configuré (rien si aucun salon)."""
    url = os.environ.get("WEBHOOK_DISCORD", "")
    if not url:
        return
    try:
        # Discord refuse les messages de plus de 2000 caractères.
        reponse = httpx.post(url, json={"content": f"[Bot Instagram] {texte}"[:2000]}, timeout=10)
    except httpx.HTTPError as erreur:
        print(f"[discord] Impossible de joindre Discord : {erreur}")
        return

    # httpx ne lève rien sur un 4xx : sans ce contrôle, un webhook supprimé ou
    # mal recopié échouerait en silence — soit exactement la panne invisible que
    # ces alertes existent pour éviter.
    if reponse.status_code >= 400:
        print(
            f"[discord] Discord a refusé le message ({reponse.status_code}) : "
            f"vérifier WEBHOOK_DISCORD dans le .env."
        )
