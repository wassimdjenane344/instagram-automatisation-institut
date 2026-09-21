# Projet — Automatisation Instagram pour institut d'esthétique

## Contexte

Cliente : esthéticienne indépendante avec sa boutique physique, active sur Instagram.
Objectif : automatiser les réponses aux DM et aux commentaires Instagram grâce à l'IA,
pour qu'elle ne passe plus des heures à répondre manuellement aux mêmes questions
(horaires, tarifs, prestations, prise de rendez-vous).

Ce fichier sert de point d'entrée pour Claude Code. Il explique le concept global,
l'architecture retenue, et une roadmap de développement. **Lis-le avant de commencer
à coder quoi que ce soit.**

---

## Suivi de projet — à faire systématiquement, sans qu'on te le demande

`docs/SUIVI_PROJET.md` est le journal de bord du projet : l'état réel au jour le jour,
les décisions prises avec leur raison, ce qui reste à trancher, et les contraintes
techniques déjà vérifiées. Ce fichier-ci (`CLAUDE.md`) décrit la vision et change
rarement ; `docs/SUIVI_PROJET.md` décrit la réalité et change tout le temps.

**Au début de chaque séance :** lis `docs/SUIVI_PROJET.md` avant toute autre chose.
Il t'évite de reposer des questions déjà tranchées et de re-chercher des
contraintes déjà vérifiées. En cas de contradiction entre ce fichier et l'état
réel du code, c'est le code qui fait foi — et il faut alors corriger le suivi.

**Pendant la séance, mets-le à jour au fil de l'eau :**

- Une décision est prise → la déplacer de « À décider » vers « Décisions prises »,
  avec **la date du jour et la raison**. La raison compte autant que la décision :
  dans trois mois elle permet de juger si le choix tient toujours.
- **Tout changement concret** — code écrit ou modifié, fichier créé ou supprimé,
  configuration ou dépendance changée, déploiement effectué → le refléter
  **immédiatement** dans le suivi : statut mis à jour dans « Chantier en cours »,
  et la ligne correspondante dans le Journal du jour. **Ne jamais terminer un
  changement sans que le suivi le reflète** — c'est ce qui garantit qu'en
  rouvrant le projet dans deux mois, le fichier dit la vérité.
- Une contrainte technique est vérifiée (limite d'une API, comportement d'un
  outil tiers) → l'ajouter aux « Contraintes techniques établies », pour ne
  jamais avoir à la re-chercher.
- Une ligne n'est plus pertinente → **la supprimer**. Le fichier doit rester court
  et lisible d'un coup d'œil, pas s'empiler indéfiniment.

**Quand la séance se termine** — dès que Wassim dit qu'il s'arrête, que la séance
est finie, ou l'équivalent :

1. Écrire l'entrée du jour dans le « Journal » : ce qui a avancé, ce qui a été
   découvert, les points de vigilance.
2. Mettre à jour « État actuel » si la situation a changé.
3. Réécrire la liste « Prochaine séance — à faire ».

**Toujours des dates absolues** (`2026-09-11`), jamais « hier » ou « la semaine
dernière » — le fichier doit rester lisible dans six mois.

---

## Le concept en une phrase

Une cliente écrit en DM ou commente un post → ManyChat capte le message (c'est
un partenaire officiel Meta, donc pas besoin de faire nous-même la demande
d'App Review Instagram) → ManyChat transmet le message à notre backend via
webhook → notre code appelle l'API Claude avec le contexte métier (FAQ, tarifs,
dispos) → la réponse générée repart vers ManyChat → ManyChat l'envoie sur
Instagram.

```
Instagram (DM / commentaire)
        │
        ▼
   ManyChat (partenaire Meta officiel — gère la conformité API Instagram)
        │  webhook sortant
        ▼
   Notre backend (n8n ou script Python/Node)
        │  appelle
        ▼
   Claude API (avec contexte métier : FAQ, tarifs, ton de marque)
        │
        ▼
   Réponse renvoyée à ManyChat → envoyée à la cliente sur Instagram
```

