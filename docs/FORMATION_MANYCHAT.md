# Formation ManyChat

Cours de référence sur ManyChat, orienté par ce que **notre projet** en fait.
Objectif : ne plus jamais chercher « c'est où déjà ? » ni découvrir une limite en
pleine configuration.

**Statut des informations** — trois niveaux, signalés dans le texte :

- ✅ **Vérifié par nous** : testé sur le compte réel ou présent dans notre code.
- 📄 **Documenté** : issu de la documentation officielle ManyChat (sources en fin
  de fichier), pas retesté par nous.
- ⚠️ **À confirmer** : plausible, mais ni testé ni trouvé noir sur blanc.

---

## 1. Le modèle mental

ManyChat n'est pas « un bot ». C'est un moteur qui relie **des déclencheurs** à
**des suites d'étapes**.

```
Automation  =  un ou plusieurs Triggers  →  un enchaînement de Steps
```

- **Automation** : l'unité qu'on crée et qu'on publie. Elle porte un nom
  (« Instagram Default Reply »), un état **Draft / LIVE**, et vit dans l'onglet
  *Automations*.
- **Trigger** : l'événement qui la démarre. Une automation peut en avoir
  plusieurs.
- **Step** : une brique. Les steps s'enchaînent par le connecteur **Then** /
  **Next Step**. Un step peut mener à plusieurs suites (Condition, Randomizer).
- **Flow Builder** : le canvas où on assemble tout ça. Le panneau de gauche édite
  le step sélectionné, le canvas de droite montre la structure d'ensemble.

⚠️ **Piège** : le badge `LIVE` en haut de l'écran dit que l'automation est
active, **pas** que tes dernières modifications sont en ligne. Tant que tu n'as
pas publié, c'est la version précédente qui tourne.

---

## 2. Les déclencheurs (Triggers) — côté Instagram

📄 Sauf mention contraire.

| Trigger | Se déclenche quand | À savoir |
|---|---|---|
| **Default Reply** | Un DM arrive et **aucun autre trigger** ne correspond | Le fourre-tout, celui que notre projet utilise. ⚠️ **Deux réglages décisifs**, voir juste en dessous |
| **Keywords** | Le message contient ou égale un mot-clé | Fonctionne sur tous les canaux (Instagram, Messenger, WhatsApp, Telegram, SMS) |
| **Story Reply** | Quelqu'un répond à une story ou y réagit par emoji | **Ne se déclenche pas** sur un *like* de story ni sur un commentaire |
| **Story Mention Reply** | Ton compte est mentionné dans une story | Uniquement depuis un **profil public** |
| **Post & Reel Comments** | Commentaire sous un post ou un reel | Marche si tu es propriétaire du post **ou collaborateur**. Option « Any comment » : se déclenche sans mot-clé — ✅ c'est ce réglage qu'il nous faut |
| **Live Comments** | Commentaire pendant un live | |
| **Ice Breakers / Conversation Starters** | Questions proposées **avant** le premier message | Affichées par Instagram à l'ouverture de la conversation. Piste intéressante, voir §10 |

### ⚠️ Default Reply : le réglage « once per 24 hours »

✅ **Constaté le 2026-09-18, après une heure de débogage.** En ouvrant le nœud du
trigger, deux options :

- **`every time`** — se déclenche à chaque message.
- **`once per 24 hours`** — ne se déclenche **qu'une fois par contact et par
  tranche de 24 h**. C'était la valeur active.

Avec `once per 24 hours`, tout a l'air cassé sans l'être : le message arrive bien
dans l'Inbox, aucune ligne `Automation ... was triggered` n'apparaît, le compteur
de runs reste figé, et le serveur n'est jamais appelé. Le `Test Request` continue
de fonctionner puisqu'il court-circuite le déclencheur — ce qui égare encore plus.

**Pour notre usage, il faut `every time`.** Sinon une cliente n'obtient une réponse
qu'à son premier message de la journée, et toute conversation suivie est morte.

**Second réglage, `Skip story replies`** : activé, le Default Reply ignore les
réponses aux stories et ne prend que les DM. Notre code traite une réponse à story
comme un DM ordinaire ; beaucoup n'étant que des emojis, l'activer évite des
réponses pour rien. À trancher avec la cliente.

✅ **Contrainte majeure sur les commentaires** : le tout premier message envoyé en
réponse à un commentaire est obligatoirement une **Private Reply en texte
statique**. Aucun contenu dynamique possible à cette étape. Notre IA ne peut donc
prendre le relais qu'au message **suivant**.

