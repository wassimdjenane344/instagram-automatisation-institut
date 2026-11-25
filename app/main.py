"""Point d'entrée unique : le serveur web qui reçoit ManyChat et orchestre tout.

On doit pouvoir lire ce fichier du début à la fin et comprendre tout le flux.

  Le même flux sert Instagram et WhatsApp : seule la plateforme indiquée par
  ManyChat change (Instagram si elle n'est pas précisée), et elle suit le message
  jusqu'à l'envoi, car ManyChat exige de savoir sur quelle messagerie répondre.

  À chaque message d'une cliente, ManyChat appelle /webhook/manychat :
     1. on vérifie le secret partagé
     2. on normalise le message reçu (photo ou vocal -> mention lisible par l'IA ;
        plateforme Instagram ou WhatsApp)
     3. garde-fou anti-abus : trop de messages d'une même cliente en une heure
        -> on ignore silencieusement
     4. conversation verrouillée après une escalade -> le bot se tait, mais garde
        le message en mémoire pour comprendre la suite quand le verrou sera levé
     5. on dépose le message et on programme la réponse pour plus tard
     6. on répond tout de suite à ManyChat, sans contenu : il n'envoie rien.
        (ManyChat coupe au bout de 10 secondes : trop court pour attendre la suite)
        Cet accusé de réception vide porte lui aussi la plateforme du message.

  Puis, quelques secondes plus tard (`repondre_quand_la_cliente_a_fini`) :
     7. on attend qu'elle ait fini d'écrire — en DM, on envoie souvent « Bonjour »
        puis la vraie question juste après : on répond une seule fois à l'ensemble
     8. mot-clé sensible -> message de transmission écrit à l'avance (l'IA n'est
        jamais appelée sur ces sujets) ; sinon Claude décide et rédige
     9. si escalade : on verrouille la conversation (le bot se tait 24 h) et on pose
        le tag qui prévient l'esthéticienne
    10. on envoie la réponse via l'API ManyChat, sur la plateforme de la cliente.
        Au premier échange, l'assistante se présente d'abord : la loi impose que la
        cliente sache qu'elle parle à une IA. Instagram : 2 bulles (présentation,
        puis réponse). WhatsApp : une seule bulle, car Meta facture chaque message
    11. on mémorise l'échange pour la suite de la conversation
    12. on le note dans le journal (base + salon Discord privé) que l'esthéticienne
        relira après coup ; ce journal ne peut jamais bloquer une réponse

  Si quelque chose échoue en route : alerte Discord. La cliente n'a peut-être rien
  reçu, et ManyChat ne le signalera nulle part.

  En fond, chaque soir : résumé de la journée sur Discord (un « 0 message » révèle
  une panne silencieuse) et suppression des vieilles conversations.
"""

import asyncio
import hmac
import os
from contextlib import asynccontextmanager
from dataclasses import replace

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request

from app.alerte_discord import envoyer_alerte_discord
from app.connaissances import charger_connaissances, message_presentation
from app.envoi_manychat import envoyer_reponse_manychat, signaler_escalade_manychat
from app.escalade import doit_escalader, message_escalade
from app.generation_ia import generer_reponse_ia
from app.journal_echanges import journaliser_echange
from app.limite_debit import depasse_la_limite
from app.memoire import ajouter_echange, ajouter_message_sans_reponse, recuperer_historique
from app.reception import MessageEntrant, recevoir_message_manychat
from app.regroupement import attendre_puis_recuperer, deposer_message, nombre_en_attente
from app.reponse import formater_reponse_pour_manychat
from app.resume_quotidien import boucle_resume_quotidien, compter
from app.verrou_escalade import conversation_verrouillee, verrouiller_conversation

# Charge les variables du .env (clé Claude, token ManyChat, etc.).
load_dotenv()


