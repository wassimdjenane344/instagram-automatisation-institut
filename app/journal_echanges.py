"""Journal des échanges : tout ce que le bot dit, gardé pour être relu après coup.

But : permettre à l'esthéticienne de relire les réponses envoyées (tous les deux ou
trois jours) et de juger si le bot lui convient — sans rien changer au trajet d'un
message. Le journal n'est écrit qu'APRÈS l'envoi, et il ne doit jamais empêcher une
réponse de partir : toute erreur ici est seulement écrite dans les logs.

Chaque échange est :
- gardé dans la base (c'est ce que lit `scripts/exporter_conversations.py` pour
  fabriquer le document de relecture) ;
- posté en direct sur un salon Discord privé (WEBHOOK_DISCORD_JOURNAL), s'il est configuré.

Les échanges sont effacés au bout de DUREE_CONSERVATION_JOURS, comme les conversations.
"""

import time
from contextlib import closing

from app.alerte_discord import envoyer_sur_discord
from app.base_donnees import ouvrir_base


def journaliser_echange(
    id_abonne: str,
    prenom: str,
    message_cliente: str,
    reponse_bot: str | None,
    transmis: bool = False,
) -> None:
    """Note un échange. `reponse_bot` vaut None quand le bot s'est tu (conversation
    prise en charge par l'esthéticienne). `transmis` : l'esthéticienne a été prévenue."""
    try:
        with closing(ouvrir_base()) as base, base:
            base.execute(
                "INSERT INTO journal_echanges "
                "(horodatage, id_abonne, prenom, message_cliente, reponse_bot, transmis) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (time.time(), id_abonne, prenom, message_cliente, reponse_bot, int(transmis)),
            )
        envoyer_sur_discord(
            _rediger_message_discord(prenom, message_cliente, reponse_bot, transmis),
            variable_webhook="WEBHOOK_DISCORD_JOURNAL",
        )
    except Exception as erreur:
        # Le journal est un confort : il ne doit jamais gêner une vraie réponse.
        print(f"[journal] Échange non journalisé : {erreur}")


def purger_journal_ancien(duree_jours: float) -> None:
    """Supprime les échanges plus vieux que `duree_jours`."""
    limite = time.time() - duree_jours * 86400
    with closing(ouvrir_base()) as base, base:
        base.execute("DELETE FROM journal_echanges WHERE horodatage < ?", (limite,))


def _rediger_message_discord(
    prenom: str, message_cliente: str, reponse_bot: str | None, transmis: bool
) -> str:
    nom = prenom or "Cliente"
    texte = f"**{nom}** : {message_cliente}\n"
    if reponse_bot is None:
        return texte + "*(le bot s'est tu : conversation prise en charge par l'esthéticienne)*"
    texte += f"**Assistante** : {reponse_bot}"
    if transmis:
        texte += "\n*(transmis à l'esthéticienne)*"
    return texte
