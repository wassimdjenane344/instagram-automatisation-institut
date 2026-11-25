# Fiche Lusiderm — questions à poser à Caroline

Fiche concernée : `base_connaissances_lusiderm.json` (racine du dépôt), construite le
2026-11-25 à partir du site public lusiderm.fr uniquement. Rien n'y a été inventé :
chaque prix, durée et condition vient du site. Les points ci-dessous sont des trous
ou des contradictions du site, **non tranchés**. Pour chacun : ce que fait la fiche
en attendant (proposition par défaut) et le champ à modifier une fois la réponse connue.

Rappel : une information absente de la fiche fait **escalader** le bot, et toute
escalade **verrouille la conversation 24 h**. Chaque trou comblé, c'est une cliente qui
obtient sa réponse tout de suite.

## Informations pratiques absentes du site

1. **Moyens de paiement acceptés** (CB, espèces, chèque, paiement en plusieurs fois pour les packs ?)
   — Par défaut : « non précisés », le bot vérifie auprès de Caroline (testé : il ne répond ni oui ni non).
   — Champ : `institut.moyens_paiement`.
2. **Accès : stationnement, transports, étage, code**
   — Par défaut : « non précisé », le bot vérifie auprès de Caroline (testé).
   — Champ : `institut.acces`.
3. **Cartes cadeaux** : en propose-t-elle ?
   — Par défaut : rien dans la fiche, donc le bot vérifie auprès de Caroline.
   — Champ : ajouter une entrée dans `faq`.
4. **Lundi et dimanche fermés ?** Le site dit seulement « du mardi au samedi de 10h à 19h ».
   — Par défaut : lundi et dimanche « fermé » (testé : « Non, l'institut est fermé le lundi »).
   — Champ : `institut.horaires`.
5. **Congés et fermetures exceptionnelles** à annoncer ?
   — Par défaut : aucun. Le bot ne sait pas qu'elle est en congé.
   — Champ : `faq`, ou `institut.horaires` le moment venu.
6. **Un rendez-vous « point » ou consultation avant la séance est-il payant ?** Le site ne le dit pas.
   — Par défaut : rien dans la fiche, donc le bot vérifie auprès de Caroline.
   — Champ : `faq`.

## Prestations et tarifs

7. **Tailles de cicatrice (petite / moyenne / grande)** : comment les définit-elle (en cm) ?
   — Par défaut : le bot donne les trois grilles et précise que Caroline évalue la taille sur photo.
   — Champ : `description` des prestations « Amélioration des cicatrices » et « Peeling ».
8. **Durée affichée pour un pack** (ex. « pack 3 séances 2h10 ») : est-ce bien la durée d'UNE séance ?
   — Par défaut : oui, c'est la seule lecture possible. La description dit « Durée d'une séance : 2h10 ».
   — Champ : `duree_min` et `description` des packs.
9. **Peeling** : « Peeling Signature » (accueil, FAQ) ou « Peeling » (tarifs), est-ce la même prestation ?
   Et s'applique-t-il aux **vergetures** foncées ou seulement aux cicatrices ? (La page tarifs le range sous
   « Cicatrices et vergetures plus foncées que la peau ».)
   — Par défaut : une seule prestation « Peeling (appelé aussi Peeling Signature) », catégorie reprise telle
   quelle de la page tarifs ; la description parle de cicatrices.
   — Champ : prestations « Peeling, moyenne taille » / « Peeling, grande taille ».
10. **Tricopigmentation post-greffe** : un prix de départ ou une fourchette peuvent-ils être donnés ?
    — Par défaut : `prix_eur` et `duree_min` à `null`, le bot dit que Caroline établit le tarif et transmet (testé).
    — Champ : prestation « Tricopigmentation post-greffe capillaire ».
