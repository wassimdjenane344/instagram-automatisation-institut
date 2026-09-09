"""Point d'entrée unique : le serveur web qui reçoit ManyChat et orchestre tout.

On doit pouvoir lire ce fichier du début à la fin et comprendre tout le flux :

  ManyChat  ->  /webhook/manychat
                 1. on vérifie le secret partagé
                 2. on normalise le message reçu
                 3. garde-fou anti-abus : au-delà d'un volume anormal de messages
                    pour une même cliente en une heure, on ignore silencieusement
                    (protège le coût API et évite de noyer l'esthéticienne)
                 4. si mot-clé sensible -> escalade SILENCIEUSE : aucun message
                    envoyé, juste le tag + la notif ; l'esthéticienne répond
                    elle-même de zéro, l'IA n'improvise jamais sur ces sujets
                 5. sinon -> on demande la réponse à Claude, avec l'historique
                    récent de la cliente pour garder le fil (qui peut aussi
                    décider d'ignorer un commentaire injurieux/inutile)
                 6. on renvoie la réponse au format ManyChat
                 7. on mémorise l'échange pour la prochaine fois
"""

import os

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request

from app.connaissances import charger_connaissances
from app.reception import recevoir_message_manychat
from app.escalade import doit_escalader
from app.generation_ia import generer_reponse_ia
from app.limite_debit import depasse_la_limite
from app.memoire import ajouter_echange, recuperer_historique
from app.reponse import formater_reponse_pour_manychat

# Charge les variables du .env (clé Claude, secret webhook, etc.).
load_dotenv()

app = FastAPI(title="Automatisation Instagram - Institut d'esthétique")

# On charge la base de connaissances une fois au démarrage.
# Par défaut : la vraie base (base_connaissances.json). Pour une démo avant
# qu'elle soit remplie, on peut pointer sur un autre fichier via FICHIER_CONNAISSANCES.
_fichier_kb = os.environ.get("FICHIER_CONNAISSANCES")
CONNAISSANCES = charger_connaissances(_fichier_kb) if _fichier_kb else charger_connaissances()


@app.get("/")
def sante():
    """Petit point de contrôle pour vérifier que le serveur tourne."""
    return {"statut": "ok"}


@app.post("/webhook/manychat")
async def webhook_manychat(
    request: Request,
    x_secret_webhook: str = Header(default=""),
):
    # 1. Sécurité : on rejette tout appel qui n'a pas le bon secret partagé.
    secret_attendu = os.environ.get("SECRET_WEBHOOK", "")
    if secret_attendu and x_secret_webhook != secret_attendu:
        raise HTTPException(status_code=401, detail="Secret invalide")

    # 2. On normalise le message reçu de ManyChat.
    corps = await request.json()
    message = recevoir_message_manychat(corps)

    # 3. Garde-fou anti-abus : trop de messages d'une même cliente en une heure -> silence.
    if depasse_la_limite(message.id_abonne):
        return formater_reponse_pour_manychat(False, "", False)

    # 4. Cas sensibles (réclamation, allergie...) : escalade silencieuse. On ne laisse
    #    jamais l'IA improviser sur ces sujets : aucun message envoyé à la cliente,
    #    juste le tag + la notif — l'esthéticienne reprend la conversation elle-même.
    if doit_escalader(message.texte, CONNAISSANCES):
        repondre, texte, escalade = False, "", True
    # 5. Sinon, Claude décide : répondre (et comment) ou ignorer (repondre=False).
    #    On lui donne l'historique récent pour qu'il garde le fil de la conversation.
    else:
        historique = recuperer_historique(message.id_abonne)
        repondre, texte, escalade = generer_reponse_ia(message, CONNAISSANCES, historique)

    # 6. On mémorise l'échange (seulement s'il y a eu une vraie réponse) pour la prochaine fois.
    if repondre:
        ajouter_echange(message.id_abonne, message.texte, texte)

    # 7. On renvoie la réponse (ou le silence) + le signal d'escalade au format ManyChat.
    return formater_reponse_pour_manychat(repondre, texte, escalade)
