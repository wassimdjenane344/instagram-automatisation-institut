"""Mémoire de conversation, par cliente (id_abonne).

Sans mémoire, chaque message serait traité isolément et l'IA perdrait le fil
d'une conversation en plusieurs messages (ex: le bot demande "quel soin ?" et
la cliente répond juste "le premier" — sans contexte, ce message paraît vague
et l'IA peut le traiter comme du bruit au lieu d'y répondre).

On garde les derniers messages de chaque cliente :
- les échanges où le bot a répondu (message de la cliente + réponse du bot) ;
- les messages de la cliente auxquels le bot n'a PAS répondu, parce que
  l'esthéticienne s'en occupe (conversation verrouillée). Ils portent la mention
  MENTION_HORS_FIL. Le bot ne voit jamais ce que l'esthéticienne répond : ces
  messages l'aident à deviner où en est la conversation quand il reprend la main.

La mémoire est enregistrée sur disque (base_donnees.py) : elle survit aux
redémarrages. Les conversations inactives depuis DUREE_CONSERVATION_JOURS sont
supprimées chaque soir (resume_quotidien.py) : on ne garde pas des échanges
personnels plus longtemps que nécessaire.
"""

import json
import time
from contextlib import closing

from app.base_donnees import ouvrir_base

# Nombre max de messages gardés par cliente (cliente + bot confondus) : 20 allers-retours.
NB_MAX_MESSAGES = 40

# Mention placée devant les messages de la cliente pris en charge par l'esthéticienne
# en dehors de la conversation du bot. Le prompt explique à Claude ce qu'elle signifie.
MENTION_HORS_FIL = "[pris en charge hors de ce fil]"


def recuperer_historique(id_abonne: str) -> list[dict]:
    """Renvoie l'historique d'une cliente (liste vide si nouvelle ou inconnue)."""
    with closing(ouvrir_base()) as base:
        ligne = base.execute(
            "SELECT messages FROM historiques WHERE id_abonne = ?", (id_abonne,)
        ).fetchone()
    return json.loads(ligne[0]) if ligne else []


def ajouter_echange(id_abonne: str, message_cliente: str, reponse_bot: str) -> None:
    """Ajoute un échange où le bot a répondu : le message de la cliente et sa réponse."""
    _ajouter(id_abonne, [
        {"role": "user", "content": message_cliente},
        {"role": "assistant", "content": reponse_bot},
    ])


def ajouter_message_sans_reponse(id_abonne: str, message_cliente: str) -> None:
    """Ajoute un message de la cliente auquel le bot n'a pas répondu (l'esthéticienne gère)."""
    _ajouter(id_abonne, [{"role": "user", "content": f"{MENTION_HORS_FIL} {message_cliente}"}])


def purger_conversations_anciennes(duree_jours: float) -> None:
    """Supprime les conversations sans aucun nouveau message depuis `duree_jours`."""
    limite = time.time() - duree_jours * 86400
    with closing(ouvrir_base()) as base, base:
        base.execute("DELETE FROM historiques WHERE mis_a_jour < ?", (limite,))


def _ajouter(id_abonne: str, nouveaux_messages: list[dict]) -> None:
    if not id_abonne:
        return
    historique = recuperer_historique(id_abonne) + nouveaux_messages
    _limiter(historique)
    with closing(ouvrir_base()) as base, base:
        base.execute(
            "INSERT INTO historiques (id_abonne, messages, mis_a_jour) VALUES (?, ?, ?) "
            "ON CONFLICT(id_abonne) DO UPDATE SET messages = excluded.messages, mis_a_jour = excluded.mis_a_jour",
            (id_abonne, json.dumps(historique, ensure_ascii=False), time.time()),
        )


def _limiter(historique: list[dict]) -> None:
    """Ne garde que les derniers messages, en commençant toujours par un message de la cliente."""
    del historique[:-NB_MAX_MESSAGES]
    # L'API Claude refuse un historique qui commence par une réponse du bot. Avec des
    # messages sans réponse, la coupe peut tomber au milieu d'un échange : on retire
    # alors la réponse orpheline du début.
    while historique and historique[0]["role"] != "user":
        del historique[0]
