# Mise en place chez une cliente — la liste à suivre dans l'ordre

Tout ce qu'on a appris en montant le compte de test, rangé dans l'ordre où il faut
le faire. Rédigé le 2026-11-25. Les détails techniques sont dans
`docs/DEPLOIEMENT.md` (étapes 7 à 10) et `docs/FORMATION_MANYCHAT.md`.

**Règle d'or : ne jamais coller un secret (token, secret du webhook, clé Claude)
dans une conversation, un mail ou une capture.** Le copier directement d'un
endroit à l'autre. Un secret qui a été vu quelque part se remplace.

## 0. Avant le rendez-vous

- [ ] Le **compte ManyChat est au nom de la cliente**, plan **Pro** (39 $/mois).
  Rappel : l'essai gratuit dure deux semaines, puis sans abonnement le bot s'arrête.
  **Noter la date de fin d'essai** et prévenir la cliente avant.
- [ ] Son compte Instagram est **professionnel**.
- [ ] Pour WhatsApp : un **Meta Business Manager à elle**, où tu es **admin** (pas
  celui de l'agence). Son appli WhatsApp Business installée. Compte WhatsApp
  « Approved », **aucun autre moyen de paiement** attaché.
- [ ] La **vraie fiche** remplie (tarifs, horaires, adresse, **nom de son compte
  Instagram**, ce qu'elle ne propose pas) — sinon le bot dit « L'Écrin Beauté » et
  escalade sur des questions simples.
- [ ] Une **instance Docker à part pour elle** : un dossier, un `.env`, un volume, un
  sous-domaine. Un token ManyChat = un compte = une instance.

## 1. Dans ManyChat (compte de la cliente)

1. **Réglages → fuseau horaire : Europe/Paris.** Un compte neuf prend ton fuseau.
2. **Connecter Instagram.** Vérifier côté Instagram : « Autoriser l'accès aux
   messages » activé (Contrôles des messages → Outils connectés). S'il est
   désactivé, ManyChat reste sourd sans aucune erreur.
3. **Créer le tag `a_traiter_humain`**, plus la règle « Tag is applied » qui prévient
   l'esthéticienne (notification) puis retire le tag.
4. **Default Reply Instagram** (il n'apparaît qu'une fois le canal connecté) :
   - choisir **« every time »**, pas « once per 24 hours » (sinon une cliente n'a de
     réponse qu'à son premier message de la journée) ;
   - supprimer le message par défaut de ManyChat, mettre **Actions → External Request** ;
   - `POST https://<domaine du bot>/webhook/manychat` ;
   - en-tête `X-Secret-Webhook` = la valeur de `SECRET_WEBHOOK` du `.env` ;
   - corps : `message` (Last Text Input), `prenom` (First Name), `id_abonne`
     (Contact Id), `canal` = `dm`. **Pas de `plateforme` sur Instagram** ;
   - rien après l'External Request, puis **Publish**.
5. **Inbox Behavior : 24 h** (pause des automatisations quand elle répond depuis
   ManyChat).
   **5b. Notifications** (sinon elle reçoit une push à chaque message) : dans
   l'**appli mobile ManyChat**, écran *Notifications* — `NEW MESSAGE` →
   « Assigned to me » **et** « Unassigned » : **OFF** ; `ACTIONS` → « Notify admins » :
   **ON** (c'est la notification d'escalade, la seule qui doit passer). Vérifier dans
   les deux sens : un message banal = silence, un mot sensible (« allergique ») =
   notification. Elle doit être **membre de l'équipe**, avoir installé l'appli et
   activé les notifications dans ManyChat **et** dans le téléphone. La règle
   d'escalade : trigger « Tag is applied » sur `a_traiter_humain` → *Notify
   Assignees* (*Send to: Whole team*) → *Mark as Open* → *Remove Tag*.
   **Texte de la notification** (le texte par défaut de ManyChat ne dit pas ce que
   la cliente a écrit) : « À traiter : {{full_name}} a écrit : « {{last_input_text}} » »,
   avec les champs insérés par le bouton « {+} ». *Whole team* ne prévient
   l'esthéticienne **que si elle est membre de l'équipe du compte** ; décocher son
   propre nom dans « Send to » si on ne veut pas être prévenu de chaque escalade.
6. **WhatsApp** (quand c'est prêt) : Réglages → WhatsApp → Connect → Existing Number →
   Connect Through Meta → choisir la **coexistence** (connecter une appli WhatsApp
   Business). Attendre l'approbation du nom d'affichage (jusqu'à 24 h). Même flow
   External Request, mais avec `"plateforme": "whatsapp"` dans le corps — **sans cette
   clé, ManyChat répond « succès » mais ne livre rien**.
7. **Générer le token d'API** (Réglages → API).

## 2. Sur le serveur

1. `cd ~/bot-institut` puis **vérifier que `en_attente` vaut 0** (page de contrôle :
   `GET /`). Un redémarrage fait perdre les messages en cours de regroupement.
2. Éditer le `.env` **sur le serveur** (nano), pas celui du PC : `TOKEN_MANYCHAT`,
   `SECRET_WEBHOOK`, `CLE_API_CLAUDE`, `WEBHOOK_DISCORD`, `FICHIER_CONNAISSANCES`
   (la vraie fiche), `DUREE_VERROU_HEURES=24`.
3. **`.env` modifié → `docker compose up -d`. Code modifié → `docker compose build`
   puis `up -d`.** Un `git pull` seul ne change rien au bot qui tourne.
4. Vérifier : bot en `ok`, webhook sans secret en `401`, et **le token accepté par
   ManyChat** (l'appel `page/getInfo` répond `success`).

## 3. Les tests, avant de lui rendre la main

- Envoyer **un seul message** depuis un autre compte, **depuis l'appli mobile** (sur
  le web et en répétant le même texte, Instagram renvoie « failed to send »).
- Regarder les logs : `200` = secret bon, `401` = secret faux dans l'en-tête.
- La réponse doit **arriver sur le téléphone** (~10 à 15 s). Une demande sensible
  doit poser le tag et déclencher la notification.
- Rejouer `docs/TESTS_VALIDATION.md`. Le message vocal est le seul cas jamais joué.

## 4. Ce qu'on explique à la cliente

- **Elle relit les réponses dans ManyChat, sans répondre.** Un message écrit depuis
  ManyChat met le bot en pause sur cette conversation ; depuis l'appli Instagram, la
  pause ne se déclenche pas et le bot peut répondre par-dessus elle.
- Après une escalade, le bot se tait 24 h sur la conversation : ce n'est pas une panne.
- Le bot se présente comme assistante virtuelle (obligation légale depuis août 2026).
- Hors fenêtre de 24 h, WhatsApp n'accepte plus de message libre : le bot ne peut
  pas relancer une cliente qui n'a pas écrit depuis plus de 24 h.

## 5. Les pièges déjà rencontrés (symptôme → cause)

| Symptôme | Cause probable |
|---|---|
| ManyChat reçoit le message mais le serveur ne voit rien | Default Reply sur « once per 24 hours », flow non publié, ou « Autoriser l'accès aux messages » désactivé |
| `401` dans les logs | Mauvais `X-Secret-Webhook` (ou espace en trop) |
| `200` mais aucune réponse reçue | Mauvais token (compteur « échecs » du jour qui monte, alerte Discord) |
| Succès côté ManyChat, rien sur WhatsApp | Clé `plateforme` oubliée dans le corps |
| `404` sur `/webhook/manychat%20%3B` dans les logs | L'adresse de l'External Request finit par un espace et un `;` (copier-coller) : les retirer |
| Flow WhatsApp qui ne se déclenche pas | Déclencheur Default Reply resté sur « Disabled », ou flow non publié |
| `400 Validation error` sans détail à l'envoi WhatsApp | Probable (non confirmé) : moyen de paiement / ligne de crédit WhatsApp non réglé. Meta affiche « Moyen de paiement valide manquant » ; la ligne de crédit doit être partagée **uniquement** avec ManyChat. Vérifier « WhatsApp Health » dans ManyChat et l'état « Approved » du compte dans le Business Manager de la cliente |
| Fenêtre Meta : « numéro non inscrit sur WhatsApp Business » | Mauvais bouton : « Continue with WhatsApp Business » = coexistence (numéro déjà dans l'appli). Pour un numéro neuf, « Continue with Facebook » |
| Erreur `3011` | Fenêtre WhatsApp de 24 h fermée |
| « failed to send » sur le compte qui écrit | Limite Instagram (compte neuf, texte répété, version web) : pas notre faute |
| Plus aucun message pendant des semaines | Essai ManyChat expiré, ou flow désactivé. Le résumé de 21 h sur Discord affiche « 0 message » |
| Le bot se présente sous un mauvais nom | `FICHIER_CONNAISSANCES` pointe sur la fiche de test |
| Les logs Docker restent vides | Les messages Python sont retenus tant que le tampon n'est pas vidé |

## 6. Après la mise en service

- Le résumé de 21 h sur Discord doit arriver chaque soir.
- Vérifier chaque semaine : l'abonnement ManyChat, l'espace disque, `apt list --upgradable`.
- Les retours de la cliente sur les réponses passent par toi : tu corriges la fiche.