✅ **Un non-abonné peut recevoir une réponse automatique** — constaté le
2026-09-19 avec un compte n'ayant jamais interagi : son DM n'est pas parti dans
« Demandes » et le bot a répondu seul. Ce paragraphe affirmait le contraire
jusqu'à cette date, sur la foi de la documentation ManyChat.

⚠️ **On ne sait pas encore pourquoi.** Ce n'est pas le menu « Contrôles des
messages » : côté web, Instagram n'y propose que « Qui peut vous envoyer des
invitations par message » (Tout le monde / Vos followers / Personne), qui décide
**qui a le droit d'écrire**, pas où le message atterrit. À creuser dans l'app
mobile, qui expose parfois plus d'options que le web.

➡️ **En pratique** : chez chaque cliente, rejouer le test (écrire depuis un compte
qui n'a jamais interagi) plutôt que de se fier à une explication. Cinq minutes,
et ça vaut mieux qu'une promesse.

🔑 Réglage bien réel celui-là, à vérifier systématiquement : Contrôles des
messages → *Outils connectés* → **« Autoriser l'accès aux messages »**. S'il est
coupé, ManyChat ne reçoit rien du tout, quelle que soit la config du flow.

---

## 3. Les types de pas (le menu « Choose first step »)

C'est le menu qui s'affiche quand on part d'un flow vide.

### Content → Instagram

Le step d'envoi de message. Une ou plusieurs bulles : texte, image, carte, PDF,
boutons, **Quick Replies**. Le réglage **Send: Within messaging window** contrôle
le respect de la fenêtre de 24 h (§8).

C'est le step qui contenait, chez nous, le texte par défaut
`{{instagram_account_name}} typically replies in 1 day`. Il ne doit **pas**
exister dans notre flow.

### AI → AI Step

📄 Confie la conversation à l'IA de ManyChat, avec un **objectif** (« déterminer
le besoin du client ») et un **contexte métier** (infos entreprise, FAQ, ton de
voix).

📄 Jugement des tests indépendants : plus proche d'une reconnaissance de mots-clés
avec réponses pré-écrites que d'une vraie IA conversationnelle — elle ne tient pas
le contexte sur la durée d'une conversation et ne s'alimente pas de tes propres
contenus. Voir §10.

### Logic → Actions

Le step qui **fait** quelque chose sans rien envoyer : poser ou retirer un tag,
écrire dans un champ personnalisé, notifier un admin, lancer un autre flow,
abonner à une séquence, et surtout **External Request** (§4).

C'est là que se trouve ce dont notre projet a besoin.

### Logic → Condition

