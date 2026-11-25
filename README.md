# Automatisation Instagram — Institut d'esthétique

Bot qui répond automatiquement aux DM Instagram (horaires, tarifs, prestations,
prise de contact) grâce à l'IA Claude, branché sur Instagram via ManyChat.

```
Instagram (DM) → ManyChat → notre backend (ce projet) → Claude → réponse → ManyChat → Instagram
```

## Structure

```
├── base_connaissances.json     Contenu métier (à remplir) : horaires, tarifs, FAQ, ton
├── docs/                       Toute la documentation (voir plus bas)
├── site/                       La page commerciale publiée sur presentation.<DOMAIN>
├── .env.example                Modèle des secrets à copier en .env
├── requirements.txt
├── app/
│   ├── main.py                 Point d'entrée : le serveur + tout le flux
│   ├── connaissances.py        Charge base_connaissances.json
│   ├── reception.py            Normalise le message reçu de ManyChat
│   ├── regroupement.py         Attend qu'une cliente ait fini d'écrire avant de répondre
│   ├── generation_ia.py        Construit le prompt + appelle Claude
│   ├── escalade.py             Détecte les mots-clés sensibles (escalade silencieuse)
│   ├── verrou_escalade.py      Rend le bot muet 24 h sur une conversation escaladée
│   ├── memoire.py              Historique de conversation par cliente (multi-tours)
│   ├── limite_debit.py         Garde-fou anti-abus (max messages/heure/cliente)
│   ├── reponse.py              Met un message au format ManyChat
│   ├── envoi_manychat.py       Envoie la réponse et le tag d'escalade via l'API ManyChat
│   └── alerte_discord.py       Prévient sur Discord quand quelque chose échoue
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

- `GET http://localhost:8000/` → `{"statut": "ok", "en_attente": 0}` : le serveur
  tourne, et le nombre de clientes dont les messages attendent une réponse.
  **Avant chaque déploiement, vérifier que `en_attente` vaut 0** : un redémarrage
  fait perdre les messages en cours de regroupement.
- `POST http://localhost:8000/webhook/manychat` → l'endpoint appelé par ManyChat

Pour que ManyChat (dans le cloud) atteigne ta machine en dev, expose le port
avec un tunnel type **ngrok** (`ngrok http 8000`) et utilise l'URL fournie.

## Configuration côté ManyChat

**Prérequis : un plan ManyChat Pro.** L'External Request et l'API n'existent pas
en dessous.

1. **Token API** : Settings → API → générer un token, à mettre dans `TOKEN_MANYCHAT`
   du `.env`. C'est par l'API que partent les réponses et le tag d'escalade.
2. **Créer le tag `a_traiter_humain`** (Contacts → Tags). Il doit exister avant la
   première escalade, sinon l'API refuse de le poser.
3. **Le flow de réponse** : dans le flow ManyChat (Default Reply), ajoute une action
   **External Request** (Dynamic Block) :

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

**WhatsApp** (code prêt, pas encore testé en réel) : même External Request dans
l'automatisation WhatsApp, avec en plus `"plateforme": "whatsapp"` ; à ne pas mettre
côté Instagram (absente = Instagram). Détails dans `docs/DEPLOIEMENT.md`.

ManyChat envoie le message de la cliente et reçoit en retour une réponse **vide** :
c'est normal. Le serveur répond plus tard, via l'API (voir « Envoi asynchrone »).

### Vérifier que tout est bon côté ManyChat

Avant de déployer, un script teste la configuration maillon par maillon et
s'arrête au premier problème :

```powershell
python -m scripts.verifier_manychat                      # lecture seule
python -m scripts.verifier_manychat <subscriber_id>      # + vérifie l'identifiant
python -m scripts.verifier_manychat <subscriber_id> --envoyer   # + vrai message de test
```

Il contrôle dans l'ordre : le token est présent, ManyChat l'accepte (donc le plan
Pro est actif), le tag `a_traiter_humain` existe, l'identifiant d'abonné est
valide — et avec `--envoyer`, il envoie vraiment un message et pose le tag. C'est
le seul test qui prouve la chaîne complète.

