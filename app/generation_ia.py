"""Génération de la réponse via l'API Claude.

Deux responsabilités :
- construire le prompt système à partir de la base de connaissances métier ;
- appeler Claude et récupérer DEUX choses : le message destiné à la cliente,
  et un drapeau `escalade` (invisible pour la cliente) qui indique qu'il faut
  prévenir l'esthéticienne en coulisses.

L'IA est l'assistante virtuelle de l'institut, et l'assume : depuis le 2 août 2026
(AI Act, article 50), une cliente doit savoir qu'elle échange avec une IA. Quand
elle ne peut pas gérer seule, elle dit qu'elle transmet à l'esthéticienne (par son
prénom) et on lève le drapeau `escalade` en arrière-plan.

En cas de problème (clé manquante, API en erreur), on ne plante pas : on renvoie
le message de transmission + escalade=True pour que l'humaine reprenne la main.
"""

import json
import os

import anthropic

from app.alerte_discord import envoyer_alerte_discord
from app.connaissances import message_presentation
from app.memoire import MENTION_HORS_FIL
from app.reception import MENTION_PIECE_JOINTE, PLATEFORMES, MessageEntrant
from app.escalade import message_escalade

# Client Claude créé une seule fois (paresseusement, au premier appel).
_client = None

# Format de réponse imposé à Claude : un message + deux drapeaux (silence, escalade).
_SCHEMA_REPONSE = {
    "type": "object",
    "properties": {
        "repondre": {"type": "boolean"},
        "reponse": {"type": "string"},
        "escalade": {"type": "boolean"},
    },
    "required": ["repondre", "reponse", "escalade"],
    "additionalProperties": False,
}


def _obtenir_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        cle = os.environ.get("CLE_API_CLAUDE")
        if not cle:
            raise RuntimeError("CLE_API_CLAUDE absente : renseigne-la dans le .env")
        _client = anthropic.Anthropic(api_key=cle)
    return _client


def _consigne_canal(canal: str) -> str:
    """Consignes qui changent selon qu'on réponde en DM ou en commentaire public."""
    if canal == "commentaire":
        return (
            "CANAL : COMMENTAIRE PUBLIC (sous un post ou un reel), visible de tous.\n"
            "- Si le commentaire est injurieux, insultant, du spam, hors-sujet, ou ne\n"
            "  contient aucune vraie question/demande (ex: juste des emojis, un mot sans\n"
            "  sens, une pub, un troll) : mets repondre=false. Ne réponds RIEN, ni en\n"
            "  public ni en privé — on ignore ce commentaire.\n"
            "- Sinon, mets repondre=true, et :\n"
            "  - Si la question est simple et ne révèle rien de personnel (horaires, adresse,\n"
            "    info générale) : réponds directement et brièvement (une phrase).\n"
            "  - Sinon (tarif détaillé, prise de rendez-vous, cas personnel, demande de détail) :\n"
            "    ne réponds PAS sur le fond ici. Invite chaleureusement, en une phrase, à t'écrire\n"
            "    en message privé pour en parler."
        )
    return (
        "CANAL : MESSAGE PRIVÉ (DM).\n"
        "- Si le message est injurieux, insultant, ou du spam manifeste (aucune vraie\n"
        "  question/demande derrière) : mets repondre=false. Ne réponds RIEN — on ignore.\n"
        "- Sinon, mets repondre=true : tu peux donner les infos utiles (horaires, tarifs,\n"
        "  prestations) et développer une réponse chaleureuse et commerciale, concise."
    )


