# Plan — étendre le bot à WhatsApp Business

Rédigé le 2026-11-20, à partir d'une recherche sur les pages officielles Meta et
ManyChat. Beaucoup de points ne sont **pas confirmés** : ils sont marqués ⚠️ et
c'est justement ce que la phase 1 doit trancher avant d'écrire du code.

## Ce qu'on sait (vérifié sur les pages Meta le 2026-11-20)

- **On ne branche pas un bot sur l'appli WhatsApp Business seule.** Il faut
  passer par l'API (Cloud API de Meta).
- **Deux façons de faire passer son numéro à l'API** :
  - *Migration directe* : on supprime le compte de l'appli, **l'historique est
    perdu**, et le numéro ne revient plus sur l'appli. À éviter.
  - *Coexistence* (via un partenaire type ManyChat ou un BSP) : l'appli et
    l'API tournent sur le même numéro, l'historique est conservé. ⚠️ Conditions
    précises (version d'appli, etc.) données par des sources tierces seulement.
- **Fenêtre de 24 h** : hors de cette fenêtre (ouverte par chaque message de la
  cliente), seul un message modèle (template) est accepté. Dans la fenêtre, le
  bot répond librement.
- **Tarif Meta** : les messages de service sont **facturés depuis le 2026-10-01**
  au-delà de **1 000 par mois et par numéro**. À ~300 messages/mois : 0 €.
- **Vocaux et images** : le webhook donne un identifiant et une URL (valable
  5 min, identifiant téléchargeable 7 jours). **Pas de transcription.**
- **Voir les réponses de l'esthéticienne** : en coexistence, Meta envoie le
  webhook `smb_message_echoes`. C'est un vrai avantage sur Instagram + ManyChat,
  où le bot ne voit jamais ce qu'elle écrit.
- **Politique Meta** : l'automatisation est autorisée dans la fenêtre de 24 h
  si un chemin vers un humain existe — c'est notre escalade. ⚠️ Meta a interdit
  les chatbots IA *généralistes* sur l'API (effet 2026-01-15, d'après la presse) ;
  un bot de service client n'est pas visé, mais **le texte officiel n'a pas été lu**.

## Ce qui reste inconnu (⚠️ à trancher en phase 1)

1. **Surcoût WhatsApp dans ManyChat** par-dessus le Pro (une source parle d'un
   « extra charge » sans montant).
2. **`sendContent` fonctionne-t-il sur WhatsApp** pour répondre dans la fenêtre ?
   (Des modérateurs disent qu'il faut `sendFlow` + template pour *initier*, rien
   de clair pour *répondre*.) **Piste du 2026-11-25 (forum + doc du Dynamic Block,
   non vérifié en réel)** : oui, à condition de mettre `content.type = "whatsapp"` ;
   sans lui, `success` sans livraison (c'est ce qu'ont vu les forums). Hors fenêtre :
   erreur `3011`. Le code en tient compte.
3. **Le délai de 10 s d'External Request** est-il le même sur WhatsApp ?
4. **Tag (`addTagByName`) et pause** : mêmes comportements que sur Instagram ?
5. **Ce que ManyChat transmet pour un vocal ou une image.**
6. **La cliente peut-elle continuer à utiliser son appli WhatsApp Business** une
   fois branchée via ManyChat (coexistence), et son historique est-il conservé ?
