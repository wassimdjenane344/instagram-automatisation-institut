"""Résumé quotidien sur Discord, et ménage des vieilles données.

Pourquoi un résumé : la panne la plus dangereuse est celle où il ne se passe RIEN.
Si ManyChat cesse d'appeler le serveur (abonnement expiré, Instagram déconnecté,
flow désactivé), aucune erreur ne se produit, donc aucune alerte ne part. C'est
déjà arrivé pendant deux mois sans que personne ne le voie. Un résumé chaque soir
rend ce silence visible : « 0 message reçu aujourd'hui » saute aux yeux.

Au passage, chaque soir : suppression des conversations inactives depuis
DUREE_CONSERVATION_JOURS et des verrous déjà levés.
"""

import asyncio
import os
from contextlib import closing
from datetime import datetime
from zoneinfo import ZoneInfo

from app.alerte_discord import envoyer_sur_discord
from app.base_donnees import ouvrir_base
from app.journal_echanges import purger_journal_ancien
from app.memoire import purger_conversations_anciennes
from app.verrou_escalade import purger_verrous_expires

FUSEAU_HORAIRE = ZoneInfo("Europe/Paris")

# Compteurs suivis, dans l'ordre du résumé : nom -> libellé affiché.
LIBELLES_COMPTEURS = {
    "messages_recus": "messages reçus",
    "reponses_envoyees": "réponses envoyées",
    "transmissions": "transmis à l'esthéticienne",
    "echecs": "échecs",
}


def compter(nom: str) -> None:
    """Ajoute 1 au compteur du jour (messages reçus, réponses envoyées…)."""
    with closing(ouvrir_base()) as base, base:
        base.execute(
            "INSERT INTO compteurs (jour, nom, valeur) VALUES (?, ?, 1) "
            "ON CONFLICT(jour, nom) DO UPDATE SET valeur = valeur + 1",
            (_aujourd_hui(), nom),
        )


def rediger_resume(jour: str) -> str:
    """Rédige le résumé d'une journée (jour au format AAAA-MM-JJ)."""
    with closing(ouvrir_base()) as base:
        valeurs = dict(base.execute("SELECT nom, valeur FROM compteurs WHERE jour = ?", (jour,)).fetchall())

    date_lisible = datetime.fromisoformat(jour).strftime("%d/%m")
    chiffres = ", ".join(f"{valeurs.get(nom, 0)} {libelle}" for nom, libelle in LIBELLES_COMPTEURS.items())
    resume = f"Résumé du {date_lisible} : {chiffres}."
    if valeurs.get("messages_recus", 0) == 0:
        resume += (
            "\nATTENTION : aucun message reçu aujourd'hui. Normal si l'institut était fermé ; "
            "sinon, vérifier que ManyChat est toujours actif (abonnement, connexion Instagram, flow)."
        )
    return resume


async def boucle_resume_quotidien() -> None:
    """Tourne en fond : chaque soir à partir de HEURE_RESUME, envoie le résumé et fait le ménage."""
    heure_resume = int(os.environ.get("HEURE_RESUME", "21"))
    duree_conservation_jours = float(os.environ.get("DUREE_CONSERVATION_JOURS", "30"))

    while True:
        try:
            maintenant = datetime.now(FUSEAU_HORAIRE)
            jour = maintenant.date().isoformat()
            if maintenant.hour >= heure_resume and not _resume_deja_envoye(jour):
                resume = rediger_resume(jour)
                print(f"[résumé] {resume}")
                await asyncio.to_thread(envoyer_sur_discord, resume)
                _marquer_resume_envoye(jour)
                purger_conversations_anciennes(duree_conservation_jours)
                purger_verrous_expires()
                # En dernier : si le journal échoue, il ne prive pas les verrous de leur ménage.
                purger_journal_ancien(duree_conservation_jours)
        except Exception as erreur:
            # Le résumé ne doit jamais arrêter le serveur : on note et on réessaiera.
            print(f"[résumé] Erreur : {erreur}")

        # Vérification toutes les 10 minutes : largement assez précis pour un résumé du soir.
        await asyncio.sleep(600)


def _aujourd_hui() -> str:
    return datetime.now(FUSEAU_HORAIRE).date().isoformat()


def _resume_deja_envoye(jour: str) -> bool:
    with closing(ouvrir_base()) as base:
        return base.execute("SELECT 1 FROM resumes_envoyes WHERE jour = ?", (jour,)).fetchone() is not None


def _marquer_resume_envoye(jour: str) -> None:
    with closing(ouvrir_base()) as base, base:
        base.execute("INSERT OR IGNORE INTO resumes_envoyes (jour) VALUES (?)", (jour,))