### Pourquoi ManyChat et pas l'API Meta en direct ?

Passer par l'API Graph/Messaging Instagram en direct impose une demande d'App
Review auprès de Meta (lente, parfois refusée) et la gestion des tokens OAuth.
ManyChat a déjà ce statut de partenaire approuvé — on branche notre IA dessus
via webhook, sans porter la charge de conformité Meta nous-mêmes.

Le compte Instagram de la cliente est petit/moyen : le débit de messages ne
sera jamais un problème (la limite Meta est de 200 DM automatisés/heure,
largement au-dessus du besoin réel). Ce qui compte, c'est la **fiabilité** du
pipeline : pas de message perdu, pas de doublon, latence correcte.

---

## Ce que le système doit gérer

1. **FAQ automatique** : horaires, adresse, tarifs, prestations → réponse IA
   directe basée sur une base de connaissances (fichier JSON ou Google Sheet,
   à définir).
2. **Qualification de lead** : identifier ce que veut la cliente (soin visage,
   épilation, rendez-vous...) et orienter la conversation.
3. **Prise de rendez-vous** : proposer des créneaux réels (connexion à un
   agenda — Google Calendar ou outil métier, à définir plus tard).
4. **Escalade humaine** : dès qu'une question sort du cadre prévu
   (réclamation, négociation, cas ambigu), le système doit répondre qu'il
   transmet à l'esthéticienne plutôt que d'improviser. Ne jamais laisser l'IA
   engager commercialement la boutique sur un sujet non cadré.
