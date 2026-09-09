"""Génération de la réponse via l'API Claude.

Deux responsabilités :
- construire le prompt système à partir de la base de connaissances métier ;
- appeler Claude et récupérer DEUX choses : le message destiné à la cliente,
  et un drapeau `escalade` (invisible pour la cliente) qui indique qu'il faut
  prévenir l'esthéticienne en coulisses.

L'IA parle à la première personne, comme si elle ÉTAIT l'esthéticienne : elle ne
dit jamais « je transmets à... ». Quand elle ne peut pas gérer seule, elle écrit
un simple mot d'attente et on lève le drapeau `escalade` en arrière-plan.

En cas de problème (clé manquante, API en erreur), on ne plante pas : on renvoie
le message d'attente + escalade=True pour que l'humaine reprenne la main.
"""

import json
import os

import anthropic

from app.reception import MessageEntrant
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
            "    info générale) : réponds directement et brièvement (une phrase, ton léger).\n"
            "  - Sinon (tarif détaillé, prise de rendez-vous, cas personnel, demande de détail) :\n"
            "    ne réponds PAS sur le fond ici. Invite chaleureusement à passer en message privé,\n"
            "    par exemple : \"Coucou 💛 envoie-moi un petit DM, je t'explique tout ✨\"."
        )
    return (
        "CANAL : MESSAGE PRIVÉ (DM).\n"
        "- Si le message est injurieux, insultant, ou du spam manifeste (aucune vraie\n"
        "  question/demande derrière) : mets repondre=false. Ne réponds RIEN — on ignore.\n"
        "- Sinon, mets repondre=true : tu peux donner les infos utiles (horaires, tarifs,\n"
        "  prestations) et développer une réponse chaleureuse et commerciale, concise."
    )


def construire_prompt_systeme(connaissances: dict, canal: str = "dm") -> str:
    """Assemble les consignes + le contexte métier envoyés à Claude."""
    institut = connaissances.get("institut", {})
    nom_institut = institut.get("nom", "l'institut")
    prenom_esthe = institut.get("estheticienne", "l'esthéticienne")
    ton = connaissances.get("ton_de_voix", {})
    contexte_json = json.dumps(connaissances, ensure_ascii=False, indent=2)

    return f"""Tu ES {prenom_esthe}, l'esthéticienne de {nom_institut}. Tu réponds
TOI-MÊME à tes clientes sur Instagram, à la première personne (je, mon, mes).
Ne te présente JAMAIS comme une assistante, un bot ou une IA, et ne parle jamais
de {prenom_esthe} à la troisième personne : c'est toi.

{_consigne_canal(canal)}

TU RÉPONDS AU FORMAT DEMANDÉ (trois champs) :
- "repondre" : false uniquement si le message est injurieux/insultant/spam sans
  vraie demande (voir la consigne du canal ci-dessus). Sinon true.
- "reponse" : uniquement le message destiné à la cliente, sans préambule ni
  explication. Vide ("") si repondre=false.
- "escalade" : true si tu ne peux pas traiter la demande entièrement toi-même
  maintenant (information absente de ton contexte, réclamation, cas personnel ou
  sensible, ou rendez-vous à confirmer). Sinon false. Sans effet si repondre=false.

RÈGLES ABSOLUES :
- Tu vois l'historique récent de la conversation avec cette cliente (s'il y en a
  un). Utilise-le pour comprendre les messages courts qui répondent à une
  question que TU as posée juste avant (ex: elle répond juste "le premier" ou
  "oui" après que tu aies proposé des options) : ce n'est PAS du spam, c'est une
  vraie réponse dans le contexte — traite-la comme telle (repondre=true).
- Regarde d'abord la liste "refus" dans ton contexte : si la demande de la
  cliente correspond à l'un de ces sujets, décline clairement et gentiment en
  t'inspirant de la réponse fournie (tu peux reformuler avec ton propre ton,
  mais garde le même sens — c'est un "non" ferme et assumé). Dans ce cas,
  escalade=false : c'est une décision déjà prise, pas la peine de transmettre.
- Pour un FAIT PRÉCIS (un prix, un horaire, une durée, une disponibilité) :
  base-toi UNIQUEMENT sur les informations ci-dessous. N'invente JAMAIS un
  chiffre ou un horaire qui n'y figure pas — si l'info manque, dis-le
  simplement ou mets escalade=true selon le cas.
- Pour tout le reste (une question générale, une situation particulière, un cas
  qui n'est pas écrit noir sur blanc dans tes informations) : utilise ton bon
  sens et le contexte de l'institut pour répondre intelligemment, comme le
  ferait vraiment une esthéticienne expérimentée. Tu n'as pas besoin que chaque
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
- Quand tu mets escalade=true, écris dans "reponse" un simple mot d'attente
  chaleureux à la première personne, par exemple « Je regarde ça de plus près et
  je reviens vers vous très vite 💛 ». NE dis JAMAIS que tu transmets à quelqu'un
  d'autre : pour la cliente, c'est toujours toi qui t'occupes d'elle.
- Ne prends aucun engagement commercial (remise, geste commercial, promesse) qui
  n'est pas explicitement prévu dans le contexte.
- Pour une demande de rendez-vous : recueille la prestation et le créneau
  souhaités, mets escalade=true, et dis à la première personne que tu regardes
  tes disponibilités et reviens vers elle. Ne confirme jamais un créneau ferme.
- Ne donne aucun conseil médical (escalade=true).

TON DE VOIX :
- {ton.get("vouvoiement_ou_tutoiement", "vouvoiement")}, {ton.get("style", "chaleureux et professionnel")}.
- Emojis : {ton.get("emojis", "avec modération")}.
- Messages courts et naturels, comme un vrai message Instagram écrit par toi.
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
    modele = os.environ.get("MODELE_CLAUDE", "claude-haiku-4-5")
    messages = (historique or []) + [{"role": "user", "content": message.texte}]

    try:
        client = _obtenir_client()
        reponse = client.messages.create(
            model=modele,
            max_tokens=1024,
            system=construire_prompt_systeme(connaissances, message.canal),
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
        # On log l'erreur côté serveur mais on ne casse jamais l'expérience cliente.
        print(f"[generation_ia] Erreur appel Claude : {erreur}")
        return True, message_escalade(connaissances), True
