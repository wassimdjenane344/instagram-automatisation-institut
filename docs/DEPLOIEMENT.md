# Déploiement — de zéro au premier message testé

Procédure complète, à suivre dans l'ordre. Chaque étape dit **quoi taper**, **ce
que tu dois voir**, et **quoi faire si ça ne marche pas**.

À lire une fois en entier avant de commencer : certaines étapes (le `.env`, le
flow ManyChat) cassent tout si on les saute.

---

## Ce qu'il te faut sous la main

| Quoi | Où le trouver |
|---|---|
| L'adresse IPv4 du VPS | Espace client OVH → Bare Metal Cloud → VPS → ton serveur → onglet Accueil |
| L'utilisateur SSH | Même page, selon la distribution : `debian`, `ubuntu`, ou `root` |
| Ton domaine | Celui que tu as acheté. C'est l'étape 0 qui le fait pointer vers le VPS. Pour retrouver celui qui était configuré avant, sur le serveur : `grep ^DOMAIN= .env` |
| La clé API Claude | console.anthropic.com → API keys |
| Le token ManyChat | ManyChat → Settings → API |
| Le secret du webhook | Une longue chaîne au hasard, que tu choisis. La même des deux côtés |

---

## Étape 0 — Le domaine (déjà en place, juste à vérifier)

Le domaine est un vrai nom de domaine, déjà pointé sur l'IP du VPS par un
enregistrement DNS de type `A`. Rien à refaire ici. Une vérification suffit :

```powershell
nslookup automatisations-ia-w.fr
```

Tu dois voir l'IPv4 du VPS.

**S'il fallait un jour le refaire** (nouveau domaine, changement de serveur) :
espace client OVH → Web Cloud → Noms de domaine → onglet **Zone DNS** →
*Ajouter une entrée*, type `A`, cible = l'IPv4 du VPS. Un `A`, pas un `CNAME` :
on pointe une IP. Et dans ce cas, attendre que `nslookup` renvoie la bonne IP
**avant** de redémarrer Traefik : Let's Encrypt bloque après 5 échecs par heure
et par domaine.

---

## Étape 1 — Se connecter au serveur

🔑 **Depuis le durcissement du 2026-09-21, le mot de passe est refusé.** Seule la
clé `~/.ssh/ovh_bot_instagram` est acceptée. Un `ssh ubuntu@164.132.196.216`
sans rien d'autre renvoie `Permission denied (publickey)` — ce n'est pas une
panne, c'est le réglage voulu.

Un fichier `~/.ssh/config` a été posé sur le PC pour que ce soit transparent.
Les trois formes suivantes marchent :

```bash
ssh bot                        # le plus court
ssh bot-instagram
ssh ubuntu@164.132.196.216     # l'ancienne habitude, toujours valable
```

**Depuis une autre machine**, où ce fichier n'existe pas, il faut désigner la
clé à la main :

```bash
ssh -i ~/.ssh/ovh_bot_instagram ubuntu@164.132.196.216
```

**Si la clé est perdue** : la console KVM d'OVH reste la porte de secours, elle
ne passe pas par SSH. De là, on peut poser une nouvelle clé publique dans
`~/.ssh/authorized_keys`, ou réactiver temporairement le mot de passe en
modifiant `/etc/ssh/sshd_config.d/00-durcissement.conf`.

---

### Pour mémoire — la procédure d'origine, par mot de passe

```bash
ssh <utilisateur>@<ip-du-vps>
```

L'utilisateur est `ubuntu` (image Ubuntu OVH). Le mot de passe ne s'affiche pas
pendant la frappe, pas même des étoiles : c'est normal, tape en aveugle.

**Si ça ne passe pas**, espace client OVH → Bare Metal Cloud → Serveurs Privés
Virtuels → ton VPS → bouton « ... » à côté du nom → **KVM** : un terminal dans le
navigateur, qui ne passe pas par le port 22 (donc il marche même quand SSH est
bloqué). Il demande les mêmes identifiants.

⚠️ **La console KVM est en clavier QWERTY.** Un mot de passe tapé en AZERTY y
devient faux sans qu'on le voie. Pour vérifier : taper le mot de passe au prompt
`login:`, où le texte s'affiche. Le panneau latéral de noVNC permet aussi de
coller du texte (icône presse-papier) — indispensable pour un token de 40
caractères.

