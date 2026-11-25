"""Fabrique le document de relecture des conversations, pour l'esthéticienne.

Le résultat est une page web unique, lisible sur ordinateur comme sur téléphone,
qu'on peut aussi enregistrer en PDF (Ctrl+P, « Enregistrer au format PDF »).
Les échanges sont regroupés par cliente, dans l'ordre, avec une case « convient /
à corriger » pour chaque réponse du bot.

Utilisation, sur le serveur (depuis le dossier du projet) :

    docker compose exec -T bot python -m scripts.exporter_conversations --jours 3 > relecture.html

Puis récupérer le fichier sur son PC (scp) et l'ouvrir ou l'envoyer.
Options : --jours N (par défaut 3), --institut "Lusiderm" (titre du document).
"""

import argparse
import sys
import time
from contextlib import closing
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from app.base_donnees import ouvrir_base

FUSEAU_HORAIRE = ZoneInfo("Europe/Paris")

STYLE = """
body { font-family: system-ui, sans-serif; background: #f6f4f1; color: #222; margin: 0; padding: 24px 16px; }
main { max-width: 680px; margin: 0 auto; }
h1 { font-size: 26px; margin: 0 0 4px; }
.periode { color: #666; margin: 0 0 20px; }
.resume { background: #fff; border-radius: 12px; padding: 14px 18px; margin-bottom: 28px; }
.resume b { font-weight: 600; }
.conv { background: #fff; border-radius: 14px; padding: 18px; margin-bottom: 22px; break-inside: avoid; }
.conv h2 { font-size: 18px; margin: 0 0 14px; }
.stamp { color: #999; font-size: 13px; margin: 14px 0 4px; }
.bulle { padding: 10px 14px; border-radius: 16px; max-width: 85%; margin: 4px 0; white-space: pre-wrap; }
.cliente { background: #ececec; }
.bot { background: #f3e3e8; margin-left: auto; }
.silence { color: #777; font-style: italic; font-size: 14px; margin: 4px 0; }
.transmis { color: #a2263f; font-size: 14px; margin: 2px 0 6px; font-weight: 600; }
.avis { color: #555; font-size: 14px; margin: 4px 0 10px; }
@media print { body { background: #fff; } .conv { box-shadow: none; border: 1px solid #ddd; } }
"""


def lire_echanges(jours: float) -> list[tuple]:
    """Les échanges des `jours` derniers jours, du plus ancien au plus récent."""
    debut = time.time() - jours * 86400
    with closing(ouvrir_base()) as base:
        return base.execute(
            "SELECT horodatage, id_abonne, prenom, message_cliente, reponse_bot, transmis "
            "FROM journal_echanges WHERE horodatage >= ? ORDER BY horodatage",
            (debut,),
        ).fetchall()


def regrouper_par_cliente(echanges: list[tuple]) -> list[list[tuple]]:
    """Une liste d'échanges par cliente, les conversations les plus récentes en dernier."""
    conversations: dict[str, list[tuple]] = {}
    for echange in echanges:
        conversations.setdefault(echange[1], []).append(echange)
    return list(conversations.values())


def fabriquer_page(echanges: list[tuple], jours: float, institut: str) -> str:
    conversations = regrouper_par_cliente(echanges)
    nb_reponses = sum(1 for e in echanges if e[4] is not None)
    nb_transmis = sum(1 for e in echanges if e[5])

    page = [
        "<!doctype html><html lang='fr'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        f"<title>Relecture des conversations — {escape(institut)}</title>",
        f"<style>{STYLE}</style></head><body><main>",
        f"<h1>Relecture des conversations — {escape(institut)}</h1>",
        f"<p class='periode'>Les {int(jours)} derniers jours, au {_date_lisible(time.time())}.</p>",
        "<div class='resume'>"
        f"<b>{len(conversations)}</b> conversations · <b>{nb_reponses}</b> réponses de l'assistante · "
        f"<b>{nb_transmis}</b> transmises à vous."
        "<br>Pour chaque réponse : est-ce que ça vous ressemble ? Cochez, ou notez ce qu'il faut changer."
        "</div>",
    ]
    if not conversations:
        page.append("<p>Aucun échange sur cette période.</p>")

    for numero, conversation in enumerate(conversations, start=1):
        nom = conversation[0][2] or f"Cliente {numero}"
        page.append(f"<section class='conv'><h2>{escape(nom)}</h2>")
        for horodatage, _id, _prenom, message, reponse, transmis in conversation:
            page.append(f"<div class='stamp'>{_date_lisible(horodatage, avec_heure=True)}</div>")
            page.append(f"<div class='bulle cliente'>{escape(message)}</div>")
            if reponse is None:
                page.append("<div class='silence'>L'assistante s'est tue : conversation prise en charge par vous.</div>")
                continue
            page.append(f"<div class='bulle bot'>{escape(reponse)}</div>")
            if transmis:
                page.append("<div class='transmis'>Transmis à vous</div>")
            page.append("<div class='avis'>☐ Ça me convient &nbsp;&nbsp; ☐ À corriger : ____________________</div>")
        page.append("</section>")

    page.append("</main></body></html>")
    return "\n".join(page)


def _date_lisible(horodatage: float, avec_heure: bool = False) -> str:
    moment = datetime.fromtimestamp(horodatage, FUSEAU_HORAIRE)
    return moment.strftime("%d/%m à %H:%M" if avec_heure else "%d/%m/%Y")


def main() -> None:
    load_dotenv()
    lecture_arguments = argparse.ArgumentParser(description="Document de relecture des conversations.")
    lecture_arguments.add_argument("--jours", type=float, default=3, help="nombre de jours à inclure")
    lecture_arguments.add_argument("--institut", default="Lusiderm", help="nom affiché dans le titre")
    arguments = lecture_arguments.parse_args()

    echanges = lire_echanges(arguments.jours)
    # Sortie en UTF-8 quel que soit le terminal, sinon les accents se perdent.
    sys.stdout.reconfigure(encoding="utf-8")
    print(fabriquer_page(echanges, arguments.jours, arguments.institut))


if __name__ == "__main__":
    main()