Le `subscriber_id` se trouve dans ManyChat : Audience → le contact → Subscriber ID.

### Commentaires sous les posts / reels

**Pas branché pour l'instant** (à décider avec la cliente). Deux contraintes à
connaître avant de l'activer :

- Le tout premier message envoyé après un commentaire est obligatoirement un
  message privé en texte fixe, écrit dans ManyChat. L'IA ne peut prendre le relais
  qu'au message suivant.
- Les réponses du serveur partent toujours en **message privé** (API `sendContent`),
  jamais en réponse publique sous le post. Les consignes « commentaire public » de
  `generation_ia.py` datent d'avant et seront à revoir si on active ce canal.

## Déployer et mettre à jour le serveur

La procédure complète — connexion au VPS, variables du `.env`, `git pull`,
configuration ManyChat, premier test et pannes courantes — est dans
**[docs/DEPLOIEMENT.md](docs/DEPLOIEMENT.md)**, étape par étape.

Le résumé, quand on connaît déjà la manœuvre :

```bash
curl -s https://<ton-domaine>/      # "en_attente" doit valoir 0 avant de redémarrer
git pull
docker compose build
docker compose up -d
docker compose logs -f bot
```

## Envoi asynchrone et regroupement des messages

ManyChat coupe l'External Request au bout de **10 secondes** (non configurable).
Le serveur ne répond donc pas dans la foulée :

1. Il accuse réception tout de suite, avec une réponse vide.
2. Il attend `DELAI_REGROUPEMENT_SECONDES` (10 s par défaut) que la cliente ait
   fini d'écrire. Si elle envoie « Bonjour » puis sa vraie question, les deux
   messages sont réunis et le bot répond **une seule fois**, à l'ensemble.
3. Il appelle Claude, puis envoie la réponse via l'API ManyChat.

Si un envoi échoue, rien ne le signale côté ManyChat : la cliente ne reçoit
simplement rien. D'où l'alerte Discord (`WEBHOOK_DISCORD`), déclenchée aussi quand
l'appel à Claude échoue.

⚠️ **Le serveur doit tourner avec un seul processus** (pas de `--workers`, un seul
réplica) : le regroupement, la mémoire et le verrou vivent en RAM.

## Choix du modèle

Par défaut : `claude-sonnet-5` — fin sur le ton et le jugement d'escalade, pour
environ 2 $/mois à 300 messages. Avec l'envoi asynchrone, la vitesse de réponse
n'est plus une contrainte forte. Pour moins cher mais moins nuancé :
`claude-haiku-4-5`, en changeant `MODELE_CLAUDE` dans le `.env`.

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
  lève le même drapeau `escalade`. Ce message ne pose **jamais** de question :
  le bot ne lirait pas la réponse, puisque la conversation se verrouille.