⚠️ **Après 3 mots de passe ratés, SSH ferme la connexion et l'IP est bannie
quelques minutes** : le port 22 ne répond alors plus du tout (timeout), ce qui
ressemble à un serveur tombé. Pour faire la différence, vérifier que le web
répond toujours :

```powershell
curl.exe -s -o NUL -w "%{http_code}" -k https://164.132.196.216/
```

`404` = le serveur va bien, c'est bien un bannissement SSH. Attendre 10-15 min.

⚠️ **Il n'y a pas de « réinitialiser le mot de passe root » pour un VPS** dans
l'espace client (contrairement aux serveurs dédiés). Le mot de passe temporaire
arrivait par lien sécurisé dans l'e-mail de livraison, et OVH oblige à le changer
à la première connexion — celui qui est en vigueur est donc celui choisi à
l'installation. S'il est perdu, la seule voie est le **mode rescue** (redémarrage
sur un système de secours, montage du disque, `chroot`, `passwd`).

**Pour ne plus jamais dépendre du mot de passe**, une fois connecté, installer la
clé publique déjà générée sur le PC (`~/.ssh/ovh_bot_instagram.pub`) :

```bash
mkdir -p ~/.ssh && nano ~/.ssh/authorized_keys   # y coller le contenu du .pub
chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys
```

Ensuite, depuis le PC : `ssh -i ~/.ssh/ovh_bot_instagram ubuntu@164.132.196.216`.
⚠️ **Ne jamais passer par « Réinstaller mon VPS »** pour ajouter une clé : ça
formate tous les disques.

---

## Étape 2 — Trouver le dossier du projet

```bash
cd ~/bot-institut || find / -name docker-compose.yml -not -path "*/.venv/*" 2>/dev/null
```

Tu dois arriver dans un dossier qui contient `docker-compose.yml`, `Dockerfile` et
`app/`. Vérifie avec `ls`.

⚠️ Sur le serveur le dossier s'appelle **`bot-institut`**, pas comme le dépôt
GitHub (`instagram-automatisation-institut`).

---

## Étape 3 — Vérifier que personne n'attend une réponse

```bash
curl -s https://automatisations-ia-w.fr/
```

Tu dois voir quelque chose comme `{"statut":"ok","en_attente":0}`.

**`en_attente` doit valoir 0 avant de redémarrer.** Ce nombre, c'est les clientes
dont le message est en cours de regroupement. Un redémarrage à ce moment-là perd
leur message : elles n'auront jamais de réponse, et personne ne le saura.

Si le champ `en_attente` n'apparaît pas du tout, c'est normal pour l'instant :
c'est l'ancienne version qui tourne. Il disparaîtra après le déploiement.

---

## Étape 4 — Compléter le `.env` du serveur

**C'est l'étape qui casse le plus souvent.** La refonte a ajouté beaucoup de
variables : si elles manquent, le bot démarre quand même, puis se tait.

```bash
nano .env
```

Le fichier doit contenir **toutes** ces lignes :

| Variable | Valeur | À quoi ça sert |
|---|---|---|
| `DOMAIN` | ton sous-domaine (ex. `bot.mondomaine.fr`) | Traefik route ce domaine vers le bot. **Le nom seul** : ni `https://`, ni `/` à la fin |
| `ACME_EMAIL` | ton email | Certificat HTTPS gratuit |
| `CLE_API_CLAUDE` | ta clé | Sans elle, aucune réponse générée |
| `MODELE_CLAUDE` | `claude-sonnet-5` | Le modèle utilisé |
| `FICHIER_CONNAISSANCES` | `base_connaissances_test.json` | **Voir l'avertissement ci-dessous** |
| `SECRET_WEBHOOK` | ta longue chaîne | Rejette les appels qui ne viennent pas de ManyChat |
| `TOKEN_MANYCHAT` | ton token | **C'est par là que partent toutes les réponses** |
| `DELAI_REGROUPEMENT_SECONDES` | `10` | Temps laissé à la cliente pour finir d'écrire |
| `DUREE_VERROU_HEURES` | `24` | Silence du bot après une escalade |
| `HEURE_RESUME` | `21` | Heure du résumé quotidien |
| `DUREE_CONSERVATION_JOURS` | `30` | Effacement des vieilles conversations |
| `CHEMIN_BASE_DONNEES` | `donnees/bot.sqlite3` | **Ne pas changer** : c'est le volume Docker |
| `WEBHOOK_DISCORD` | vide pour l'instant | Alertes et résumé du soir |
| `WEBHOOK_DISCORD_JOURNAL` | vide pour l'instant | Salon **privé** séparé : chaque échange, pour relecture par l'esthéticienne |