11. **« Prothèses mammaires en silicone »** (cité sur l'accueil, sans page ni tarif) : de quoi s'agit-il ?
    — Par défaut : entrée FAQ « l'institut travaille l'aréole après une chirurgie mammaire, y compris après
    une augmentation ; pour le reste, Caroline répond », avec transmission. ⚠️ Constaté en test : le bot ajoute
    de lui-même « nous ne posons pas de prothèses mammaires » (vrai pour un institut, mais non écrit sur le site).
    — Champ : `faq` (« Et pour les prothèses mammaires ? »).
12. **Tatouage aréole 3D dans un parcours d'affirmation de genre** : mêmes tarifs que « mastectomie simple /
    double » ? (La grille du site ne parle que de mastectomie.)
    — Par défaut : le bot dit que la prestation existe dans ce parcours, et transmet pour le tarif.
    — Champ : `description` des prestations « Tatouage aréole 3D ».
13. **Diagnostic en ligne gratuit** (« 1 minute, sans engagement ») : quel lien ? (Sur le site, il pointe vers « # ».)
    — Par défaut : absent de la fiche, le bot n'en parle pas.
    — Champ : `faq` (« Comment prendre rendez-vous ? » ou nouvelle entrée).

## Santé et contre-indications

14. **Chéloïdes** : la FAQ dit « nous ne travaillons pas », la page cicatrices dit « précaution particulière ».
    — Par défaut : « Caroline évalue au cas par cas », et le bot transmet (testé 2 fois sur 2).
    — Champ : `faq` (« Quelles cicatrices ne peuvent pas être travaillées ? »).
15. **Deux listes de contre-indications différentes** (FAQ, pages prestations) : laquelle fait foi ?
    — Par défaut : les deux sont reprises (FAQ vergetures et cicatrices ; entrée « situations qui demandent un délai
    ou une précaution » pour la liste des pages), en terminant toujours par « Caroline voit avec vous ».
    — Champ : `faq`.
16. **Mots-clés qui transmettent directement à Caroline, sans réponse de l'IA** : chimio, radiothérapie,
    Roaccutane, isotrétinoïne, anticoagulant, diabète, infection, suinte, saigne… (en plus des mots de réclamation
    habituels). Ces messages reçoivent la phrase fixe « Je transmets votre message à Caroline » et la
    conversation est verrouillée 24 h. Grossesse, allaitement et chéloïde n'y sont volontairement pas : l'IA
    peut ainsi rappeler ce que dit le site avant de transmettre. Liste à ajuster avec elle.
    — Champ : `regles_escalade.mots_cles_vers_humain`.
17. **Promesses du site** (« pas de retouche d'entretien », « plus lisse, moins visible », témoignages « quasiment
    invisible ») : le bot ne les reprend pas, et les nombres de séances sont donnés comme indicatifs. Est-ce
    qu'elle est d'accord ?
    — Champ : `ton_de_voix.a_eviter`, `faq` (« Combien de séances faut-il ? »).

## Rendez-vous et ton

18. **Prise de rendez-vous par le bot** : comme pour tous nos bots, il recueille la prestation et le créneau, puis
    transmet à Caroline, qui confirme. Le site propose aussi Booksy. Doit-il plutôt renvoyer vers Booksy ?
    Et **comment la cliente envoie-t-elle ses photos** (indispensables pour valider le RDV) : par DM, par mail ?
    — Par défaut : FAQ avec le lien Booksy + « échange par message » + téléphone ; photos « indispensables », sans canal précisé.
    — Champ : `faq` (« Faut-il prendre rendez-vous ? », « Faut-il envoyer des photos ? »).
19. **Phrase de présentation de l'assistante** (affichée au premier message, obligation de transparence IA) :
    « Bonjour, je suis l'assistante virtuelle de Lusiderm. Je réponds à vos questions et je transmets à Caroline
    tout ce qui demande son regard. »
    — Champ : `assistante_virtuelle.presentation`.
20. **Aucun emoji** (le site n'en met presque pas). ⚠️ Constaté : il en reste 2 réponses sur 22 (💛, 😊). Ils viennent
    des exemples écrits dans le prompt commun, pas de la fiche (voir le suivi).
    — Champ : `ton_de_voix.emojis`.
21. **Liste des prestations complète ?** Par défaut `prestations_liste_complete: false` : une prestation absente
    n'est jamais refusée, le bot transmet.
    — Champ : `prestations_liste_complete`.