7. Texte officiel de la politique Meta sur les bots IA.
8. **Existe-t-il un déclencheur « tout message » sur WhatsApp ?** (l'équivalent du
   Default Reply d'Instagram, sans lequel notre bot ne reçoit pas tous les
   messages). Le blog ManyChat du 2026-08-18 ne cite que trois déclencheurs : mots-clés,
   Conversation Starters, reconnaissance d'intention par IA. Pas de « tout message »
   mentionné — point bloquant potentiel.
   ✅ **Levé en grande partie (2026-11-20)** : un autre article ManyChat (publié en
   2023, mis à jour en 2024 — l'interface a pu changer) décrit **Réglages →
   WhatsApp → Default Reply**, avec le déclencheur « quand l'utilisateur envoie un
   message » et deux modes : **« messages non reconnus »** ou **« une fois toutes
   les 24 h »**. Il faut le mode « non reconnus » (le piège « once per 24 hours »
   d'Instagram existe donc aussi ici). À confirmer dans l'onglet : le mode « non
   reconnus » se déclenche-t-il à chaque message, et l'étape External Request
   est-elle disponible dans ce flow ?

**Blog ManyChat « WhatsApp chatbot for customer support » (2026-08-18, article
marketing, collé le 2026-11-20)** : pas de Quick Automations sur WhatsApp, tout se
construit dans le Flow Builder ; reprise en main humaine via Live Chat et l'action
« Assign conversation » ; messages proactifs soumis aux règles Meta (consentement,
modèles). Ne dit **rien** de l'API, de l'External Request, des tarifs ni des vocaux.

**Blog ManyChat « WhatsApp Business API: Everything You Need to Know » (2026-06-19,
marketing, collé le 2026-11-20)** — à lire avec méfiance, il contredit des sources
plus fiables :
- Dit que **WhatsApp est inclus dans les plans** (Essential dès 15 $, Pro 39 $),
  sans surcoût cité → *va dans le sens* d'un coût WhatsApp nul au-dessus du Pro,
  mais un article marketing ne vaut pas une page de tarifs. Surcoût : toujours non
  confirmé.
- Dit que les conversations de service sont **gratuites** et que Meta facture « par
  conversation » : **périmé** (Meta facture par message, et les messages de service
  sont payants au-delà de 1 000/mois depuis le 2026-10-01).
- Dit qu'il faut un Business Manager **vérifié** et un numéro vierge : **contredit**
  l'article d'aide d'octobre 2026 (vérification non obligatoire, coexistence
  possible). C'est l'article d'aide qui fait foi.
- Rappelle deux règles utiles : pas de message hors fenêtre de 24 h sans modèle, et
  **toujours une sortie vers un humain** (déjà notre escalade).
- Toujours rien sur l'External Request ni l'envoi par API.

## Plan

### Phase 0 — Questions à la cliente (aucun code)
- Quel numéro, et l'utilise-t-elle tous les jours dans l'appli ? Veut-elle
  continuer à y répondre elle-même ?
- A-t-elle un SIRET et accès à son Meta Business Manager (vérification d'entreprise
  probablement requise) ?
- Quel est son volume de messages WhatsApp par mois ? Beaucoup de vocaux ?

### Phase 1 — Vérifier sur un numéro de test (≈ une demi-journée, pas de code applicatif)
Sur le compte ManyChat Pro existant, avec un **numéro de test, jamais le sien** :
- Connecter WhatsApp à ManyChat, noter le **surcoût réel** (point 1).
- Réutiliser `scripts/verifier_manychat.py` (ou une variante) pour tester les
  points 2 à 5 : envoi dans la fenêtre, délai, tag/pause, contenu d'un vocal.
- Lire le texte officiel de la politique Meta (point 7).
- **Livrable** : section « WhatsApp » dans `Contraintes techniques établies`
  avec ce qui est vérifié, et la décision ci-dessous.

**Article officiel ManyChat « transférer son numéro WhatsApp » (mis à jour le
2026-10-29, collé par Wassim le 2026-11-20)** — lu en entier, ça remplace les
extraits :
- **Plans payants seulement** (pas le gratuit). Pas de montant de surcoût cité.
- **La vérification d'entreprise n'est PAS obligatoire pour connecter**, mais
  sans elle l'envoi est limité à **250 conversations par mois** (⚠️ chiffre de l'article ManyChat, **contredit** par Meta : voir « Contraintes WhatsApp » du suivi, 2026-11-25) au lieu de
  2 000+. Recommandée. Aucun SIRET exigé pour la simple connexion.
- Il faut un **Meta Business Manager** où l'on est **admin**. Si on est agence,
  **utiliser le compte de la cliente, pas celui de l'agence**, sinon WhatsApp peut
  rejeter la demande. À retenir pour la mise en service : c'est SON Business Manager.
- Le compte WhatsApp Business doit être « Approved », sans moyen de paiement
  attaché (la ligne de crédit passe à ManyChat Inc., devise USD). **Si un autre
  moyen de paiement est attaché, les modèles ne partent pas.**
- **Deux voies pour un numéro existant** : connexion standard, ou **coexistence**
  (« Connect a WhatsApp Business App ») — officiellement proposée par ManyChat
  dans Réglages → WhatsApp → Connect → Existing Number → Connect Through Meta.
- Il existe aussi l'option **« obtenir un nouveau numéro via ManyChat »** (article
  « Choosing the Best Method » à lire) : peut-être un numéro de test sans SIM. Non
  détaillé ici, coût non connu.
- **Toujours muet** sur : historique conservé ou non, `sendContent`, External
  Request, délai de 10 s, tag, pause, surcoût.

**Numéro de test (recherche du 2026-11-20)** : une **SIM prépayée neuve**, jamais
utilisée sur WhatsApp ni WhatsApp Business, qui reçoit SMS et appels. Éviter VoIP
et fixe (Meta déconseille le SMS dessus). Ne pas compter sur le numéro de test
gratuit de Meta : rien ne prouve que ManyChat l'accepte. Prévoir un **second
téléphone** pour jouer la cliente. Étapes : (1) acheter la SIM et vérifier qu'elle
reçoit un SMS, sans l'enregistrer sur WhatsApp ; (2) regarder l'état du Business
Manager de Wassim (Security Center) ; (3) dans ManyChat, ajouter WhatsApp en
**connexion standard**, pas en coexistence ; (4) attendre l'approbation du nom
d'affichage (jusqu'à 24 h) ; (5) écrire depuis le second téléphone et tester
`sendContent`, la livraison réelle, tag, pause, délai, vocal. ⚠️ Les pages d'aide
ManyChat renvoient 403 : leurs points viennent d'extraits et de forums, à relire
depuis le compte. Vérification d'entreprise et SIRET pour un simple test : non
confirmé.