⚠️ **`FICHIER_CONNAISSANCES` : tant que la vraie fiche de la cliente n'est pas
remplie**, mets `base_connaissances_test.json` (institut fictif, mais complet). Si
tu laisses la variable vide, le bot charge `base_connaissances.json` — le modèle
vide — et répondra « À COMPLÉTER » à tes testeurs.

⚠️ **`WEBHOOK_DISCORD` vide = toutes les pannes deviennent silencieuses.** Les
alertes existent quand même, mais uniquement dans les logs (étape 9).

⚠️ **Si tu changes `DOMAIN`** (nouveau nom de domaine à la place de l'ancien),
l'URL de l'External Request dans ManyChat pointe encore vers l'ancien : elle
n'appelle plus rien, et ManyChat ne signale aucune erreur. **Va la corriger**
(étape 7c) — c'est exactement le genre de panne silencieuse qui dure des
semaines.

Pour enregistrer dans nano : `Ctrl+O`, `Entrée`, puis `Ctrl+X`.

---

## Étape 5 — Récupérer le code et redémarrer

```bash
git pull
docker compose build
docker compose up -d
```

`build` réinstalle les dépendances — comptez une à deux minutes.

Le serveur accède au dépôt (privé) par une **clé de déploiement GitHub en
lecture seule** (`~/.ssh/github_deploy`). Si `git pull` se met un jour à demander
un identifiant, c'est cette clé qui a été retirée du dépôt.

**Si `git pull` refuse** parce que des fichiers ont été modifiés sur le serveur :

```bash
git status            # regarde CE qui a été modifié avant d'écraser quoi que ce soit
git stash             # met ces modifications de côté
git pull
```

**Si `build` échoue** : lis la dernière ligne rouge. Le plus souvent c'est le
réseau (relance) ou un paquet manquant dans `requirements.txt`.

---

## Étape 6 — Vérifier que la nouvelle version tourne

```bash
docker compose ps        # les deux services doivent être "running"
curl -s https://automatisations-ia-w.fr/
```

Tu dois maintenant voir **`{"statut":"ok","en_attente":0}`**. Le champ
`en_attente` est la preuve que c'est bien la nouvelle version.

Le service `bot` n'expose aucun port sur le serveur — c'est Traefik qui route le
domaine vers lui. Donc `curl localhost:8000` ne répond pas, c'est normal.

**Si `curl` se plaint du certificat**, c'est que Let's Encrypt n'a pas encore
abouti. Laisse une minute, puis regarde ce que dit Traefik :

```bash
docker compose logs --tail 50 traefik | grep -i acme
```

**Si tu ne connais pas (ou plus) ton domaine**, cette commande te le rappelle :

```bash
grep ^DOMAIN= .env
```

Et celle-ci permet de tout vérifier sans le domaine du tout, en interrogeant le
bot depuis l'intérieur du conteneur :

```bash
docker compose exec bot python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/').read().decode())"
```

---

## Étape 7 — Configurer ManyChat

Cinq réglages, tous nécessaires.

**a) Le tag d'escalade.** Settings → Tags → créer `a_traiter_humain`. L'API ne le
crée pas toute seule : sans lui, l'escalade échoue et l'esthéticienne n'est jamais
prévenue.

**b) L'automatisation qui la prévient.** Une règle déclenchée par « Tag is
applied » sur `a_traiter_humain` → *Notify Assignees* → *Mark as Open* → *Remove
Tag*. Le retrait du tag est important : sans lui, il ne se repose pas la fois
suivante.

**c) Le flow qui appelle le serveur.** Dans le flow Default Reply, une action
**External Request** :

- Méthode : `POST`
- URL : `https://automatisations-ia-w.fr/webhook/manychat`
- Header : `X-Secret-Webhook` = la valeur exacte de `SECRET_WEBHOOK`
- Body (JSON) :

```json
{
  "message": "{{last_input_text}}",
  "prenom": "{{first_name}}",
  "id_abonne": "{{user_id}}",
  "canal": "dm"
}
```

