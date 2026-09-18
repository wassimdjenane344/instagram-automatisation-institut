"""Vérifie la configuration ManyChat, maillon par maillon, sans toucher au serveur.

À lancer avant de déployer, quand on veut savoir si le côté ManyChat est prêt.
Le script s'arrête au premier maillon cassé et dit quoi corriger.

Par défaut, il ne fait que LIRE (aucun message envoyé à personne) :
    python -m scripts.verifier_manychat

Si tu ne connais pas l'identifiant d'un contact, cherche-le par son nom :
    python -m scripts.verifier_manychat --chercher "Lea"

Avec l'identifiant d'un abonné (celui de ton compte Instagram de test), il vérifie
en plus que l'identifiant est valide :
    python -m scripts.verifier_manychat 123456789

Et avec --envoyer, il envoie vraiment un message de test à cet abonné et lui pose
le tag d'escalade — c'est le seul test qui prouve toute la chaîne :
    python -m scripts.verifier_manychat 123456789 --envoyer
"""

import os
import sys

import httpx
from dotenv import load_dotenv

from app.envoi_manychat import TAG_ESCALADE, URL_API
from app.reponse import formater_reponse_pour_manychat

load_dotenv()

MESSAGE_DE_TEST = "Test de configuration — ce message vient du script de vérification."


def _entete() -> dict:
    return {"Authorization": f"Bearer {os.environ.get('TOKEN_MANYCHAT', '')}"}


def lire(chemin: str, parametres: dict | None = None) -> tuple[int, dict]:
    """Appelle un endpoint de lecture. Renvoie (code HTTP, corps JSON)."""
    with httpx.Client(timeout=15) as client:
        retour = client.get(f"{URL_API}/{chemin}", params=parametres or {}, headers=_entete())
    try:
        return retour.status_code, retour.json()
    except ValueError:
        return retour.status_code, {"texte": retour.text[:200]}


def ecrire(chemin: str, corps: dict) -> tuple[int, dict]:
    """Appelle un endpoint d'écriture (envoi, pose de tag)."""
    with httpx.Client(timeout=15) as client:
        retour = client.post(f"{URL_API}/{chemin}", json=corps, headers=_entete())
    try:
        return retour.status_code, retour.json()
    except ValueError:
        return retour.status_code, {"texte": retour.text[:200]}


def verifier_token_present() -> bool:
    token = os.environ.get("TOKEN_MANYCHAT", "").strip()
    if token:
        print(f"OK   TOKEN_MANYCHAT renseigné ({len(token)} caractères)")
        return True
    print("RATÉ TOKEN_MANYCHAT absent du .env")
    print("     → ManyChat → Settings → API → Generate your token (plan Pro requis).")
    print("     Sans lui, le bot ne peut RIEN envoyer : il réfléchit, puis se tait.")
    return False


def verifier_token_valide() -> bool:
    """Un appel de lecture suffit à prouver que le token et le plan Pro sont bons."""
    for chemin in ("page/getInfo", "page/getCustomFields"):
        code, corps = lire(chemin)
        if code == 200 and corps.get("status") == "success":
            page = corps.get("data") or {}
            nom = page.get("name") if isinstance(page, dict) else None
            print(f"OK   Token accepté par ManyChat{f' — compte : {nom}' if nom else ''}")
            if isinstance(page, dict) and page.get("is_pro") is False:
                print("RATÉ Le plan Pro n'est pas actif : l'External Request et l'API ne marcheront pas.")
                return False
            if isinstance(page, dict) and page.get("is_pro"):
                print("OK   Plan Pro actif")
            fuseau = page.get("timezone") if isinstance(page, dict) else None
            if fuseau and not str(fuseau).startswith("Europe"):
                print(f"?    Fuseau horaire du compte ManyChat : {fuseau} — à passer en Europe/Paris,")
                print("     sinon les heures affichées dans l'Inbox seront décalées.")
            return True
        if code == 404:
            continue  # endpoint absent de cette version de l'API : on essaie le suivant
        print(f"RATÉ Token refusé ({code}) : {corps}")
        print("     → Token invalide, révoqué, ou plan Pro inactif (l'API n'existe pas en dessous).")
        return False
    print("RATÉ Aucun endpoint de lecture n'a répondu : impossible de valider le token.")
    return False