- **Demande de rendez-vous** : le bot recueille d'abord **la prestation et le
  créneau** (« Le soin hydratant ou l'anti-âge ? Quel jour vous arrange ? »), sans
  escalader. Il n'escalade qu'une fois les deux obtenus, pour que l'esthéticienne
  reçoive **une seule notification, complète**. Si la cliente dit qu'elle est
  flexible, le créneau compte comme donné.

Dans les deux cas :

- le serveur **verrouille la conversation pendant 24 h** (`DUREE_VERROU_HEURES`) :
  le bot ne répond plus du tout à cette cliente, quoi qu'elle écrive ensuite. Il ne
  risque pas d'enchaîner sur les tarifs en pleine réclamation ;
- le serveur pose le tag **`a_traiter_humain`** via l'API ManyChat. Côté ManyChat,
  une règle séparée (déclencheur *Tag is applied to a contact*) branche dessus :
- **Notify Assignees** → l'esthéticienne est prévenue (notif appli / email),
- **Mark conversation as Open**,
- **Remove Tag** (juste après) → le tag se retire tout seul, prêt à se
  redéclencher la prochaine fois — sinon la notif ne repart plus jamais pour
  cette même cliente.
- **Pause automations during conversations** (Settings → Inbox Behavior, 30 min)
  → le bot se tait automatiquement dès qu'elle répond manuellement à cette
  conversation précise, pour éviter tout conflit bot/humaine.
  ⚠️ **Uniquement si elle répond depuis l'application ManyChat.** Une réponse
  envoyée depuis l'appli Instagram n'est pas détectée par ManyChat.

La cliente ne voit rien de ce mécanisme : elle sait qu'elle parle à l'assistante
virtuelle, qui lui dit simplement qu'elle transmet à l'esthéticienne.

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

## Prestation absente de la fiche (`prestations_liste_complete`)

Quand une cliente demande une prestation qui n'est pas dans `prestations`, le bot
ne doit pas décider seul qu'elle n'existe pas : il renverrait une cliente sans que
personne ne le sache. Un seul booléen règle le comportement :

```json
"prestations_liste_complete": false
```

- `false` (valeur par défaut) : la liste est partielle. Le bot répond qu'il
  vérifie auprès de l'esthéticienne et escalade. Prudent — mais chaque question
  inconnue déclenche aussi le verrou de 24 h.
- `true` : la liste fait foi. Le bot répond lui-même « ce n'est pas proposé »,
  sans escalade. À n'activer que si `prestations` couvre vraiment tout, variantes
  comprises (demi-jambes *et* jambes entières, etc.).

Dans les deux cas, **la FAQ prime**. Pour les prestations qu'on lui demande
souvent et qu'elle ne fait pas (extensions de cils, maquillage permanent...), une
entrée de FAQ donne un « non » net sans déranger personne. C'est ça qu'il faut
remplir en priorité : lister *tout* ce que l'institut ne fait pas est impossible.

## Bon sens vs faits précis

Pour un **fait précis** (prix, horaire, durée), l'IA reste strictement collée au
JSON — jamais d'invention. Pour tout le reste (une situation générale, un cas pas
explicitement prévu), elle utilise son bon sens comme le ferait une vraie
esthéticienne — sauf dès que ça touche à la **santé/au corps** (grossesse,
allergie, peau sensible) : là, toujours escalade, jamais de conseil médical
improvisé, même si la réponse semblait raisonnable.

## Mémoire de conversation

Chaque cliente (`id_abonne`) a son historique récent gardé en mémoire (RAM,
40 derniers messages, soit 20 allers-retours) — l'IA comprend donc les réponses courtes qui répondent à
une question qu'elle vient de poser (ex: elle répond juste « le premier » après
qu'on ait proposé deux soins). Cette mémoire est perdue si le serveur redémarre :
acceptable pour le volume d'un institut, à revoir avec une base de données si le
projet passe à l'échelle.

**Le bot ne voit jamais ce que l'esthéticienne écrit** : ManyChat ne transmet que
les messages de la cliente, et son API ne permet pas de lire une conversation.
Pour compenser, la mémoire garde aussi les messages de la cliente **auxquels le
bot n'a pas répondu** (sujet sensible, conversation verrouillée), marqués
`[pris en charge hors de ce fil]`. Quand le verrou se lève, le bot devine où en est
la conversation à partir des réactions de la cliente. Le prompt lui interdit d'en
déduire quoi que ce soit d'affirmatif : s'il faut savoir ce qui a été convenu
(confirmer un rendez-vous, suite d'une réclamation), il escalade à nouveau.

## Journal des échanges (relecture)

Chaque échange est noté dans la base (`journal_echanges.py`) et posté sur un salon
Discord privé (`WEBHOOK_DISCORD_JOURNAL`), pour que l'esthéticienne relise les
réponses après coup. `scripts/exporter_conversations.py` en fait un document HTML
(voir `docs/DEPLOIEMENT.md`). Purge en base après `DUREE_CONSERVATION_JOURS` ; pas
de purge côté Discord.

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
- Alerte Discord dès qu'un envoi à ManyChat ou un appel à Claude échoue.
- Logs Docker limités à 3 fichiers de 10 Mo, pour ne pas saturer le disque.
- Serveur (VPS) : pare-feu UFW (ports 22/80/443 uniquement), fail2ban (anti
  bruteforce SSH), mises à jour de sécurité automatiques, surveillance uptime.
```