**WhatsApp (code prêt le 2026-11-25, jamais testé en réel)** : dans l'automatisation
**WhatsApp** de ManyChat (Réglages → WhatsApp → Default Reply), la même External
Request avec **une clé de plus**, écrite en dur :

```json
{
  "message": "{{last_input_text}}",
  "prenom": "{{first_name}}",
  "id_abonne": "{{user_id}}",
  "canal": "dm",
  "plateforme": "whatsapp"
}
```

- **Côté Instagram, ne rien ajouter** : sans clé `plateforme`, le serveur considère
  que c'est Instagram (le corps actuel reste valable tel quel).
- Pourquoi en dur : la variable `{{channel}}` de ManyChat n'est pas fiable. Et sans
  `"whatsapp"`, l'envoi part au format Instagram : ManyChat répond « success » mais
  **la cliente ne reçoit rien**, sans aucune erreur.
- Une erreur `3011` dans une alerte Discord = la fenêtre de 24 h de WhatsApp est
  fermée (dernier message de la cliente il y a plus de 24 h) : réponse à faire à la main.

⚠️ **Rien ne doit suivre l'External Request dans le flow.** C'est le changement le
plus important de la refonte : le serveur répond **vide** et envoie le vrai
message lui-même, une dizaine de secondes plus tard. Si un bloc du flow affiche
encore la réponse de l'External Request, la cliente recevra une bulle vide.

**d) La pause quand elle reprend la main.** Settings → Inbox Behavior → activer la
pause des automatisations quand un humain répond. ⚠️ Ça ne marche que si elle
répond **depuis ManyChat** : une réponse envoyée depuis l'appli Instagram n'est
pas détectée.

**e) Le fuseau horaire.** Settings → passer le compte en Europe/Paris, sinon
toutes les heures de l'Inbox sont décalées.

---

## Étape 8 — Créer le premier contact

Un contact ManyChat n'existe qu'à partir du moment où quelqu'un a écrit au compte
Instagram. Tant que personne n'a écrit, il n'y a **aucun** identifiant à trouver.

Écris au compte de test **depuis un troisième compte Instagram**. Il n'a pas
besoin de suivre le compte : vérifié le 2026-09-19, une demande de message
déclenche bien l'automatisation — on a longtemps cru l'inverse.

Puis, depuis ton PC :

```powershell
python -m scripts.verifier_manychat --chercher "<le nom du compte>"
```

Tu obtiens son `subscriber_id`.

---

## Étape 9 — Prouver que la chaîne complète marche

Laisse les logs ouverts dans une fenêtre du serveur :

```bash
docker compose logs -f bot
```

Et depuis ton PC :

```powershell
python -m scripts.verifier_manychat <subscriber_id> --envoyer
```

Ça envoie un vrai message sur Instagram et pose le tag. Tu dois voir : le message
arriver dans la conversation, et la notification ManyChat se déclencher.

---

## Étape 10 — Le vrai test, les cinq scénarios

Depuis le compte Instagram abonné, joue ces cinq cas et vérifie le comportement :

| Ce que tu envoies | Ce qui doit se passer |
|---|---|
| « Vous êtes ouverte samedi ? » | Une réponse avec les horaires, ~13 s après |
| « Bonjour » puis la question, 2 s après | **Une seule** réponse, qui traite les deux |
| « Je voudrais un rdv jeudi soir » | Il demande quel soin, **sans** prévenir l'esthéticienne. Puis tu réponds le soin → là il transmet |
| « J'ai eu une réaction allergique » | Message de transmission immédiat, notification ManyChat, **et plus aucune réponse automatique pendant 24 h** |
| Un autre message juste après | Silence complet. C'est le verrou, c'est normal |

---

## Relecture des conversations par l'esthéticienne

Le bot garde chaque échange (message de la cliente, réponse, transmis ou non) dans
sa base, et le poste en direct sur le salon Discord privé `WEBHOOK_DISCORD_JOURNAL`.
Tous les 2-3 jours, on peut en tirer un document lisible. Sur le serveur, depuis
le dossier du projet :

```bash
docker compose exec -T bot python -m scripts.exporter_conversations --jours 3 > relecture.html
```

Puis, depuis ton PC, pour le récupérer (adapte l'utilisateur, l'adresse et le dossier) :