def lire_secret_webhook_obligatoire() -> str:
    """Le secret partagé avec ManyChat. Sans lui, on refuse de démarrer.

    Le serveur est exposé sur Internet : le secret est la seule chose qui
    distingue un appel de ManyChat d'un appel de n'importe qui d'autre. Une
    faute de frappe dans le `.env` doit donc faire échouer le démarrage, bruyamment
    — pas laisser tourner un webhook ouvert que rien ne signalerait.
    """
    secret = os.environ.get("SECRET_WEBHOOK", "").strip()
    if not secret:
        raise RuntimeError(
            "SECRET_WEBHOOK est vide ou absent du .env. Sans lui, n'importe qui "
            "pourrait faire répondre le bot. Le serveur refuse de démarrer."
        )
    return secret


SECRET_WEBHOOK = lire_secret_webhook_obligatoire()


@asynccontextmanager
async def cycle_de_vie(application: FastAPI):
    # Au démarrage du serveur : résumé du soir et ménage des données, en tâche de fond.
    _lancer_en_arriere_plan(boucle_resume_quotidien())
    yield


app = FastAPI(title="Automatisation Instagram - Institut d'esthétique", lifespan=cycle_de_vie)

# On charge la base de connaissances une fois au démarrage.
# Par défaut : la vraie base (base_connaissances.json). Pour une démo avant
# qu'elle soit remplie, on peut pointer sur un autre fichier via FICHIER_CONNAISSANCES.
_fichier_kb = os.environ.get("FICHIER_CONNAISSANCES")
CONNAISSANCES = charger_connaissances(_fichier_kb) if _fichier_kb else charger_connaissances()

# Temps laissé à la cliente pour finir d'écrire avant qu'on lui réponde.
DELAI_REGROUPEMENT_SECONDES = float(os.environ.get("DELAI_REGROUPEMENT_SECONDES", "10"))


@app.get("/")
def sante():
    """Point de contrôle : le serveur tourne, et combien de clientes attendent une réponse.

    Avant un déploiement, vérifier que `en_attente` vaut 0 : un redémarrage fait
    perdre les messages en cours de regroupement.
    """
    return {"statut": "ok", "en_attente": nombre_en_attente()}


@app.post("/webhook/manychat")
async def webhook_manychat(
    request: Request,
    x_secret_webhook: str = Header(default=""),
):
    # 1. Sécurité : on rejette tout appel qui n'a pas le bon secret partagé.
    # compare_digest plutôt que != : la comparaison prend le même temps quel que
    # soit le secret proposé, donc elle ne laisse rien deviner à qui essaierait.
    if not hmac.compare_digest(x_secret_webhook, SECRET_WEBHOOK):
        raise HTTPException(status_code=401, detail="Secret invalide")

    # 2. On normalise le message reçu. Sans identifiant, impossible de répondre à la cliente.
    corps = await request.json()
    message = recevoir_message_manychat(corps)
    # Accusé de réception renvoyé à ManyChat : aucun message, mais la bonne plateforme.
    reponse_vide = formater_reponse_pour_manychat(plateforme=message.plateforme)
    if not message.id_abonne:
        await asyncio.to_thread(
            envoyer_alerte_discord,
            f"Message {message.plateforme} reçu sans id_abonne : vérifier le corps de "
            "l'External Request dans ManyChat.",
        )
        return reponse_vide
    compter("messages_recus")

    # 3. Garde-fou anti-abus : trop de messages d'une même cliente en une heure -> silence.
    if depasse_la_limite(message.id_abonne):
        return reponse_vide

    # 4. Conversation passée à l'esthéticienne récemment : le bot ne s'en mêle pas,
    #    mais retient le message pour comprendre la suite une fois le verrou levé.
    if conversation_verrouillee(message.id_abonne):
        ajouter_message_sans_reponse(message.id_abonne, message.texte)
        # En tâche de fond : ManyChat n'attend que 10 s, le journal ne doit pas le retarder.
        _lancer_en_arriere_plan(
            asyncio.to_thread(journaliser_echange, message.id_abonne, message.prenom, message.texte, None)
        )
        return reponse_vide

    # 5. On dépose le message et on programme la réponse pour quand elle aura fini d'écrire.
    numero = deposer_message(message.id_abonne, message.texte)
    _lancer_en_arriere_plan(repondre_quand_la_cliente_a_fini(message, numero))

    # 6. Accusé de réception immédiat : ManyChat n'envoie rien, la réponse partira plus tard.
    return reponse_vide