Aiguille les contacts selon un critère (tag présent, valeur d'un champ, canal…),
avec une branche « oui » et une branche « non ».

### Logic → Randomizer

📄 Répartit aléatoirement les contacts sur jusqu'à **six** variantes, avec des
pourcentages réglables. Fait pour l'A/B testing.

### Logic → Smart Delay

📄 Met l'automation en pause avant l'étape suivante. Deux modes : **Duration**
(minutes / heures / jours) ou **Date**.

---

## 4. External Request — la pièce maîtresse

C'est l'action qui appelle **notre serveur**. Tout notre projet tient à elle.

📄 **Conditions et limites**

- **Plan Pro obligatoire.** Rien en gratuit ni en Essential.
- **HTTPS uniquement.** Pas de `http://`.
- Méthodes GET / POST / PUT / DELETE, headers libres, corps en **JSON**.
- **Response mapping** : on peut extraire des valeurs de la réponse via des
  chemins JSON et les ranger dans des champs personnalisés. **Seul le JSON est
  exploitable**, aucun autre format.
- Onglet **Response** : envoie un appel de test et montre la structure reçue.
  C'est là qu'on lit les chemins JSON à mapper — et le meilleur outil de débogage
  de tout ManyChat.

✅ **Timeout : 10 secondes, en dur, non configurable.** Une demande d'évolution
existe sur leur forum, jamais implémentée. C'est **la** contrainte qui a
déterminé toute notre architecture.

### Notre configuration exacte

- Méthode : `POST`
- URL : `https://automatisations-ia-w.fr/webhook/manychat`
- Header : `X-Secret-Webhook` = la valeur de `SECRET_WEBHOOK` du `.env` serveur
- Body :

```json
{
  "message": "{{last_input_text}}",
  "prenom": "{{first_name}}",
  "id_abonne": "{{user_id}}",
  "canal": "dm"
}
```

**Sur WhatsApp** (code prêt le 2026-11-25, jamais testé en réel) : même External
Request dans l'automatisation WhatsApp, avec une clé en plus, **en dur** :
`"plateforme": "whatsapp"`. Sur Instagram on **ne met pas** cette clé (absente =
Instagram). La plateforme est écrite à la main parce que `{{channel}}` n'est pas
fiable, et parce qu'elle est vitale : `sendContent` exige `content.type` =
`"whatsapp"` pour WhatsApp, sinon ManyChat répond `success` **sans rien livrer**
(source forum + doc du Dynamic Block, non vérifié en réel). Hors fenêtre de 24 h,
`sendContent` renvoie une erreur (code `3011`) : l'alerte Discord l'explique.

- **Response mapping : aucun.** Volontairement.
- **Aucun step après l'External Request.**

### Pourquoi aucun mapping et rien après

Notre serveur répond **vide et immédiatement** (un simple accusé de réception),
puis envoie la vraie réponse lui-même par l'API ManyChat une dizaine de secondes
plus tard. Ça nous sort du couperet des 10 s et nous laisse le temps d'attendre
que la cliente ait fini d'écrire.

Conséquence : tout step placé **après** l'External Request s'exécuterait
immédiatement avec une réponse vide — la cliente recevrait une bulle vide, puis
la vraie réponse. C'est le défaut le plus facile à introduire sans s'en rendre
compte.

### Le champ « Contact for testing »

✅ Il ne sert **qu'au bouton Test Request**. Le body contient des variables
(`{{first_name}}`, `{{user_id}}`…) qui n'ont de valeur que rapportées à
quelqu'un : ManyChat a donc besoin d'un contact réel pour fabriquer un appel de
test crédible. **Aucun effet en production**, où le contact est simplement celle
qui vient d'écrire. Choisir son compte de test ne fige rien.

⚠️ Mais le test n'est pas à blanc : notre serveur recevra l'appel et enverra un
vrai DM à ce contact une dizaine de secondes plus tard.

⚠️ **Insérer les variables avec le bouton `{ }`** du champ, jamais en les tapant.
ManyChat a ses propres noms internes ; un nom inventé arrive vide côté serveur,
sans la moindre erreur.

---

## 5. Les variables

Deux familles :

- **System Fields** : fournis par ManyChat. `{{first_name}}`, `{{last_name}}`,
  `{{user_id}}`, `{{last_input_text}}`, `{{instagram_account_name}}`…
- **Custom User Fields** : créés à la main dans *Settings → Fields*. C'est là
  qu'atterrissent les valeurs d'un response mapping. Notre projet n'en utilise
  aucun — notre mémoire de conversation vit dans notre SQLite, pas chez ManyChat.

---

## 6. Tags et reprise humaine

✅ Vérifié chez nous.

- Un **tag** est une étiquette posée sur un contact — `a_traiter_humain` chez
  nous. **L'API ne crée pas un tag qui n'existe pas** : il faut le créer d'abord
  dans *Settings → Tags*, sinon la pose échoue et l'esthéticienne n'est jamais
  prévenue.
- Le trigger **« Tag is applied »** permet de réagir à la pose d'un tag. Notre
  règle : *Notify Assignees* → *Mark as Open* → **Remove Tag**. Le retrait est
  indispensable, sinon le tag ne se repose pas la fois suivante.
- **Pause des automatisations quand un humain répond** : *Settings → Inbox
  Behavior*, 30 minutes par défaut, réglable. ✅ **Par conversation**, pas
  globale. ⚠️ Et **seulement si elle répond depuis ManyChat** : une réponse
  envoyée depuis l'appli Instagram n'est pas détectée.
### ⚠️ La pause automatique — le piège le plus coûteux en temps

✅ **Constaté en conditions réelles le 2026-09-18.** Dès qu'un humain écrit un
message dans une conversation **depuis ManyChat** — même un simple « merci » —
ManyChat met les automatisations en pause **sur cette conversation**, pour la
durée réglée dans *Settings → Inbox Behavior*. La conversation affiche alors :

> `<Nom> has paused automated replies in this conversation temporarily`

Pendant cette pause, les messages de la cliente **ne déclenchent plus rien** : pas
de ligne `Automation ... was triggered`, aucun appel à notre serveur, aucune trace
dans nos logs. Vu de l'extérieur, ça ressemble à une panne totale.

La reprise est **manuelle et par conversation** (`Automations have been resumed
by …`), ou automatique à l'expiration du délai.

**Conséquence produit, à expliquer à la cliente** : chaque fois qu'elle répond
elle-même depuis ManyChat, le bot se tait sur cette conversation pour la durée
configurée (24 h chez nous, aligné sur `DUREE_VERROU_HEURES`). C'est voulu — il ne
voit jamais ses messages à elle et pourrait la contredire — mais sans
l'explication, elle croira à une panne.

**Conséquence en test** : clore ou reprendre la conversation entre deux séries,
sinon on cherche un bug qui n'existe pas.

### Comment la notification arrive vraiment

✅ Lu dans l'interface. L'action *Notify Assignees* propose deux canaux,
**Messenger** et **Email** — et **le bouton Email pilote aussi les notifications
push du téléphone** (application mobile ManyChat requise, réglage fin dans
*Settings → Notification*).

C'est le canal qui compte pour l'esthéticienne : une push sur son téléphone vaut
infiniment mieux qu'un mail ou un Messenger qu'elle n'ouvre jamais. Une escalade
non vue est une réclamation qui pourrit.

✅ **`Send to: Whole team`** envoie à tous les membres du compte, pas seulement à
la personne assignée à la conversation. À préférer : une conversation
« Unassigned » ne fait alors perdre la notification à personne.

**Pour la mise en production chez la cliente** : elle doit être membre de
l'équipe ManyChat, avoir installé l'application mobile, et avoir les
notifications activées — dans ManyChat **et** au niveau du système du téléphone.

✅ **Et surtout, le tri des notifications** (constaté le 2026-09-18 : sans ça, on
reçoit une push par message reçu, ce qui vide le produit de son intérêt). Dans
l'application mobile, écran *Notifications* :

- **NEW MESSAGE → « Assigned to me » et « Unassigned » : OFF.** C'est le spam.
- **ACTIONS → « Notify admins » : ON.** C'est l'action *Notify Assignees* de notre
  flow d'escalade — la seule notification qui doit passer.
- INSIGHTS : au choix, c'est du bruit ManyChat.

⚠️ Couper les notifications « en bloc » supprime aussi l'alerte d'escalade : plus
personne n'est prévenu qu'une cliente signale une réaction allergique. Toujours
vérifier dans les deux sens (message banal = silence, mot-clé sensible = alerte).

- ✅ **Il n'existe aucun trigger « l'admin a répondu ».** Notre backend ne peut pas
  savoir qu'elle a repris la main. C'est la raison d'être de notre verrou de 24 h
  côté serveur.

---

## 7. L'API ManyChat

✅ Tout ce qui suit est vérifié dans notre code (`app/envoi_manychat.py`) et testé
avec un vrai token.

- Base : `https://api.manychat.com/fb`
- Authentification : header `Authorization: Bearer <token>`
- Token : *Settings → API*. **Plan Pro requis.**

| Endpoint | Usage chez nous |
|---|---|
| `sending/sendContent` | Envoie la réponse à la cliente. `subscriber_id` **doit être un entier**, alors que ManyChat nous le transmet en texte |
| `subscriber/addTagByName` | Pose le tag d'escalade |
| `page/getInfo` | Vérifie que le token est valide et que le compte est Pro (`is_pro: true`) |

⚠️ **Piège de lecture du résultat** : ManyChat renvoie volontiers `HTTP 200` avec
un corps `{"status": "error"}`. Il faut vérifier **le code HTTP et le champ
`status`** — notre code le fait.

📄 Des limites de débit existent par endpoint (les endpoints d'envoi sont plus
serrés que ceux de lecture), sans chiffre public stable. Sans objet à notre
échelle : quelques dizaines de messages par jour.

✅ **Facturation** : les appels API ne coûtent rien en plus. ManyChat facture au
**contact actif**, pas à la requête.

---

## 8. Les règles qui viennent de Meta, pas de ManyChat

Distinction importante : **changer de plan ne lève jamais une règle Meta.**

- **Fenêtre de 24 h** : on peut répondre librement dans les 24 h suivant le
  dernier message du contact. Au-delà, il faut une catégorie de message
  approuvée. C'est le sens du réglage *Within messaging window*.
- **200 DM automatisés par heure** (référence projet). Très au-dessus de nos
  besoins.
- **Demandes de message** : voir §2.

---

## 9. Plans et limites

| Plan | Ce que ça change |
|---|---|
| **Free** | 25 contacts actifs/mois, 4 automatisations, **Dev Tools indisponibles** |
| **Essential** (~14 $) | Pas d'API, pas d'External Request → **disqualifié pour nous** |
| **Pro** (~29-39 $) | API, External Request, Dynamic Content. **Notre minimum** |

⚠️ **Le trial Pro s'éteint sans prévenir.** C'est l'explication la plus probable
de nos deux mois à zéro run : l'External Request cesse de fonctionner, ManyChat ne
signale rien, et rien ne remonte côté serveur puisqu'il n'est plus appelé du tout.
**À surveiller activement sur le compte de test.**

---

## 10. Ce que ça change pour notre projet

Les fonctions de ManyChat qu'on pourrait exploiter, et le verdict.

### AI Step — non

Elle remplacerait notre backend… en perdant tout ce qui fait la valeur : base de
connaissances versionnée, logique d'escalade, verrou de 24 h, texte de
transparence IA, mémoire sur 40 messages, alertes Discord, et maîtrise du modèle
(Sonnet 5). 📄 Elle ne tient d'ailleurs pas le contexte sur la longueur d'une
conversation. **Notre architecture reste justifiée.**

### Smart Delay pour regrouper les messages fragmentés — non

Tentant : « Bonjour » puis la vraie question, un délai, et on répond une fois.
Mais **chaque message entrant démarre sa propre exécution du flow** : deux
messages = deux appels à notre serveur, chacun avec son délai. Le regroupement ne
peut se faire que là où on peut dédupliquer, c'est-à-dire **chez nous**. C'est
exactement ce que fait notre fenêtre de 10 s. ⚠️ À confirmer par un test si on
voulait vraiment trancher.

### Condition sur le tag pour court-circuiter le verrou — marginal

On pourrait, avec une Condition, ne pas appeler le serveur du tout quand la
conversation est verrouillée, et économiser des appels Claude. Mais notre verrou
vit dans SQLite et le tag est retiré par la règle de notification : les deux ne
seraient pas synchronisés. **Complexité ajoutée pour un gain négligeable.**

### Ice Breakers — à creuser 👍

Des questions proposées **avant** que la cliente écrive (« Vos horaires ? »,
« Prendre rendez-vous »). Ça oriente la conversation vers des cas qu'on traite
bien, réduit les messages hors-cadre, et ne coûte aucun appel Claude. **La piste
la plus intéressante de cette liste** pour une V2.

### Keywords en amont du Default Reply — à évaluer

Un mot-clé « horaires » pourrait répondre sans passer par l'IA. Gain : quelques
centimes. Risque : une réponse figée là où l'IA sait nuancer, et deux endroits où
la vérité métier est écrite. **À ne faire que si le coût devient un sujet** — il
ne l'est pas (≈ 4 $/mois).

---

## Sources

- [Dev Tools: External request](https://help.manychat.com/hc/en-us/articles/14281285374364-Dev-Tools-External-request)
- [Dev Tools: Basics](https://help.manychat.com/hc/en-us/articles/14281252007580-Dev-Tools-Basics)
- [How to build a Manychat automation](https://help.manychat.com/hc/en-us/articles/14281166306332-How-to-build-a-Manychat-automation)
- [Smart Delay](https://help.manychat.com/hc/en-us/articles/14281197046812-Smart-Delay)
- [How to set custom rules with Triggers, Conditions, and Actions](https://help.manychat.com/hc/en-us/articles/14281170185628-How-to-set-custom-rules-with-Triggers-Conditions-and-Actions)
- [Manychat AI Step](https://help.manychat.com/hc/en-us/articles/14281187288860-Manychat-AI-Step)
- [Default Reply in Manychat](https://help.manychat.com/hc/en-us/articles/14281159586588-Default-Reply-in-Manychat)
- [Instagram Story Reply Trigger](https://help.manychat.com/hc/en-us/articles/13556930006428-Instagram-Story-Reply-Trigger)
- [Instagram Story Mention Reply trigger](https://help.manychat.com/hc/en-us/articles/14281309502108-Instagram-Story-Mention-Reply-trigger)
- [Instagram Post and Reel Comments trigger](https://help.manychat.com/hc/en-us/articles/14281316989724-Instagram-Post-and-Reel-Comments-trigger)
- [How to use Keywords Trigger](https://help.manychat.com/hc/en-us/articles/14281211785884-How-to-use-Keywords-Trigger-in-Manychat)
- [ManyChat API & Integration Limits (KlyoChat)](https://klyochat.com/blog/manychat-api-limits)
- [Honest Manychat Review (Chatimize)](https://chatimize.com/reviews/manychat/)