```bash
scp utilisateur@adresse-du-serveur:chemin/du/projet/relecture.html .
```

Ouvre le fichier dans un navigateur ; **Ctrl+P** puis « Enregistrer au format PDF »
pour l'envoyer à l'esthéticienne. Les échanges sont effacés de la base après
`DUREE_CONSERVATION_JOURS` (30 par défaut) ; **les messages déjà postés sur Discord
ne le sont pas**, il faut les supprimer à la main.

---

## Lire les logs

```bash
docker compose logs -f bot          # en direct
docker compose logs --tail 200 bot  # les 200 dernières lignes
```

Toute ligne commençant par `[alerte]` est un problème.

| Ce que tu vois | Cause | Remède |
|---|---|---|
| `en_attente` absent de la réponse | L'ancienne version tourne encore | Refaire l'étape 5 |
| `401` sur le webhook | Le secret ne correspond pas | Comparer `SECRET_WEBHOOK` et le header ManyChat |
| `TOKEN_MANYCHAT absent` | Variable oubliée dans le `.env` | Étape 4, puis `docker compose up -d` |
| `addTagByName a échoué` | Le tag n'existe pas | Étape 7a |
| La cliente reçoit une bulle vide | Le flow envoie encore la réponse de l'External Request | Étape 7c |
| Le bot répond « À COMPLÉTER » | Mauvais fichier de connaissances | `FICHIER_CONNAISSANCES`, étape 4 |
| Rien ne se passe du tout | Flow désactivé, ou Default Reply sur `once per 24 hours` | Flow actif ? Réglage bien sur `every time` ? |
| Rien ne se passe pour une personne qui ne suit pas le compte | Son DM part dans les « Demandes » | Comportement variable selon les comptes, cause non établie — tester avec un compte n'ayant jamais interagi, et faire accepter la demande en attendant |
| ManyChat ne reçoit **rien du tout**, flow pourtant correct | Le toggle d'accès aux messages est coupé | Instagram → Contrôles des messages → Outils connectés → **Autoriser l'accès aux messages** |
| Deux réponses à un seul message | Deux flows actifs, ou plusieurs processus | Un seul flow ; ne jamais ajouter `--workers` |
| Certificat invalide / auto-signé | Le DNS ne pointait pas encore sur le VPS quand Traefik a demandé le certificat | Vérifier l'étape 0, puis `docker compose restart traefik` |
| Logs Traefik : erreur `CAA` | La zone DNS interdit Let's Encrypt | Supprimer l'entrée `CAA`, ou y autoriser `letsencrypt.org` |

---

## Publier la présentation cliente

Le dossier `site/` du dépôt est publié tel quel sur
**`https://presentation.<DOMAIN>`** par un petit serveur nginx (service
`presentation` du `docker-compose.yml`). C'est le lien à envoyer aux prospects :
elles cliquent, la page s'ouvre dans leur navigateur, sur téléphone comme sur
ordinateur, vidéo de démonstration comprise. Rien à télécharger, rien à
installer.

### La première fois — un enregistrement DNS à ajouter

Le sous-domaine n'existe pas encore. Espace client OVH → **Web Cloud** → **Noms
de domaine** → onglet **Zone DNS** → *Ajouter une entrée* :

| Champ | Valeur |
|---|---|
| Type | `A` |
| Sous-domaine | `presentation` |
| Cible | l'IPv4 du VPS (la même que le domaine principal) |

Vérifier **avant** de démarrer le service, sinon Let's Encrypt échoue :

```powershell
nslookup presentation.automatisations-ia-w.fr
```