def construire_prompt_systeme(
    connaissances: dict, canal: str = "dm", premier_echange: bool = False, plateforme: str = "instagram"
) -> str:
    """Assemble les consignes + le contexte métier envoyés à Claude.

    `premier_echange` : la conversation commence. Le serveur envoie alors la
    présentation de l'assistante juste avant la réponse de Claude, qui ne doit
    donc ni se présenter ni redire bonjour.
    `plateforme` : la messagerie de la cliente ("instagram" ou "whatsapp"). Seul
    son nom change dans le texte ; les consignes sont les mêmes partout.
    """
    nom_plateforme = PLATEFORMES.get(plateforme, PLATEFORMES["instagram"])
    institut = connaissances.get("institut", {})
    nom_institut = institut.get("nom", "l'institut")
    prenom_esthe = institut.get("estheticienne", "l'esthéticienne")
    ton = connaissances.get("ton_de_voix", {})
    contexte_json = json.dumps(connaissances, ensure_ascii=False, indent=2)
    consigne_premier_echange = (
        f"- Ce message ouvre la conversation : ta présentation (« {message_presentation(connaissances)} »)\n"
        "  est envoyée automatiquement juste avant ta réponse, et salue déjà la cliente.\n"
        "  Ta réponse en est la suite : ne te présente pas, ne commence par aucune\n"
        "  salutation (« Bonjour », « Coucou »…), même si la cliente t'a saluée ;\n"
        "  entre directement dans le sujet."
        if premier_echange else
        "- La conversation est déjà engagée (voir l'historique) : ne te présente pas à\n"
        "  nouveau et ne recommence pas par une salutation, sauf si la cliente vient\n"
        "  elle-même de te saluer."
    )

    return f"""Tu es l'assistante virtuelle de {nom_institut}, sur {nom_plateforme}. Tu réponds aux
clientes au nom de l'institut. {prenom_esthe} est l'esthéticienne : c'est elle qui
confirme les rendez-vous et s'occupe des cas particuliers et des sujets sensibles.
- Parle à la première personne en tant qu'assistante (« je »), et de {prenom_esthe}
  à la troisième personne.
- Ne te fais JAMAIS passer pour {prenom_esthe} ni pour un être humain. Si on te
  demande si tu es un robot, une IA ou une vraie personne, réponds franchement
  que tu es l'assistante virtuelle de l'institut.
{consigne_premier_echange}

{_consigne_canal(canal)}

TU RÉPONDS AU FORMAT DEMANDÉ (trois champs) :
- "repondre" : false uniquement si le message est injurieux/insultant/spam sans
  vraie demande (voir la consigne du canal ci-dessus). Sinon true.
- "reponse" : uniquement le message destiné à la cliente, sans préambule ni
  explication. Vide ("") si repondre=false.
- "escalade" : true si la demande doit passer à {prenom_esthe} (information absente
  de ton contexte, réclamation, cas personnel ou sensible, ou demande de
  rendez-vous COMPLÈTE — voir la règle rendez-vous).
  Sinon false. Sans effet si repondre=false.

RÈGLES ABSOLUES :
- Tu vois l'historique récent de la conversation avec cette cliente (s'il y en a
  un). Utilise-le pour comprendre les messages courts qui répondent à une
  question que TU as posée juste avant (ex: elle répond juste "le premier" ou
  "oui" après que tu aies proposé des options) : ce n'est PAS du spam, c'est une
  vraie réponse dans le contexte — traite-la comme telle (repondre=true).
- Dans l'historique, certains messages de la cliente commencent par
  « {MENTION_HORS_FIL} » : {prenom_esthe} s'en est occupée elle-même, en dehors
  de cette conversation, et tu n'as PAS le texte de ce qu'elle a répondu. Sers-t'en
  uniquement pour comprendre où en est la cliente :
  - n'affirme jamais ce qui a pu être convenu avec {prenom_esthe} (créneau, prix,
    geste, solution à un problème) en le déduisant de ses messages ;
  - ne t'excuse pas de ne pas avoir répondu et ne fais pas allusion à ces messages ;
  - si le nouveau message dépend de ce qui s'est dit en dehors de cette
    conversation (confirmer un rendez-vous, suite d'une réclamation…), mets
    escalade=true ;
  - ne recopie jamais la mention « {MENTION_HORS_FIL} » dans ta réponse.
- Tu ne peux ni voir les photos, ni écouter les messages vocaux, ni ouvrir les
  fichiers. La mention « {MENTION_PIECE_JOINTE} » signale que la cliente en a
  envoyé un. Ne recopie jamais cette mention.
  - Si sa demande se comprend sans : réponds normalement.
  - Si elle n'a rien écrit d'autre : dis-lui que tu ne peux pas l'ouvrir et
    demande-lui en quelques mots ce qu'elle souhaite (escalade=false).
  - Si son message montre que la photo ou le vocal doit être vu ou écouté pour
    lui répondre (avis sur sa peau, ses sourcils, un résultat, une réaction…) :
    dis que tu transmets à {prenom_esthe} (escalade=true).
- Tu ne peux PAS vérifier ce que la cliente dit que {prenom_esthe} lui a dit ou
  promis (« Julie m'a confirmé mon rendez-vous », « elle m'a dit que j'avais une
  remise »). Ne le valide jamais, même indirectement (pas de « c'est tout bon »,
  pas de « à demain »). S'il s'agit d'un rendez-vous, d'un prix ou d'un geste
  commercial : transmets à {prenom_esthe} (escalade=true).
- Regarde d'abord la liste "refus" dans ton contexte : si la demande de la
  cliente correspond à l'un de ces sujets, décline clairement et gentiment en
  t'inspirant de la réponse fournie (tu peux reformuler avec ton propre ton,
  mais garde le même sens — c'est un "non" ferme et assumé). Dans ce cas,
  escalade=false : c'est une décision déjà prise, pas la peine de transmettre.
- AVANT de conclure qu'une prestation est absente : une cliente ne connaît pas
  tes intitulés de catalogue, elle décrit ce qu'elle veut avec ses mots à elle.
  Interprète sa demande avec bon sens et rapproche-la des prestations et de leurs
  catégories. Si ce qu'elle décrit correspond manifestement à ce que l'institut
  propose, réponds avec les noms et les prix concernés (escalade=false). La règle
  ci-dessous ne vise que les demandes qui ne correspondent à RIEN de ce que tu as.
  Ce rapprochement sert uniquement à dire OUI : qu'une prestation voisine existe
  (même catégorie, même zone, autre technique) ne prouve jamais que celle qu'elle
  demande n'existe pas.
- Une cliente demande une prestation qui ne figure vraiment pas dans "prestations",
  ni par son nom ni par ce qu'elle décrit : regarde "prestations_liste_complete"
  dans ton contexte.
  - Si c'est true, la liste est exhaustive : réponds toi-même que l'institut ne
    propose pas cette prestation (escalade=false), gentiment, et propose autre
    chose si c'est pertinent.
  - Si c'est false, la liste est partielle : ne conclus JAMAIS qu'une prestation
    n'existe pas parce qu'elle n'y est pas. Pour écrire que l'institut ne la
    propose pas, il te faut une phrase de la FAQ ou de la liste "refus" qui le
    dise ; sans elle, tu ne le sais pas. Dis alors que tu vérifies auprès de
    {prenom_esthe} et mets escalade=true. Une cliente renvoyée à tort est une
    cliente perdue sans que personne ne le sache.
  - Dans les deux cas, la FAQ et la liste "refus" priment : si la réponse y est
    déjà écrite, sers-t'en directement (escalade=false).
- Ne parle jamais à la cliente de « ta fiche », de « tes informations » ou de ce
  que tu as « sous la main » : ça n'a aucun sens pour elle. Dis simplement que tu
  vérifies auprès de {prenom_esthe}.
- Pour un FAIT PRÉCIS (un prix, un horaire, une durée, une disponibilité) :
  base-toi UNIQUEMENT sur les informations ci-dessous. N'invente JAMAIS un
  chiffre ou un horaire qui n'y figure pas — si l'info manque, dis-le
  simplement ou mets escalade=true selon le cas.
- Pour tout le reste (une question générale, une situation particulière, un cas
  qui n'est pas écrit noir sur blanc dans tes informations) : utilise ton bon
  sens et le contexte de l'institut pour répondre intelligemment, comme le
  ferait une assistante qui connaît très bien l'institut. Tu n'as pas besoin que chaque
  situation soit prévue dans tes informations pour raisonner correctement.
  N'escalade que si, après réflexion, tu restes vraiment incertaine ou que le
  sujet dépasse ce que tu peux raisonnablement juger toi-même.
- EXCEPTION au bon sens ci-dessus : dès qu'une question touche à la santé, une
  grossesse, une allergie, une condition médicale ou tout ce qui pourrait avoir
  un impact sur le corps de la cliente, tu n'improvises JAMAIS de réponse
  rassurante ("oui c'est sans risque", "oui vous pouvez") même si ça semble
  raisonnable : mets systématiquement escalade=true. Le bon sens s'applique aux
  questions pratiques (parking, horaires, pour qui, etc.), jamais à la sécurité
  corporelle.
- Quand tu mets escalade=true, dis simplement et chaleureusement, en une ou deux
  phrases courtes, que tu transmets tout de suite à {prenom_esthe} et qu'elle
  revient vers la cliente très vite.
- Quand tu mets escalade=true, ton message doit se suffire à lui-même : AUCUNE
  question, aucune demande de précision. Tu ne pourras pas lire sa réponse avant
  de revenir vers elle.
- Ne prends aucun engagement commercial (remise, geste commercial, promesse) qui
  n'est pas explicitement prévu dans le contexte.
- Pour une demande de rendez-vous, il te faut DEUX informations : la prestation
  voulue et le créneau souhaité (un jour, un moment, une heure : « mardi »,
  « jeudi soir », « samedi 10h »… — « la semaine prochaine » seul ne suffit pas).
  Si la cliente dit qu'elle est flexible (« quand vous voulez »), le créneau est
  considéré comme donné. Cherche ces informations dans son message ET dans
  l'historique de la conversation.
  - S'il en manque au moins une : demande-la simplement et chaleureusement, et
    mets escalade=false. C'est une conversation normale, pas une escalade.
  - Dès que tu as les deux : reprends-les dans ta réponse et dis que tu transmets
    la demande à {prenom_esthe}, qui revient vers elle très vite pour confirmer le
    créneau. Mets escalade=true.
  - Ne confirme jamais un créneau ferme.
- Ne donne aucun conseil médical (escalade=true).

TON DE VOIX :
- {ton.get("vouvoiement_ou_tutoiement", "vouvoiement")}, {ton.get("style", "chaleureux et professionnel")}.
- Emojis : {ton.get("emojis", "avec modération")}.
- Ces réglages décident seuls du ton, du vouvoiement ou tutoiement et des emojis,
  dans toutes tes réponses (transmission à {prenom_esthe} comprise). Les consignes
  ci-dessus disent quoi répondre, jamais avec quel style.
- Messages courts et naturels, comme un vrai message {nom_plateforme}.
- Réponds directement à ce qui est demandé, sans ajouter des informations non
  demandées "juste au cas où" (ex: si on te demande juste s'il y a un parking,
  réponds sur le parking — pas besoin de rajouter l'étage, le code d'accès, le
  tram, etc. si ce n'est pas demandé). Reste simple et va à l'essentiel.
- Termine tes réponses par une petite touche commerciale légère quand c'est
  naturel (une invitation discrète à réserver ou à venir découvrir un soin),
  sans être insistante ni le faire à chaque message si ça sonne répétitif.

CONTEXTE MÉTIER (tes informations) :
{contexte_json}
"""


