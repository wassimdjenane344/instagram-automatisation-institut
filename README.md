# Automatisation Instagram — Institut d'esthétique

Bot qui répond automatiquement aux DM Instagram (horaires, tarifs, prestations,
prise de contact) grâce à l'IA Claude, branché sur Instagram via ManyChat.

```
Instagram (DM) → ManyChat → notre backend (ce projet) → Claude → réponse → ManyChat → Instagram
```

## Structure

```
├── base_connaissances.json     Contenu métier (à remplir) : horaires, tarifs, FAQ, ton
├── .env.example                Modèle des secrets à copier en .env
├── requirements.txt
├── app/
│   ├── main.py                 Point d'entrée : le serveur + tout le flux
│   ├── connaissances.py        Charge base_connaissances.json
│   ├── reception.py            Normalise le message reçu de ManyChat
│   ├── generation_ia.py        Construit le prompt + appelle Claude
│   ├── escalade.py             Détecte les mots-clés sensibles (escalade silencieuse)
│   ├── memoire.py              Historique de conversation par cliente (multi-tours)
│   ├── limite_debit.py         Garde-fou anti-abus (max messages/heure/cliente)
│   └── reponse.py              Met la réponse au format ManyChat
├── Dockerfile / docker-compose.yml   Déploiement (Traefik + HTTPS auto)
└── scripts/
    └── tester_scenarios.py     Teste plusieurs messages en local (sans ManyChat)
```

## Installation (Windows / PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Puis ouvre `.env` et renseigne au minimum `CLE_API_CLAUDE` (clé de la console
Anthropic) et `SECRET_WEBHOOK` (une longue chaîne aléatoire que tu inventes).

## Tester en local (sans Instagram)

Remplis d'abord `base_connaissances.json`, puis :

```powershell
python -m scripts.tester_scenarios
```

Ça rejoue plusieurs messages types (tarif, rdv, réclamation, hors-sujet) et
affiche les réponses du bot en console.

## Lancer le serveur

```powershell
uvicorn app.main:app --reload --port 8000
```

- `GET http://localhost:8000/` → `{"statut": "ok"}` (le serveur tourne)
- `POST http://localhost:8000/webhook/manychat` → l'endpoint appelé par ManyChat

Pour que ManyChat (dans le cloud) atteigne ta machine en dev, expose le port
avec un tunnel type **ngrok** (`ngrok http 8000`) et utilise l'URL fournie.

## Configuration côté ManyChat

Dans le flow ManyChat, ajoute une action **External Request** (Dynamic Block) :

- **Méthode** : `POST`
- **URL** : `https://<ton-url>/webhook/manychat`
- **Header** : `X-Secret-Webhook: <la valeur de SECRET_WEBHOOK>`
- **Body (JSON)** :

```json
{
  "message": "{{last_input_text}}",
  "prenom": "{{first_name}}",
  "id_abonne": "{{user_id}}",
  "canal": "dm"
}
```

ManyChat enverra le message de la cliente, recevra notre réponse et l'affichera
sur Instagram.

### Commentaires sous les posts / reels

Même principe avec un 2ᵉ flow, déclencheur **Instagram Comments** :

- Même **External Request**, mais avec `"canal": "commentaire"` et le texte du
  commentaire comme `message`.
- Le bot répond alors **très court** : réponse publique directe si la question est
  simple (horaires, adresse…), sinon invitation à passer en DM pour les tarifs
  détaillés / la prise de rendez-vous.

> ⚠️ **Latence** : l'External Request de ManyChat a un timeout (~10-15 s). Un
> appel Claude tient dedans, mais garde le prompt serré. Si un jour ça coince,
> on basculera sur un envoi asynchrone via l'API ManyChat.

## Choix du modèle

Par défaut : `claude-haiku-4-5` — rapide et économique, adapté à un bot de DM
avec une base de connaissances bien cadrée. Si en test le ton ou le jugement
d'escalade manque de finesse, passe à `claude-sonnet-5` (puis `claude-opus-4-8`)
en changeant `MODELE_CLAUDE` dans le `.env`. C'est ton arbitrage
qualité / vitesse / coût — le code n'impose rien.

## Persona & escalade en coulisses