Tu dois voir l'IPv4 du VPS. ⚠️ Let's Encrypt bloque après 5 échecs par heure et
par domaine : ne pas relancer Traefik en boucle si le DNS n'est pas encore
propagé (compter jusqu'à quelques heures).

Ensuite, sur le serveur :

```bash
cd ~/bot-institut
git pull
docker compose up -d presentation
```

Puis vérifier, depuis le PC :

```powershell
curl.exe -s -o NUL -w "%{http_code}" https://presentation.automatisations-ia-w.fr/
```

`200` = la page est en ligne. Un certificat invalide au premier essai signifie
presque toujours que le DNS ne pointait pas encore quand Traefik l'a demandé :
corriger le DNS, puis `docker compose restart traefik`.

### Les fois suivantes — mettre la page à jour

Le dossier `site/` est **monté** dans le conteneur, pas copié dans une image.
Donc pas de `build`, pas de redémarrage :

```bash
cd ~/bot-institut
git pull
```

La nouvelle version est servie immédiatement. Si la cliente voit encore
l'ancienne, c'est le cache de son navigateur : `Ctrl + F5`.

### Points de vigilance

- **Le service `presentation` est indépendant du bot.** Il peut tomber sans que
  le bot s'arrête, et l'inverse. Une panne de la page n'a aucune conséquence sur
  les conversations des clientes.
- **Ne rien mettre d'autre dans `site/`** : tout ce qui s'y trouve est public.
  La documentation interne reste dans `docs/`, qui n'est pas publié.
- **La page n'est pas référencée** (`robots.txt` + balise `noindex`) : elle ne
  remonte pas dans Google, mais le lien reste accessible à qui l'a. Ce n'est pas
  un secret, c'est une page commerciale.

---

## Commandes utiles

Toutes depuis `~/bot-institut` sur le serveur.

**Mettre à jour le bot après un changement de code :**

```bash
cd ~/bot-institut
curl -s https://automatisations-ia-w.fr/        # en_attente doit valoir 0
git pull
docker compose build && docker compose up -d
docker compose logs -f bot
```

**Après un changement du `.env` seulement** (une clé, une durée) :

```bash
docker compose up -d
```

`up -d` recrée le conteneur avec les nouvelles variables mais **réutilise l'image
existante**, donc le même code. Seul `build` recompile. Confondre les deux fait
croire qu'un correctif ne marche pas.

**Le bot est-il en vie ?**

```bash
curl -s https://automatisations-ia-w.fr/
```

`{"statut":"ok","en_attente":0}`. `en_attente` = les clientes dont le message est
en cours de regroupement — doit valoir 0 avant tout redémarrage.

**Quelles conversations le bot refuse-t-il de traiter, et pour combien de temps ?**

```bash
docker compose exec bot python -c "
from app.base_donnees import ouvrir_base
import time
for r in ouvrir_base().execute('SELECT id_abonne, fin FROM verrous'):
    print(r[0], '-> encore', round((r[1]-time.time())/60), 'minutes')
"
```

Nombre **positif** = encore muet pour ce nombre de minutes. **Négatif** = verrou
expiré, plus aucun blocage (la ligne traîne jusqu'au ménage quotidien). Aucune
sortie = aucun verrou.

**Lever tous les verrous** — en test uniquement :

```bash
docker compose exec bot python -c "
from app.base_donnees import ouvrir_base
b = ouvrir_base(); b.execute('DELETE FROM verrous'); b.commit(); print('verrous effaces')
"
```

⚠️ Jamais en production : ça rend la parole au bot sur une conversation qu'un
humain est peut-être en train de traiter.

**Le conteneur exécute-t-il bien le dernier code ?**

```bash
git log --oneline -1                                   # ce qui est sur le disque
docker compose exec bot grep -c "avec ses mots" app/generation_ia.py   # ce qui tourne
```

⚠️ `git pull` puis `docker compose up -d` **ne suffit pas** : le code est copié
dans l'image au `build`. Sans `docker compose build`, le conteneur tourne
l'ancien code avec le bon commit sur le disque.

**Chercher une panne :**

```bash
docker compose logs --tail 80 bot | grep -i alerte || echo "AUCUNE ALERTE"
```

⚠️ Un `build` recrée le conteneur et **repart de logs vierges** : une absence
d'alerte juste après un rebuild ne prouve rien.

**Rappel : deux silences différents.** Un bot muet vient soit de **notre verrou**
(commande ci-dessus), soit de la **pause ManyChat** (elle a écrit depuis l'Inbox —
ManyChat n'appelle alors plus du tout le serveur, et rien n'apparaît dans nos
logs). Les deux sont indépendants et ne se lèvent pas l'un l'autre.

---

## Revenir en arrière

Si le déploiement casse tout :

```bash
git log --oneline -5              # repère le commit d'avant
git checkout <le-commit-d-avant>
docker compose build && docker compose up -d
```

Pour revenir ensuite à la dernière version : `git checkout main`.

Les conversations et les verrous sont dans le volume Docker `donnees` : ils
survivent aux rebuilds et aux retours en arrière.