async def repondre_quand_la_cliente_a_fini(message: MessageEntrant, numero: int) -> None:
    """Attend la fin des messages de la cliente, puis décide, envoie et mémorise."""
    id_abonne = message.id_abonne
    try:
        # 7. On attend qu'elle ait fini d'écrire. None = un message plus récent répondra.
        texte_complet = await attendre_puis_recuperer(id_abonne, numero, DELAI_REGROUPEMENT_SECONDES)
        if texte_complet is None:
            return
        # Une escalade a pu verrouiller la conversation pendant l'attente.
        if conversation_verrouillee(id_abonne):
            ajouter_message_sans_reponse(id_abonne, texte_complet)
            await asyncio.to_thread(journaliser_echange, id_abonne, message.prenom, texte_complet, None)
            return

        historique = recuperer_historique(id_abonne)

        # 8. Sujet sensible -> message de transmission écrit à l'avance, sans passer par l'IA.
        #    Sinon, Claude décide et rédige.
        if doit_escalader(texte_complet, CONNAISSANCES):
            repondre, texte, escalade = True, message_escalade(CONNAISSANCES), True
        else:
            message_complet = replace(message, texte=texte_complet)
            # L'appel à Claude bloque plusieurs secondes : on le lance à part pour ne
            # pas figer le serveur (et les autres clientes) pendant ce temps.
            repondre, texte, escalade = await asyncio.to_thread(
                generer_reponse_ia, message_complet, CONNAISSANCES, historique
            )

        # 9. Escalade : verrou d'abord (les messages suivants sont ignorés dès maintenant),
        #    puis le tag qui prévient l'esthéticienne.
        if escalade:
            verrouiller_conversation(id_abonne)
            await signaler_escalade_manychat(id_abonne)
            compter("transmissions")

        # 10. On envoie la réponse, sur la messagerie de la cliente. Premier échange :
        #     l'assistante se présente d'abord, avec un texte fixe qui ne dépend pas de
        #     l'IA (obligation légale).
        if repondre:
            bulles = composer_bulles(texte, premier_echange=not historique, plateforme=message.plateforme)
            await envoyer_reponse_manychat(id_abonne, bulles, message.plateforme)
            compter("reponses_envoyees")

            # 11. On mémorise l'échange, une fois qu'il a vraiment été envoyé.
            ajouter_echange(id_abonne, texte_complet, "\n".join(bulles))

            # 12. On le note aussi dans le journal que l'esthéticienne relira. Après
            #     l'envoi, et sans jamais lever d'erreur : il ne peut rien bloquer.
            await asyncio.to_thread(
                journaliser_echange, id_abonne, message.prenom, texte_complet, "\n".join(bulles), escalade
            )

    except Exception as erreur:
        # La cliente n'a peut-être rien reçu, et ManyChat ne le signalera nulle part.
        await asyncio.to_thread(
            envoyer_alerte_discord,
            f"Échec du traitement d'un message (abonné {id_abonne}) : {erreur}",
        )
        compter("echecs")


def composer_bulles(texte: str, premier_echange: bool, plateforme: str) -> list[str]:
    """Les bulles à envoyer : au premier échange, la présentation fixe puis la réponse."""
    if not premier_echange:
        return [texte]
    presentation = message_presentation(CONNAISSANCES)
    # WhatsApp : Meta facture chaque message au-delà de 1 000/mois, donc une seule bulle.
    if plateforme == "whatsapp":
        return [f"{presentation}\n\n{texte}"]
    return [presentation, texte]


# Tâches de fond en cours. Python peut supprimer une tâche dont plus personne ne
# garde la trace, même si elle n'est pas terminée : on les conserve ici.
_taches_en_cours: set[asyncio.Task] = set()


def _lancer_en_arriere_plan(coroutine) -> None:
    """Lance une tâche sans attendre sa fin, en la gardant en vie jusqu'au bout."""
    tache = asyncio.create_task(coroutine)
    _taches_en_cours.add(tache)
    tache.add_done_callback(_taches_en_cours.discard)
