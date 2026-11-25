"""Petite base de données locale (SQLite) : ce qui doit survivre à un redémarrage.

Un redémarrage du serveur arrive plus souvent qu'on ne croit : déploiement, mise à
jour, maintenance OVH. Tant que tout vivait en mémoire vive, il effaçait les
verrous d'escalade — le bot pouvait alors reprendre la parole en pleine
réclamation. On garde donc sur disque, dans un seul fichier :
- l'historique des conversations (memoire.py) ;
- les verrous d'escalade (verrou_escalade.py) ;
- les compteurs du résumé quotidien (resume_quotidien.py) ;
- le journal des échanges, pour la relecture par l'esthéticienne (journal_echanges.py).

SQLite n'a besoin d'aucun serveur : c'est un simple fichier. Sous Docker, il doit
se trouver dans le volume `donnees` (voir docker-compose.yml), sinon il disparaît à
chaque reconstruction de l'image.
"""

import os
import sqlite3
from pathlib import Path

_TABLES = (
    "CREATE TABLE IF NOT EXISTS historiques ("
    " id_abonne TEXT PRIMARY KEY, messages TEXT NOT NULL, mis_a_jour REAL NOT NULL)",
    "CREATE TABLE IF NOT EXISTS verrous (id_abonne TEXT PRIMARY KEY, fin REAL NOT NULL)",
    "CREATE TABLE IF NOT EXISTS compteurs ("
    " jour TEXT NOT NULL, nom TEXT NOT NULL, valeur INTEGER NOT NULL, PRIMARY KEY (jour, nom))",
    "CREATE TABLE IF NOT EXISTS resumes_envoyes (jour TEXT PRIMARY KEY)",
    "CREATE TABLE IF NOT EXISTS journal_echanges ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, horodatage REAL NOT NULL, id_abonne TEXT NOT NULL,"
    " prenom TEXT NOT NULL, message_cliente TEXT NOT NULL, reponse_bot TEXT, transmis INTEGER NOT NULL)",
)


def ouvrir_base() -> sqlite3.Connection:
    """Ouvre la base, en la créant au premier usage. À refermer après usage."""
    chemin = Path(os.environ.get("CHEMIN_BASE_DONNEES", "donnees/bot.sqlite3"))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    base = sqlite3.connect(chemin)
    for requete in _TABLES:
        base.execute(requete)
    return base