5. **Commentaires** : réponses automatiques simples aux commentaires sous les
   posts (moins critique que les DM, mais bon pour l'engagement).

---

## Règles de code — à respecter strictement

Ce projet doit rester **lisible par quelqu'un qui n'est pas développeur**
(l'esthéticienne ou moi-même en relisant dans 6 mois). Donc :

- **Pas de sur-ingénierie.** Pas de framework complexe, pas d'abstraction
  inutile. Du code simple, explicite, qui fait ce qu'il dit.
- **Une fonction = une responsabilité claire**, avec un nom qui décrit
  exactement ce qu'elle fait (`recevoir_message_manychat()`,
  `generer_reponse_ia()`, `envoyer_reponse_manychat()`, etc.)
- **Un point d'entrée unique (`main`)** qui orchestre l'appel des fonctions
  dans l'ordre logique, sans logique métier cachée dedans. On doit pouvoir
  lire le `main` du début à la fin et comprendre tout le flux sans avoir à
  aller fouiller ailleurs.
- **Commentaires en français**, courts, seulement là où le "pourquoi" n'est
  pas évident (pas besoin de commenter l'évident).
- **Pas de secrets en dur dans le code** (clé API Claude, token ManyChat) —
  toujours via variables d'environnement (`.env`), avec un `.env.example`
  fourni pour montrer la structure attendue.
- **Gestion d'erreurs simple mais présente** : si l'appel à Claude échoue ou
  si ManyChat renvoie une erreur, il faut un comportement de repli clair
  (ex: message générique "je transmets à l'esthéticienne") plutôt qu'un crash
  silencieux.

---

## Avis technique attendu de Claude Code

Ne te contente pas d'exécuter la roadmap sans réfléchir. Si tu vois un choix
technique discutable, une simplification possible, un risque (sécurité,
fiabilité, coût), ou une meilleure approche que celle proposée ici —
**dis-le clairement avant d'implémenter**, avec le trade-off en une ou deux
phrases. L'objectif est un système fiable et simple à maintenir, pas
d'exécuter betement une spec.

---

## Roadmap

### Étape 1 — Base de connaissances métier
Créer un fichier structuré (JSON simple pour commencer) avec : FAQ, tarifs,
horaires, prestations, ton de voix souhaité pour les réponses. C'est la base
du prompt système envoyé à Claude à chaque appel.

### Étape 2 — Réception des messages ManyChat
Endpoint webhook (ex: petit serveur Flask/FastAPI ou fonction n8n) qui reçoit
les événements ManyChat (nouveau DM, nouveau commentaire) et les normalise
dans un format simple utilisable par le reste du code.

### Étape 3 — Génération de réponse via Claude API
Fonction qui construit le prompt (contexte métier + message de la cliente +
règles d'escalade) et appelle l'API Claude pour générer la réponse.

### Étape 4 — Logique d'escalade
Détection des cas qui doivent partir vers l'humain plutôt que recevoir une
réponse IA (réclamation, question hors-cadre, ambiguïté). À définir : est-ce
que Claude décide lui-même via le prompt, ou une règle simple en amont ?
(→ Claude Code, donne ton avis ici).

### Étape 5 — Envoi de la réponse vers ManyChat
Fonction qui renvoie la réponse générée à ManyChat pour qu'il l'envoie sur
Instagram, en respectant le format attendu par l'API ManyChat.

### Étape 6 — Prise de rendez-vous
Connexion à un agenda réel (à définir avec la cliente : Google Calendar,
Calendly, logiciel métier type Planity/Fresha) pour proposer de vrais
créneaux disponibles dans les réponses.

### Étape 7 — Tests avec de vrais scénarios
Simuler plusieurs types de messages (question tarif, prise de rdv, réclamation,
question hors-sujet) et vérifier le comportement bout en bout avant de
brancher en live sur le compte Instagram réel.

### Étape 8 — Mise en prod progressive
Démarrer en shadow mode si possible (le système génère une réponse mais ne
l'envoie pas automatiquement, l'esthéticienne valide manuellement les premiers
jours) avant de passer en automatique complet.

---

## Ce qui reste à décider (à trancher avant ou pendant le dev)

- n8n (visuel, plus facile à faire relire à la cliente) ou script custom
  Python/Node (plus simple à versionner et débugger pour un dev) ?
- Où vit la base de connaissances : fichier JSON versionné dans le repo, ou
  Google Sheet éditable directement par la cliente sans toucher au code ?
- Quel outil de prise de rendez-vous côté cliente ?

## Pour la suite :

- potentiellement une automatisation de video creer pour les reels instagram a partir de ces anciennes videos pour qu elle n ai plus a le faire elle meme


Module 2 — Jumelle IA (génération vidéo automatisée)

> ⚠️ **ABANDONNÉ le 2026-09-19 en tant que produit.** Tout ce qui suit décrit un
> pipeline automatisé par API qui ne sera pas construit : les tarifs HeyGen Studio
> vérifiés le même jour montrent qu'un abonnement à 29 $/mois couvre 60 reels,
> soit bien plus que le besoin — l'automatisation n'apporterait aucune économie.
> Ce qui la remplace : de l'accompagnement (aider la cliente à créer son avatar et
> ses premières vidéos, inclus dans l'offre principale). Voir « Décisions prises »
> dans `docs/SUIVI_PROJET.md`. La section ci-dessous est conservée pour mémoire.

Concept

Automatiser la création de reels Instagram avec un clone vidéo de l'esthéticienne (via HeyGen Digital Twin), pour qu'elle n'ait plus à filmer ni à opérer HeyGen manuellement. Le seul geste qui lui reste : valider un script avant génération.

Pourquoi l'API et pas l'usage manuel de HeyGen

Le mode manuel (elle utilise l'interface HeyGen elle-même) ne demande aucune valeur ajoutée technique de notre part — n'importe qui peut le faire seul. L'API permet de construire un vrai pipeline automatisé, de bout en bout, qui a une valeur de service facturable.

Le coût API est resté un frein potentiel au départ (certains usages intensifs avec des moteurs premium montent à plusieurs centaines de dollars par mois), mais pour ce projet ce risque ne s'applique pas :

Moteur utilisé : Digital Twin (le moins cher, ~0,0167$/seconde), pas les moteurs premium type Avatar IV/V.
Format : reels courts (15-30 secondes), pas des vidéos d'une minute.
Volume : quelques vidéos par semaine, pas de génération quotidienne en masse.

Résultat : coût API réaliste estimé entre 5 et 15$/mois pour un rythme de 3 à 8 vidéos/semaine. Largement gérable, et ça justifie un vrai pipeline automatisé plutôt qu'un usage manuel.

Architecture
Déclenchement automatique (ex: chaque lundi via n8n)
        │
        ▼
Claude génère un script (basé sur les FAQ du bot Instagram existant,
les tendances/saisonnalité, les prestations à mettre en avant)
        │
        ▼
Validation du script par l'esthéticienne (1 clic — WhatsApp, formulaire,
ou tout canal simple, PAS de copier-coller dans une interface)
        │
        ▼
n8n appelle l'API HeyGen :
  - avatar_id = son Digital Twin (créé une seule fois en amont)
  - script validé
  - voice_id
        │
        ▼
n8n interroge le statut (GET /v3/videos/{video_id}) jusqu'à "completed"
(ou utilise un callback_url pour être notifié automatiquement)
        │
        ▼
Vidéo récupérée et déposée dans un dossier partagé (prête à publier)
        │
        ▼
Publication (manuelle au départ via Meta Business Suite scheduler,
automatisation à évaluer plus tard une fois le processus rodé)
Étape technique préalable : créer le Digital Twin (une seule fois)

Avant tout le reste, il faut créer le clone vidéo de l'esthéticienne :

Héberger une vidéo d'elle (2-5 min) + une vidéo de consentement explicite sur une URL publique (ex: Google Cloud Storage)
Appeler l'API de création de Digital Twin avec ces deux URLs
Attendre la génération (polling du statut), récupérer l'avatar_id
Cet avatar_id est ensuite réutilisé dans tous les appels de génération de vidéo — cette étape ne se refait pas à chaque vidéo.
Garde-fou obligatoire : suivi de budget

Même si le coût est faible, le système DOIT :

Compter les secondes de vidéo générées par mois
Envoyer une alerte (pas juste logger silencieusement) si un seuil configurable est dépassé (ex: 20$/mois)
Ne jamais générer en boucle sans limite en cas de bug — prévoir un plafond dur (nombre max de vidéos/jour) comme filet de sécurité

C'est un argument de service à part entière : le système est piloté avec un contrôle de coût intégré, pas laissé en roue libre.

Point éthique/légal à cadrer avec la cliente
Transparence : envisager de mentionner que le contenu est généré avec un avatar IA (légende ou à l'oral) — protège la confiance avec sa clientèle et anticipe des réglementations qui se durcissent sur le sujet.
Consentement HeyGen : la vérification d'identité peut devoir être refaite si son apparence change beaucoup (coiffure, etc.).
Roadmap du module
Créer le Digital Twin (script API dédié, exécuté une fois).
Fonction de génération de script (Claude + contexte métier, idéalement en réutilisant la base de connaissances du Module 1).
Canal de validation du script par la cliente (WhatsApp/formulaire — à définir).
Fonction d'appel HeyGen (génération + polling du statut).
Fonction de récupération/dépôt de la vidéo générée.
Compteur de budget + système d'alerte.
Tests avec plusieurs scripts réels avant automatisation complète.
Publication manuelle assistée (V1) → automatisation de la publication à évaluer en V2 (nécessite une conformité Meta distincte de celle du Module 1, donc à ne pas précipiter).
Ce qui reste à décider
Canal de validation du script par la cliente (WhatsApp Business API, formulaire Google, autre ?)
Seuil d'alerte budget à définir avec elle
Publication automatique complète ou publication manuelle assistée en V1 ?
Vue d'ensemble des coûts mensuels estimés (les deux modules)
Poste	Coût estimé
ManyChat	0 à 29$/mois selon le plan
Claude API (Module 1 — bot)	1 à 3$/mois
Claude API (Module 2 — scripts)	quelques centimes/mois
n8n	gratuit en self-hosted, ~20$/mois en cloud
HeyGen (abonnement web, pour la création du Digital Twin)	~24-29$/mois
HeyGen API (génération vidéo, Digital Twin, reels courts)	5 à 15$/mois

Total réaliste : entre 30$ et 100$/mois tout compris.