"""Envoi vers ManyChat via son API : le message à la cliente, et le tag d'escalade.

La réponse ne part plus « dans la foulée » de l'appel de ManyChat : il coupe au
bout de 10 secondes, trop court pour attendre qu'une cliente ait fini d'écrire.
On pousse donc la réponse nous-mêmes, une fois prête.

Nécessite un plan ManyChat Pro (l'API n'existe pas en dessous) et le token dans
le .env.
"""

import os

import httpx

from app.reponse import formater_reponse_pour_manychat

URL_API = "https://api.manychat.com/fb"

# Tag posé sur la cliente quand l'esthéticienne doit reprendre la main. Il doit
# exister dans ManyChat : une automatisation « Tag is applied » s'en sert pour la
# prévenir, puis le retire.
TAG_ESCALADE = "a_traiter_humain"


async def _appeler_api_manychat(chemin: str, corps: dict) -> None:
    """Appelle l'API ManyChat et lève une erreur explicite si l'appel échoue."""
    token = os.environ.get("TOKEN_MANYCHAT", "")
    if not token:
        raise RuntimeError("TOKEN_MANYCHAT absent : renseigne-le dans le .env")

    async with httpx.AsyncClient(timeout=15) as client:
        retour = await client.post(
            f"{URL_API}/{chemin}",
            json=corps,
            headers={"Authorization": f"Bearer {token}"},
        )

    # ManyChat indique le résultat dans le corps ("status": "success") : on vérifie
    # le code HTTP ET ce statut.
    try:
        statut = retour.json().get("status")
    except ValueError:
        statut = None
    if retour.status_code != 200 or statut != "success":
        explication = ""
        # Erreur propre à WhatsApp : hors des 24 h, seul un message modèle validé par Meta passe.
        if "3011" in retour.text:
            explication = (
                " -> Code 3011 : la fenêtre de 24 h est sans doute fermée (WhatsApp refuse "
                "une réponse libre plus de 24 h après le dernier message de la cliente). "
                "À reprendre à la main."
            )
        raise RuntimeError(
            f"ManyChat {chemin} a échoué ({retour.status_code}) : {retour.text[:300]}{explication}"
        )


async def envoyer_reponse_manychat(id_abonne: str, bulles: list[str], plateforme: str = "instagram") -> None:
    """Envoie la réponse à la cliente (Instagram ou WhatsApp), en une ou plusieurs bulles."""
    await _appeler_api_manychat(
        "sending/sendContent",
        {
            # ManyChat exige un nombre, alors qu'il nous transmet l'identifiant en texte.
            "subscriber_id": int(id_abonne),
            "data": formater_reponse_pour_manychat(*bulles, plateforme=plateforme),
        },
    )


async def signaler_escalade_manychat(id_abonne: str) -> None:
    """Pose le tag d'escalade sur la cliente : ManyChat prévient l'esthéticienne."""
    await _appeler_api_manychat(
        "subscriber/addTagByName",
        {"subscriber_id": int(id_abonne), "tag_name": TAG_ESCALADE},
    )
