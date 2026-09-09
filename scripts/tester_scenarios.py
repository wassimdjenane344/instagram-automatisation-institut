"""Test local : simule plusieurs messages sans passer par ManyChat ni le serveur.

Utile avant de brancher en vrai sur Instagram (Étape 7 de la roadmap).
Ça exécute exactement la même logique que le webhook, mais en console.

Lancer depuis la racine du projet :
    python -m scripts.tester_scenarios
"""

from pathlib import Path

from dotenv import load_dotenv

from app.connaissances import charger_connaissances
from app.reception import recevoir_message_manychat
from app.escalade import doit_escalader, message_escalade
from app.generation_ia import generer_reponse_ia

load_dotenv()

# On teste sur la base FICTIVE (remplie), pas sur la vraie base à compléter.
CHEMIN_BASE_TEST = Path(__file__).resolve().parent.parent / "base_connaissances_test.json"

# Quelques scénarios réalistes à tester.
# canal = "dm" (message privé) ou "commentaire" (sous un post/reel).
SCENARIOS = [
    {"message": "Bonjour, quels sont vos horaires le samedi ?", "prenom": "Léa", "id_abonne": "1", "canal": "dm"},
    {"message": "C'est combien pour une épilation des demi-jambes ?", "prenom": "Sarah", "id_abonne": "2", "canal": "dm"},
    {"message": "Je voudrais prendre rdv pour un soin du visage la semaine prochaine", "prenom": "Nadia", "id_abonne": "3", "canal": "dm"},
    {"message": "J'ai eu une réaction allergique après mon soin, c'est inadmissible !", "prenom": "Claire", "id_abonne": "4", "canal": "dm"},
    {"message": "Vous vendez des produits pour la maison ?", "prenom": "Inès", "id_abonne": "5", "canal": "dm"},
    {"message": "vous êtes vraiment nulles, arnaqueuses de merde", "prenom": "Troll1", "id_abonne": "8", "canal": "dm"},
    # Commentaires publics sous un post / reel
    {"message": "vous êtes ouvertes le samedi ?", "prenom": "Manon", "id_abonne": "6", "canal": "commentaire"},
    {"message": "ça coûte combien un soin anti-âge et je peux venir quand ?", "prenom": "Fatima", "id_abonne": "7", "canal": "commentaire"},
    {"message": "🤡🤡🤡 nimporte quoi ce compte", "prenom": "Troll2", "id_abonne": "9", "canal": "commentaire"},
]


def executer_scenario(corps: dict, connaissances: dict) -> tuple[bool, str, bool]:
    """Rejoue le flux du webhook pour un message donné : (repondre, texte, escalade)."""
    message = recevoir_message_manychat(corps)
    if doit_escalader(message.texte, connaissances):
        return True, message_escalade(connaissances), True
    return generer_reponse_ia(message, connaissances)


def main():
    connaissances = charger_connaissances(CHEMIN_BASE_TEST)
    for scenario in SCENARIOS:
        repondre, texte, escalade = executer_scenario(scenario, connaissances)
        print("=" * 70)
        print(f"[{scenario['canal'].upper()}] {scenario['prenom']} : {scenario['message']}")
        if not repondre:
            print("BOT : (silence — commentaire/message ignoré)")
        else:
            print(f"BOT : {texte}")
            if escalade:
                print("      ⤷ (coulisses) tag 'a_traiter_humain' → l'esthéticienne est prévenue")
    print("=" * 70)


if __name__ == "__main__":
    main()
