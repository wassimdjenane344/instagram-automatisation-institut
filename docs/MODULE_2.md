# Module 2 — Studio vidéo (Jumelle IA)

> Recap des décisions prises. Ce module se développe **en parallèle** du Module 1
> (bot Instagram) : il compte autant pour la cliente.

## En bref

Une **plateforme web self-service** où l'esthéticienne génère elle-même ses reels
Instagram **quand elle veut**, avec son clone vidéo (HeyGen Digital Twin). Elle
garde la main éditoriale : elle rédige / édite le script, clique sur générer, et
récupère la vidéo **directement dans l'app**. Plus besoin de filmer ni d'opérer
HeyGen à la main.

## Décisions clés (ce qu'on a tranché)

- **Self-service à la demande**, PAS de génération automatique planifiée (on
  abandonne le « tous les lundis » / n8n). Elle génère au moment où elle veut.
- **Interface = Streamlit**, hébergée sur le **VPS OVH** (même serveur que le bot).
- **Un seul Streamlit multi-tenant avec logins** (et non un port par cliente) :
  une seule app à déployer et maintenir, une vue admin possible, ça scale mieux.
- **Isolation stricte par login** : base de connaissances, `avatar_id` et budget
  scellés à l'utilisatrice connectée. Une cliente ne voit/dépense jamais ce d'une
  autre. **Clés API (HeyGen, Claude) côté serveur uniquement**, jamais dans l'UI.
- **Identité unique bot + studio** : un login = un institut → sa config `clients/<id>/`
  sert AUX DEUX modules (le bot ET le studio).
- **Logique en modules Python neutres**, Streamlit juste par-dessus (comme le bot),
  pour pouvoir changer d'UI plus tard sans réécrire le cœur.
- **Moteur HeyGen = Digital Twin** (le moins cher, ~0,0167 $/s), reels courts
  **15-30 s**, quelques vidéos/semaine.
- **HeyGen en factice d'abord** : on branche la vraie API quand la clé + l'avatar
  sont prêts. Le reste de l'app tourne sans.

## Le flux

```
Idées de script (Claude + base du bot)  →  elle édite le script
        →  bouton "Générer"  →  HeyGen (son avatar)  →  suivi du statut
        →  téléchargement de la vidéo dans l'app
```

Génération **à la chaîne** possible (plusieurs scripts en file).

## Architecture (dossier `studio/`)

```
studio/
 ├── app.py       interface Streamlit (login + pages)
 ├── script.py    Claude propose / rédige le script (réutilise la base du bot)
 ├── heygen.py    appel HeyGen + polling  (FACTICE pour l'instant)
 └── budget.py    compteur + plafond par cliente
clients/<id>/      config partagée bot + studio (base, avatar, budget)
```

## Non-négociables

- **Garde-fou budget** par cliente : compteur des secondes générées + jauge
  visible + **alerte** au dépassement d'un seuil + **plafond dur** (nb max de
  vidéos/jour) comme filet anti-boucle.
- **Clés API côté serveur** uniquement.
- **Mention « contenu généré avec un avatar IA »** sur les vidéos : obligatoire,
  pas optionnel (confiance + AI Act européen).

## À valider AVANT de construire l'app (go / no-go)

**Test contenu manuel** : créer 1 Digital Twin, générer 2-3 reels à la main,
et vérifier avec elle qu'ils sont **assez bons pour être postés**. Ne pas bâtir
tout le pipeline pour du contenu qu'elle ne publierait pas. (~30 $ HeyGen, 1 aprem.)

## 💡 Synergie à exploiter

Logger les **questions fréquentes reçues par le bot en DM** → l'app propose des
idées de reels qui **répondent aux vraies questions de son audience**. Le bot
nourrit le contenu : les deux modules forment une boucle.

## Reste à décider / vérifier

- **Nb d'avatars par plan HeyGen** (impact direct sur la marge en multi-client).
- **Auth** : `streamlit-authenticator` (user/mot de passe) pour commencer, ou
  auth native Streamlit (OIDC « login Google ») pour ne pas gérer de mots de passe.
- **Publication** : manuelle assistée en V1 (Meta Business Suite) → automatisation
  plus tard (conformité Meta distincte, à ne pas précipiter).

## Coûts indicatifs (par cliente)

| Poste | Coût |
|---|---|
| HeyGen (abonnement web, création du Digital Twin) | ~24-29 $/mois |
| HeyGen API (génération vidéo) | 5-15 $/mois selon volume |
| Claude (génération de scripts) | quelques centimes/mois |