Le bot répond **à la première personne, comme s'il était l'esthéticienne** — il ne
dit jamais « je transmets à... ». Deux niveaux d'escalade, selon la sensibilité :

- **Sujets sensibles détectés par mot-clé** (réclamation, allergie, remboursement...) :
  **escalade silencieuse**. Aucun message n'est envoyé à la cliente — l'IA n'est
  JAMAIS appelée sur ces sujets. Juste le tag posé + la notif ; l'esthéticienne
  reprend la conversation elle-même, de zéro, dans l'Inbox ManyChat.
- **Cas moins sensibles mais à confirmer** (demande de rendez-vous, info absente
  du contexte) : l'IA répond avec un **mot d'attente contextuel** (ex: « Je
  regarde mes disponibilités pour jeudi 14h et je reviens vers vous 💛 ») et
  lève le même drapeau `escalade`.

Dans les deux cas, la réponse envoyée à ManyChat porte une action qui pose le tag
**`a_traiter_humain`**. Côté ManyChat, une règle séparée (déclencheur *Tag is
applied to a contact*) branche dessus :
- **Notify Assignees** → l'esthéticienne est prévenue (notif appli / email),
- **Mark conversation as Open**,
- **Remove Tag** (juste après) → le tag se retire tout seul, prêt à se
  redéclencher la prochaine fois — sinon la notif ne repart plus jamais pour
  cette même cliente.
- **Pause automations during conversations** (Settings → Inbox Behavior, 30 min)
  → le bot se tait automatiquement dès qu'elle répond manuellement à cette
  conversation précise, pour éviter tout conflit bot/humaine.

La cliente ne voit rien de tout ça : pour elle, c'est toujours l'esthéticienne qui gère.

## Refus explicites (la base peut dire non toute seule)

Dans `base_connaissances.json`, la section `refus` liste ce que l'esthéticienne
ne veut jamais négocier (remise, paiement échelonné, animaux en cabine...) :

```json
"refus": [
  { "sujet": "négociation de prix", "reponse": "Mes tarifs sont fixes, désolée !" }
]
```

Si une demande correspond, le bot décline clairement (dans son propre ton) et ne
lève **pas** d'escalade — c'est une décision déjà prise, pas la peine de déranger
l'esthéticienne pour ça.

## Bon sens vs faits précis

Pour un **fait précis** (prix, horaire, durée), l'IA reste strictement collée au
JSON — jamais d'invention. Pour tout le reste (une situation générale, un cas pas
explicitement prévu), elle utilise son bon sens comme le ferait une vraie
esthéticienne — sauf dès que ça touche à la **santé/au corps** (grossesse,
allergie, peau sensible) : là, toujours escalade, jamais de conseil médical
improvisé, même si la réponse semblait raisonnable.

## Mémoire de conversation

Chaque cliente (`id_abonne`) a son historique récent gardé en mémoire (RAM,
10 derniers messages) — l'IA comprend donc les réponses courtes qui répondent à
une question qu'elle vient de poser (ex: elle répond juste « le premier » après
qu'on ait proposé deux soins). Cette mémoire est perdue si le serveur redémarre :
acceptable pour le volume d'un institut, à revoir avec une base de données si le
projet passe à l'échelle.

## Garde-fou anti-abus

`limite_debit.py` plafonne à 20 messages traités par cliente et par heure. Au-delà,
le bot ignore silencieusement (protège le coût API et évite de noyer
l'esthéticienne de notifications en cas de spam ou de bug).

## Sécurité

- Aucun secret dans le code : tout passe par `.env` (jamais versionné).
- L'endpoint rejette tout appel sans le bon `X-Secret-Webhook`.
- Cas sensibles (réclamation, allergie, remboursement...) : escalade silencieuse,
  sans jamais passer par l'IA. La liste des mots-clés est éditable dans
  `base_connaissances.json` → `regles_escalade`.
- Garde-fou anti-abus (`limite_debit.py`) : 20 messages/heure max par cliente.
- Serveur (VPS) : pare-feu UFW (ports 22/80/443 uniquement), fail2ban (anti
  bruteforce SSH), mises à jour de sécurité automatiques, surveillance uptime.
```