### Décision (2026-11-20) : ManyChat par défaut
Wassim a tranché : elle paie déjà ManyChat Pro pour Instagram, donc WhatsApp passe
par ManyChat. Le chemin BSP n'est qu'une **porte de sortie** si la phase 1 révèle
un blocage. Ce que la phase 1 doit encore prouver pour confirmer :

### Bascule vers le BSP seulement si la phase 1 montre un blocage

| Si… | Alors |
|---|---|
| `sendContent` marche dans la fenêtre, le surcoût est acceptable, la cliente n'a pas besoin de garder l'appli | **Chemin ManyChat** : un seul outil, une seule boîte, le code change peu |
| `sendContent` ne marche pas, ou elle veut garder l'appli et voir l'historique, ou on veut que le bot voie ses réponses | **Chemin BSP en coexistence** (≈ 49 €/mois par numéro d'après des sources tierces, ⚠️ non vérifié) : nouveau module d'envoi, webhook Meta direct |

### Phase 2 — Code (seulement après la décision)
Le découpage actuel aide : le reste (Claude, escalade, regroupement, verrou,
mémoire) se réutilise tel quel, car tout est indexé par `id_abonne`.
- **Chemin ManyChat — ✅ code écrit et testé hors ligne le 2026-11-25, NON déployé,
  jamais essayé sur un vrai WhatsApp** :
  - [x] `app/reception.py` : champ `plateforme` lu dans le corps (`"whatsapp"` écrit
    en dur dans l'automatisation WhatsApp ; absent ou inconnu = Instagram).
  - [x] `app/reponse.py` + `app/envoi_manychat.py` : `content.type` = la plateforme
    (`"whatsapp"` obligatoire, sinon `success` sans livraison).
  - [x] `app/main.py` : accusé de réception vide et envoi final à la bonne plateforme.
  - [x] `app/generation_ia.py` : seul le nom de la messagerie change dans le prompt
    (« sur WhatsApp », « comme un vrai message WhatsApp ») ; prompt Instagram
    identique au caractère près. Pas de consigne « ton plus court » : les
    consignes validées n'ont pas été touchées, et les réponses réelles sont déjà
    courtes.
  - [x] Erreur `3011` (fenêtre de 24 h fermée) expliquée dans l'alerte Discord.
  - [ ] Essai réel sur un numéro de test (phase 1) : livraison de `sendContent`,
    `{{last_input_text}}` / `{{first_name}}` / `{{user_id}}` sur WhatsApp, tag, pause.
- **Chemin BSP** : un `app/envoi_whatsapp.py` à côté de `envoi_manychat.py`, un
  endpoint de réception du webhook Meta, et un autre moyen de notifier
  l'esthéticienne (le tag ManyChat disparaît).
- **Même instance Docker que son Instagram** (une instance par cliente) : même
  base de connaissances, même `.env`. Une même personne qui écrit sur les deux
  canaux sera deux contacts distincts — acceptable.
- ~~Rien n'est écrit tant que la phase 1 n'est pas faite.~~ Code ManyChat écrit le
  2026-11-25 avant la phase 1, à la demande de Wassim : il ne change rien pour
  Instagram et sert à faire la phase 1 directement avec le vrai bot.

### Phase 3 — Mise en service
- **Transparence IA** : le message de présentation fixe existe déjà ; vérifier
  qu'il part aussi sur WhatsApp.
- **Verrou de 24 h** : cohérent avec la fenêtre de 24 h de WhatsApp. Une fois le
  verrou levé, la fenêtre est souvent fermée : le bot ne pourrait plus répondre
  sans template. À tester.
- **Vocaux** : en V1, le bot dit qu'il ne peut pas les écouter (comme pour
  Instagram). Beaucoup de clientes WhatsApp envoient des vocaux : **à
  surveiller dès la première semaine**. Transcription = brique à part, à chiffrer
  seulement si le besoin se confirme.
- Rejouer `docs/TESTS_VALIDATION.md` sur WhatsApp, puis le shadow mode si elle
  le demande (voir le suivi).

## Coûts (indicatifs)

| Poste | Chemin ManyChat | Chemin BSP |
|---|---|---|
| ManyChat Pro | déjà payé pour Instagram | déjà payé (Instagram) |
| Surcoût WhatsApp | ⚠️ inconnu | — |
| BSP | — | ≈ 49 €/mois ⚠️ non vérifié |
| Frais Meta | 0 € sous 1 000 messages de service/mois | idem |
| Claude | ≈ 1,40 centime/message | idem |

## Risques à ne pas oublier
- **Ne jamais migrer son numéro réel sans coexistence confirmée** : l'historique
  serait perdu, de façon irréversible.
- Une promesse sur WhatsApp ne doit pas être faite à la cliente avant la phase 1.
- Le tarif Meta a changé le 2026-10-01 : le recontrôler avant de chiffrer l'offre.
