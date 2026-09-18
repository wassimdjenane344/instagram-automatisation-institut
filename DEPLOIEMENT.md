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
| Ton domaine | Sur le serveur : `grep ^DOMAIN= .env` dans le dossier du projet. Sinon sur [duckdns.org](https://www.duckdns.org), connecté avec le compte utilisé à l'époque : tes sous-domaines y sont listés avec l'IP vers laquelle ils pointent (elle doit correspondre à celle du VPS) |
| La clé API Claude | console.anthropic.com → API keys |
| Le token ManyChat | ManyChat → Settings → API |
| Le secret du webhook | Une longue chaîne au hasard, que tu choisis. La même des deux côtés |

---

## Étape 1 — Se connecter au serveur

```bash
ssh <utilisateur>@<ip-du-vps>
```

**Si ça ne passe pas** : l'espace client OVH propose une **Console KVM** (bouton
« ... » à côté du VPS). Elle ouvre un terminal dans le navigateur, sans SSH. Et si
tu as perdu le mot de passe : même menu → *Réinitialiser le mot de passe root*.

---

## Étape 2 — Trouver le dossier du projet

```bash
cd ~/instagram-automatisation-institut || find / -name docker-compose.yml -not -path "*/.venv/*" 2>/dev/null
```

Tu dois arriver dans un dossier qui contient `docker-compose.yml`, `Dockerfile` et
`app/`. Vérifie avec `ls`.

---

## Étape 3 — Vérifier que personne n'attend une réponse

```bash
curl -s https://<ton-domaine>/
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
| `DOMAIN` | ton sous-domaine | Traefik route ce domaine vers le bot |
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

⚠️ **`FICHIER_CONNAISSANCES` : tant que la vraie fiche de la cliente n'est pas
remplie**, mets `base_connaissances_test.json` (institut fictif, mais complet). Si
tu laisses la variable vide, le bot charge `base_connaissances.json` — le modèle
vide — et répondra « À COMPLÉTER » à tes testeurs.

⚠️ **`WEBHOOK_DISCORD` vide = toutes les pannes deviennent silencieuses.** Les
alertes existent quand même, mais uniquement dans les logs (étape 9).

Pour enregistrer dans nano : `Ctrl+O`, `Entrée`, puis `Ctrl+X`.

---

## Étape 5 — Récupérer le code et redémarrer

```bash
git pull
docker compose build
docker compose up -d
```

`build` réinstalle les dépendances — comptez une à deux minutes.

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
curl -s https://<ton-domaine>/
```

Tu dois maintenant voir **`{"statut":"ok","en_attente":0}`**. Le champ
`en_attente` est la preuve que c'est bien la nouvelle version.

Le service `bot` n'expose aucun port sur le serveur — c'est Traefik qui route le
domaine vers lui. Donc `curl localhost:8000` ne répond pas, c'est normal.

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
- URL : `https://<ton-domaine>/webhook/manychat`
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

Écris au compte de test **depuis un troisième compte Instagram qui le suit**. S'il
ne le suit pas, le message atterrit dans les « Demandes » d'Instagram et ne
déclenche rien — c'est une limite de ManyChat, pas un bug.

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
| Rien ne se passe du tout | Message dans les Demandes, ou flow désactivé | Compte testeur abonné ? Flow actif ? |
| Deux réponses à un seul message | Deux flows actifs, ou plusieurs processus | Un seul flow ; ne jamais ajouter `--workers` |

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