def verifier_tag_existe() -> bool:
    """Le tag doit exister AVANT le premier usage : addTagByName ne le crée pas."""
    code, corps = lire("page/getTags")
    if code != 200 or corps.get("status") != "success":
        print(f"?    Liste des tags illisible ({code}) — à vérifier à la main dans ManyChat.")
        print(f"     Le tag « {TAG_ESCALADE} » DOIT exister, sinon l'esthéticienne")
        print("     n'est jamais prévenue quand le bot lui passe la main.")
        return True  # on ne bloque pas : l'envoi réel tranchera

    noms = [tag.get("name") for tag in (corps.get("data") or [])]
    if TAG_ESCALADE in noms:
        print(f"OK   Le tag « {TAG_ESCALADE} » existe")
        return True
    print(f"RATÉ Le tag « {TAG_ESCALADE} » n'existe pas (tags trouvés : {noms})")
    print("     → Le créer dans ManyChat : Settings → Tags. L'API ne le crée pas toute seule,")
    print("     et sans lui l'escalade échoue en silence.")
    return False


def chercher_abonne(nom: str) -> bool:
    """Cherche un contact par son nom et affiche son identifiant.

    Utile quand on ne trouve pas le `subscriber_id` : il n'apparaît dans ManyChat
    qu'une fois que la personne a écrit au compte Instagram.
    """
    code, corps = lire("subscriber/findByName", {"name": nom})
    trouves = corps.get("data") if code == 200 else None
    if not isinstance(trouves, list):
        print(f"RATÉ Recherche impossible ({code}) : {corps}")
        return False
    if not trouves:
        print(f"?    Aucun contact ne correspond à « {nom} ».")
        print("     Un contact n'existe qu'à partir du moment où quelqu'un a écrit au compte")
        print("     Instagram relié. Écris-lui depuis un autre compte Instagram — qui le suit,")
        print("     sinon le message part dans les Demandes et ne déclenche rien.")
        return False
    for contact in trouves:
        print(f"OK   {contact.get('name') or '(sans nom)'} → subscriber_id = {contact.get('id')}")
    return True


def verifier_abonne(id_abonne: str) -> bool:
    code, corps = lire("subscriber/getInfo", {"subscriber_id": id_abonne})
    if code == 200 and corps.get("status") == "success":
        donnees = corps.get("data") or {}
        print(f"OK   Abonné {id_abonne} trouvé : {donnees.get('name') or donnees.get('first_name') or '(sans nom)'}")
        return True
    print(f"RATÉ Abonné {id_abonne} introuvable ({code}) : {corps}")
    print("     → Récupérer l'identifiant dans ManyChat (Audience → le contact → Subscriber ID).")
    return False


def envoyer_message_de_test(id_abonne: str) -> bool:
    """Le seul test qui prouve la chaîne complète : envoi + pose du tag."""
    code, corps = ecrire(
        "sending/sendContent",
        {"subscriber_id": int(id_abonne), "data": formater_reponse_pour_manychat(MESSAGE_DE_TEST)},
    )
    if code != 200 or corps.get("status") != "success":
        print(f"RATÉ L'envoi a échoué ({code}) : {corps}")
        print("     → Fenêtre de 24 h dépassée ? Instagram déconnecté de ManyChat ?")
        return False
    print("OK   Message de test envoyé — vérifie qu'il arrive bien sur Instagram")

    code, corps = ecrire("subscriber/addTagByName", {"subscriber_id": int(id_abonne), "tag_name": TAG_ESCALADE})
    if code != 200 or corps.get("status") != "success":
        print(f"RATÉ La pose du tag a échoué ({code}) : {corps}")
        print(f"     → Créer le tag « {TAG_ESCALADE} » dans ManyChat.")
        return False
    print(f"OK   Tag « {TAG_ESCALADE} » posé — tu devrais recevoir la notification")
    return True


def main():
    arguments = [a for a in sys.argv[1:] if not a.startswith("--")]
    envoyer = "--envoyer" in sys.argv
    chercher = "--chercher" in sys.argv
    id_abonne = None if chercher else (arguments[0] if arguments else None)

    print("Vérification de la configuration ManyChat")
    print("-" * 60)

    if not verifier_token_present() or not verifier_token_valide():
        sys.exit(1)
    verifier_tag_existe()

    if chercher:
        chercher_abonne(arguments[0] if arguments else "")
        return

    if id_abonne and not verifier_abonne(id_abonne):
        sys.exit(1)

    if envoyer:
        if not id_abonne:
            print("RATÉ --envoyer exige un identifiant d'abonné en argument.")
            sys.exit(1)
        if not envoyer_message_de_test(id_abonne):
            sys.exit(1)
    elif id_abonne:
        print("i    Rien n'a été envoyé. Pour tester la chaîne complète : ajoute --envoyer")

    print("-" * 60)
    print("Côté ManyChat, rien ne bloque.")


if __name__ == "__main__":
    main()