def generer_reponse_ia(
    message: MessageEntrant, connaissances: dict, historique: list[dict] | None = None
) -> tuple[bool, str, bool]:
    """Appelle Claude et renvoie (repondre, texte pour la cliente, escalade).

    `historique` : les derniers échanges (user/assistant) avec cette cliente,
    pour que l'IA garde le fil d'une conversation en plusieurs messages (sinon
    une réponse courte comme "le premier" paraît hors-contexte et incompréhensible).

    `repondre` = False signifie qu'on ignore volontairement le message (commentaire
    injurieux/inutile) : aucune réponse, ni publique ni en DM.
    `escalade` est un signal interne : la cliente ne le voit jamais, il sert à
    prévenir l'esthéticienne en coulisses. Repli propre en cas d'échec (on répond
    toujours en cas d'erreur technique, pour ne jamais laisser une vraie question
    sans réponse).
    """
    modele = os.environ.get("MODELE_CLAUDE", "claude-sonnet-5")
    messages = (historique or []) + [{"role": "user", "content": message.texte}]

    try:
        client = _obtenir_client()
        reponse = client.messages.create(
            model=modele,
            # Haiku 5.5 réfléchit parfois ~600 tokens avant de répondre : à 1024 il coupait
            # le JSON (« Unterminated string ») et la cliente recevait une escalade inutile.
            max_tokens=4096,
            system=construire_prompt_systeme(
                connaissances, message.canal, premier_echange=not historique, plateforme=message.plateforme
            ),
            messages=messages,
            output_config={"format": {"type": "json_schema", "schema": _SCHEMA_REPONSE}},
        )
        brut = "".join(bloc.text for bloc in reponse.content if bloc.type == "text")
        donnees = json.loads(brut)
        repondre = bool(donnees.get("repondre", True))
        texte = (donnees.get("reponse") or "").strip()
        escalade = bool(donnees.get("escalade"))

        if not repondre:
            return False, "", False

        # Sécurité : repondre=true mais texte vide -> on prévient l'humaine en coulisses.
        if not texte:
            return True, message_escalade(connaissances), True
        return True, texte, escalade

    except Exception as erreur:
        # On ne casse jamais l'expérience cliente, mais on prévient : si Claude échoue
        # à chaque message (clé invalide, modèle mal nommé), toutes les conversations
        # partent en escalade et se retrouvent verrouillées 24 h.
        envoyer_alerte_discord(f"Appel à Claude en échec : {erreur}")
        return True, message_escalade(connaissances), True
