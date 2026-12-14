# SPEC - Panier Protéiné (nom provisoire)

Version 0.1 - 30/11/2026

## 1. Vision

Un outil de décision ponctuel pour manger sain sans y penser : j'ai un besoin, j'ouvre l'appli, j'ai ma réponse en moins de 30 secondes, je la ferme.

Ce n'est pas un tracker : aucune saisie de ce que je mange, aucun historique nutritionnel, aucun compte.

## 2. Problème

Aujourd'hui, je choisis à l'instinct ou je demande des recettes à une IA. Avec une IA :

- je dois réécrire la même demande à chaque fois ("recettes pas chères, bonnes pour la santé", ce que j'ai dans le frigo) ;
- elle propose souvent la même chose ;
- aucune garantie sur la recette ni sur les valeurs nutritionnelles ;
- trop de texte ;
- rien derrière pour faire les courses.

## 3. Plus-value visée

| Problème | Réponse de l'appli |
|---|---|
| Saisie répétée | Filtres en quelques touches, derniers filtres mémorisés sur le téléphone |
| Toujours la même chose | Grande base de recettes variées + anti-répétition |
| Pas de garantie | Nutriments calculés depuis la table Ciqual (ANSES), pas générés |
| Trop de texte | 5 cartes courtes à swiper |
| Pas de courses | Liste de courses chiffrée générée à partir des recettes choisies |

## 4. Utilisateur

Une personne seule qui cuisine pour 1 portion, veut manger sain et pas cher, sans suivi ni objectif chiffré. Usage sur iPhone.

## 5. Définition de "sain"

Une recette n'entre dans la base que si elle respecte TOUS les critères :

- **Protéines** : au moins 18 g par portion (seuil à valider).
- **Nutri-Score** : A, B ou C, calculé sur la recette avec la version actuelle de l'algorithme (D et E exclus).
- **Peu transformé** : pas d'ingrédient ultra-transformé (NOVA 4), sauf exceptions listées (ex. sauce soja).

Pas de profil, pas de calories cibles, pas d'objectif prise de masse/sèche en v1.

## 6. Moments couverts en v1

### Moment A : "Qu'est-ce que je mange ce soir ?"

**Entrées (toutes optionnelles, en quelques touches)**

- Envie : type de cuisine ou de plat (asiatique, italien, mexicain, bowl, pâtes, soupe...).
- Frigo : section repliée par défaut, ingrédients ajoutés seulement si je l'ouvre.
- Budget maximum par portion.
- Équipement disponible (plaques, four, micro-ondes, airfryer...).
- Temps maximum.
- Je ne mange pas (mémorisé) : végétarien, sans porc, sans poisson ni fruits de mer, et les 14 allergènes réglementaires ; exclusion stricte.

**Sortie**

- 5 cartes recette présentées une par une, en pile : nom, temps, prix par portion, protéines, Nutri-Score, résumé d'une ligne.
- Deux modes, choisis en haut de l'écran Filtres ("Ce soir" par défaut, mémorisé) : en mode Ce soir, swipe à droite = "Je cuisine ça" (ouvre la fiche, rien n'est ajouté aux courses) ; en mode Mes courses, swipe à droite = garder (ajout à la liste de courses). Swipe à gauche = passer. Boutons équivalents sous la pile (accessibilité).
- Après la 5e carte : bilan des recettes gardées, accès aux courses, bouton "5 autres idées".
- "Voir la recette" sur une carte affiche les ingrédients (1 portion) et 5 à 10 étapes détaillées (quantités, feu ou température, durée, repère de cuisson), la durée de chaque étape et une astuce facultative ; quantités sous 15 g en mesures ménagères (pincée, c. à café, c. à soupe).

**Règles**

- Recettes déjà proposées récemment pénalisées (historique local de quelques jours).
- Si le frigo est renseigné, priorité aux recettes qui utilisent le plus d'ingrédients cochés.
- À priorité égale, ordre mélangé avec une graine du jour ; pile de 5 diverse (cuisine, source de protéines).

### Moment B : "Je fais les courses"

- Je choisis moi-même les recettes : swipe "garder" dans le moment A, ou bouton "Ajouter aux courses" sur la fiche recette.
- L'appli génère une liste unique : ingrédients agrégés, groupés par rayon, quantités pour 1 portion par recette.
- Total chiffré, en deux valeurs :
  - coût des portions (ce que je consomme) ;
  - coût d'achat (unités vendues en magasin, ex. paquet de 500 g).
- Je peux cocher ce que j'ai déjà pour le retirer de la liste et du total.

## 7. Hors périmètre v1 (non-objectifs)

- Snack post-séance (v2).
- Profil, calories, objectifs prise de masse/sèche.
- Suivi de ce que je mange, photos de repas.
- Suivi sportif, street workout, arbre de progression.
- Compte utilisateur, synchronisation entre appareils.
- Repas CROUS ou restaurant.
- Toute API payante, toute génération par IA à l'exécution.

## 8. Données

### Recettes

- Objectif v1 : environ 500 recettes très variées (cuisines du monde, types de plats), avec un quota minimum par cuisine et par type de plat pour garantir la diversité.
- Variété suivie dans le rapport (section `variete`, jamais un rejet) : au moins 6 recettes par source de protéines principale suivie, au moins 8 recettes en 15 min ou moins, au moins 15 recettes végétariennes, objectifs de budget tenus.
- Production hors ligne : Claude Code génère des recettes au format JSON strict (schéma défini), l'exécution de l'appli reste 100 % déterministe.
- Validation automatique (CI) de chaque recette :
  - schéma JSON valide ;
  - chaque ingrédient relié à un aliment Ciqual ;
  - critères "sain" de la section 5 respectés ;
  - prix calculable : avertissement, pas rejet (coût par portion marqué incomplet) ;
  - quantités plausibles (bornes par ingrédient pour 1 portion) : avertissement, pas rejet ;
  - pas de doublon (similarité des listes d'ingrédients).
- Pas de validation humaine. En remplacement :
  - passe de relecture automatique hors ligne par Claude Code (faisabilité, cohérence des étapes et du temps, goût), recette rejetée ou corrigée ;
  - bouton "Masquer cette recette" dans l'appli (stocké localement) pour écarter une recette ratée découverte à l'usage.

### Nutrition

- Table Ciqual (ANSES) : nutriments par ingrédient, agrégés par portion.
- Nutri-Score calculé par le code à partir de ces nutriments.

### Prix

- Source principale : Open Prices (Open Food Facts) ; prix médian par ingrédient sur des produits équivalents.
- Repli : prix moyen saisi à la main quand Open Prices ne couvre pas l'ingrédient.
- Rafraîchissement périodique automatique.
- Chaque prix porte sa source et sa date.
- Fichier `data/prix.json` : prix, unité de vente et masse utile par ingrédient ; mis à jour par `python -m pipeline.open_prices`, les prix manuels y sont saisis à la main et préservés.
- Coût par portion de chaque recette dans `recettes.json` ; prix absent ou de plus de 12 mois : avertissement dans le rapport, jamais de prix inventé.

## 9. Choix techniques proposés

Tout est précalculé, donc pas besoin de serveur applicatif :

- **Pipeline de données (Python)** : génération et validation des recettes, liaison à Ciqual, calcul Nutri-Score, récupération des prix ; produit des fichiers JSON.
- **Front** : PWA statique installée sur l'écran d'accueil de l'iPhone ; filtrage et recommandation côté client.
- **Hébergement gratuit** : GitHub Pages ou équivalent.
- **Stockage local** : derniers filtres, historique anti-répétition, liste de courses. Installer la PWA sur l'écran d'accueil évite que Safari efface ces données.
- **Qualité** : ruff, mypy, pre-commit, tests, CI (validation des données incluse).

La partie data/ML en production se trouve dans le pipeline : données versionnées, validations automatiques, rafraîchissement planifié des prix. La recommandation peut évoluer plus tard vers un modèle.

## 10. Critères de succès

- En moins de 30 s depuis l'ouverture, je sais ce que je mange ce soir.
- Sur une semaine d'usage, pas de sensation de répétition.
- Total de la liste de courses à +/- 20 % du ticket réel (à mesurer sur quelques courses).

## 11. Questions ouvertes

- Couverture réelle d'Open Prices pour Leclerc et Lidl près de chez moi : à vérifier avant de coder le moment B.
- Seuil de protéines par portion : 18 g, à réévaluer en phase de test.
- Swipe "garder" sert à la fois à "je mange ça ce soir" et à "je l'ajoute aux courses" : à vérifier en test si ces deux intentions doivent être séparées.
- Nom définitif de l'appli.

## 12. Journal des décisions

Une ligne par décision : date, décision, raison. Une règle ne change qu'avec une entrée ici.

| Date | Décision | Raison |
|---|---|---|
| 30/11/2026 | Seuil protéines abaissé de 20 g à 18 g par portion | Ne pas perdre trop de recettes |
| 30/11/2026 | Nutri-Score C accepté (A, B ou C ; D et E exclus) | Ne pas perdre trop de recettes |
| 30/11/2026 | Quantités hors bornes : avertissement au lieu d'un rejet | Ne pas perdre trop de recettes |
| 30/11/2026 | Quantités des recettes dans l'état d'achat (cru, sec), en g ou en pièces, avec rendement de cuisson par ingrédient | Liste de courses et prix directs ; masse du plat cuit correcte pour le Nutri-Score pour 100 g |
| 30/11/2026 | Valeur absente de Ciqual : rejet pour une composante négative du Nutri-Score (sauf absence justifiée), 0 avec avertissement pour fibres et protéines | Une absence ne peut pas améliorer le score à tort |
| 30/11/2026 | Table Ciqual 2020 (archive Zenodo) utilisée, site Ciqual en maintenance | Provisoire : passer à la version actuelle (recherche.data.gouv) dès que possible |
| 30/11/2026 | Plafond protéines viande rouge du Nutri-Score (2 points) appliqué dès qu'un ingrédient de viande rouge figure dans la recette, même minoritaire | Ne pas favoriser les plats de boeuf ; préférence pour la volaille |
| 30/11/2026 | Composante fruits, légumes et légumineuses : liste Eurocode du calculateur officiel (légumes hors pommes de terre, fruits, légumineuses ; ni fruits à coque, ni huiles, ni céréales) ; en cas de doute, ingrédient non compté | Source officielle ; un doute ne doit pas améliorer le score |
| 30/11/2026 | Valeurs arrondies à 2 décimales avant comparaison aux seuils (grilles Nutri-Score, seuil de protéines) | Un bruit de calcul flottant ne doit pas faire changer de classe |
| 30/11/2026 | Ingrédient inconnu ou pas encore relié à Ciqual : recette rejetée, ingrédient listé dans le rapport (à ajouter ou à relier) avec les recettes bloquées | Aucun nutriment inventé, sans perdre la recette |
| 30/11/2026 | Valeur Ciqual "traces" comptée 0, "< x" comptée x | Prudent pour les composantes négatives du Nutri-Score |
| 30/11/2026 | Rendements de cuisson laissés à 1 tant qu'aucune source n'est établie | Le Nutri-Score n'est qu'une métrique : une précision moyenne suffit |
| 30/11/2026 | Énergie absente de Ciqual : calculée par le code depuis protéines, glucides, lipides, fibres (et polyols, alcool, acides organiques s'ils sont renseignés) avec les coefficients de l'annexe XIV du règlement (UE) 1169/2011, signalée en avertissement ; rejet si un de ces 4 nutriments manque | 888 aliments sur 3 186 sans énergie dans Ciqual 2020 (dont lentilles sèches) ; calcul vérifié sur 2 182 aliments : écart médian 0,2 %, 88 % à moins de 2 % |
| 30/11/2026 | Table Ciqual 2020 en français (même contenu que la version anglaise, vérifié cellule par cellule) | Noms d'aliments lisibles pour relier les ingrédients |
| 30/11/2026 | Rendement de cuisson calculé depuis Ciqual : matière sèche de l'aliment cru / matière sèche de l'aliment cuit correspondant (`code_ciqual_cuit`), pour les féculents, légumineuses sèches, viandes et poissons ; remplace le rendement à 1 | Masse du plat réaliste pour le Nutri-Score pour 100 g, valeur produite par le code et traçable ; contrôle par le rapport des protéines cohérent (riz 2,72, pâtes complètes 2,74, lentilles 2,6, poulet 0,77, cabillaud 0,84) |
| 30/11/2026 | Crevettes : pas de rendement (1) | Paire Ciqual crue/cuite incohérente (rendement 1,02 : échantillons différents, crevettes vendues cuites) |
| 30/11/2026 | Eau et bouillon qui restent dans le plat listés comme ingrédients ; l'eau de cuisson égouttée (pâtes, riz, lentilles en salade) n'est pas listée, le rendement la couvre ; un ingrédient cuit dans le liquide listé (`dans_le_liquide`) n'a pas de rendement ; évaporation ignorée | L'eau absorbée n'est comptée qu'une fois ; limite connue : l'évaporation ignorée surestime un peu la masse des soupes et plats mijotés |
| 30/11/2026 | Bouillon classé NOVA 3 : bouillon de légumes bio sans exhausteur de goût (Ciqual 25948, déshydraté reconstitué), quantité en bouillon reconstitué | Les cubes courants sont NOVA 4 ; le type de bouillon devra figurer dans la liste de courses |
| 30/11/2026 | Prix : médiane Open Prices sur 12 mois, dans l'unité utile (kg, L ou pièce), hors promotions ; médiane Leclerc si au moins 10 prix Leclerc, sinon médiane France | Sondage du 29/11/2026 (data/generees/sondage_prix.json) : 30 ingrédients sur 46 ont au moins 30 prix et une dispersion p90/p10 au plus 4 |
| 30/11/2026 | Lidl abandonné comme source de prix | Quasiment absent d'Open Prices : 574 prix en France sur 12 mois, au plus 11 par ingrédient |
| 30/11/2026 | Ingrédients peu couverts ou trop dispersés : prix Open Prices contrôlé ou remplacé par un relevé manuel s'ils pèsent dans le panier ; sel et épices : médiane acceptée (coût par portion négligeable) ; escalope de dinde : prix manuel | Moins de 30 prix ou p90/p10 au-dessus de 4 pour 15 ingrédients ; 7 prix seulement pour la dinde |
| 30/11/2026 | Conversions saisies à la main avec leur source : égoutté / net des conserves, jus par citron, bouillon par cube, poids d'une pièce (laitue, avocat, concombre), prix d'une botte de coriandre | Unité de vente différente de l'unité des recettes |
| 30/11/2026 | Prix non calculable (prix absent, conversion manquante) : avertissement et coût par portion marqué incomplet, pas rejet ; remplace "prix calculable" dans les validations | Un prix manquant ne rend pas une recette moins saine ; aucun prix inventé pour combler |
| 30/11/2026 | Prix de plus de 12 mois utilisé, avec un avertissement | Un prix ancien vaut mieux qu'aucun ; le rapport le signale pour un relevé |
| 30/11/2026 | Moins de 10 prix hors promotion dans l'unité retenue : pas de prix Open Prices, prix manuel attendu | Médiane trop fragile ; cas de l'escalope de dinde (7 prix) |
| 30/11/2026 | Conserves (thon, pois chiches, haricots rouges, maïs) toujours `a_controler` | La quantité produit d'Open Food Facts mélange poids net et poids égoutté |
| 30/11/2026 | Unité de vente : format emballé le plus courant dans l'unité du prix, s'il compte au moins 3 produits distincts ; sinon vrac (au poids ou à la pièce) ; sinon à saisir à la main ; oeufs comptés en pièces | Un format vu sur un seul produit n'est pas représentatif (ail 19 g, riz 220 g avec la préférence Leclerc, abandonnée) |
| 30/11/2026 | Masses utiles par unité de prix : thon 700 g égoutté par kg net, pois chiches 660, haricots rouges 625, maïs 950 ; huile d'olive 915 g/L (Codex CXS 33-1981), sauce soja 1 100 g/L ; bouillon 50 kg reconstitué par kg de cubes ; citron 300 g de jus par kg ; concombre 350 g, avocat 100 g de chair, laitue 300 g par pièce | Sources dans data/prix.json ; sauce soja, citron et laitue : confiance faible |
| 30/11/2026 | Sélection des produits Open Prices resserrée après relevé des 10 produits principaux par ingrédient : exclusions par nom (précuits, plats, formes sèches, premium aromatisés) et taille de produit minimale ou maximale (riz 400 g, pommes de terre 1 kg, oignon 250 g, tomate 250 g, ail et gingembre 100 g, maïs 200 g ; poulet 1 kg au plus) ; les 10 produits principaux restent visibles dans data/generees/sondage_prix.json | Formes différentes mélangées : riz en doypack précuit 220 g, pommes de terre grenaille et sarladaise, poulets entiers, coriandre sèche en pots de 3 à 12 g ; riz 4,54 -> 2,55 EUR/kg, pommes de terre (Open Prices) 5,92 -> environ 2,2 EUR/kg |
| 30/11/2026 | Prix daté par la date du relevé le plus récent et la date médiane des relevés ; la péremption (plus de 12 mois) se juge sur le relevé le plus récent | La fin de période ne disait pas l'âge réel des prix |
| 30/11/2026 | Prix manuel : référence obligatoire (d'où vient la valeur) | Traçabilité ; un prix manuel sans source n'est pas défendable |
| 30/11/2026 | Prix manuels : pommes de terre 1,97 EUR/kg (INSEE, série 000641360, octobre 2026) ; escalope de dinde 13,81 EUR/kg (Kantar pour FranceAgriMer, 2023, signalé périmé jusqu'à un relevé récent) ; coriandre fraîche 2,00 EUR la botte d'environ 20 g (vente en ligne, 30/11/2026) | Open Prices : grenaille et plats préparés pour la pomme de terre, 6 prix pour la dinde, uniquement de la coriandre sèche |
| 30/11/2026 | Fourchette de prix plausible par ingrédient (`prix_kg_plausible`, euros par kg tel que compté dans les recettes : égoutté, chair, jus...), saisie à la main dans le référentiel ; prix hors fourchette signalé dans le rapport, pas de rejet | Garde-fou contre les prix aberrants ; fourchettes larges, ordres de grandeur du commerce de détail, à relire |
| 04/12/2026 | Escalope de dinde : prix moyen national gardé (13,81 EUR/kg, Kantar pour FranceAgriMer, 2023), toujours signalé périmé | Aucune moyenne nationale plus récente trouvée avec une source vérifiable ; Open Prices sous 10 prix |
| 04/12/2026 | Prix manuels et prix Open Prices mis à jour plus tard par des relevés en magasin lors des courses | Relevé réel plus fiable qu'une moyenne ; les avertissements du rapport disent quoi relever |
| 04/12/2026 | Table Ciqual 2025 (recherche.data.gouv, doi:10.57745/RDMHWY, fichier du 03/11/2025, Etalab 2.0) remplace Ciqual 2020 ; en-têtes comparés sans blancs ni "/" (Ciqual 2025 les coupe par des retours à la ligne) ; codes disparus remplacés : riz basmati cuit 9120 -> 9125 (Riz basmati, cuit, sans sel ajouté), tomate crue 20047 -> 20385 (Tomate sans précision, crue, aliment moyen) | Version actuelle de la table ; 20 recettes toujours validées, aucune lettre Nutri-Score changée ; pâtes complètes cuites à 54,3 g d'eau pour 100 g (67,5 en 2020) : rendement 2,74 -> 1,95, masse des plats de pâtes en baisse |
| 04/12/2026 | Objectifs de budget : coût médian <= 2,50 EUR par portion ; au moins 40 % des recettes <= 2 EUR ; au plus 15 % au-dessus de 4 EUR ; suivis dans le rapport (section budget), jamais un motif de rejet ; recette au coût incomplet hors statistiques | L'appli promet des recettes pas chères ; aujourd'hui 2/20 sous 2 EUR |
| 04/12/2026 | Source de protéines d'une recette : ingrédient qui apporte au moins 30 % des protéines du plat, calculé depuis Ciqual ; part du coût des sources dans le rapport | Un seuil en g/100 g exclut poulet, poisson, oeufs et tofu (eau) ; un seuil en % d'énergie inclut brocoli et épinards |
| 04/12/2026 | Baisse du coût : les ingrédients hors protéines peuvent être modifiés si le plat reste appétissant (tomate fraîche gardée dans les salades), jamais supprimés si le plat ne tient pas sans ; coriandre gardée | Le coût ne vient pas que des protéines (20 à 77 % selon les recettes) ; un plat moins cher mais triste ne sera pas cuisiné |
| 04/12/2026 | Coriandre fraîche : prix actuel (petit producteur, 2 EUR les 20 g) marqué à remplacer par un relevé en magasin et signalé dans le rapport | Source non représentative du prix en grande surface |
| 04/12/2026 | Pas de skyr dans le référentiel | Le fromage blanc du référentiel joue le même rôle et coûte moins cher ; skyr absent de Ciqual 2025 |
| 04/12/2026 | Épinards et brocoli surgelés ajoutés au référentiel | Épinards frais à 0,74 EUR par portion dans deux recettes ; surgelés moins chers et toute l'année |
| 04/12/2026 | Haut de cuisse de poulet : uniquement désossé (Ciqual 36019, viande crue) ; code cuit 36006 (cuisse, viande rôtie) signalé comme approximation | Os et peau fausseraient la masse utile et les nutriments ; Ciqual n'a pas de haut de cuisse cuit |
| 04/12/2026 | Poisson blanc bon marché : colin d'Alaska surgelé (Ciqual 26006, cru) plutôt que cabillaud surgelé ; aliment cuit pour le rendement : lieu noir cuit (26015), signalé comme approximation | 12,03 EUR/kg sur Open Prices (28 prix Leclerc) contre 23,20 pour le cabillaud ; Ciqual n'a pas de colin d'Alaska cuit, le lieu noir est le poisson maigre cuit le plus proche |
| 04/12/2026 | Épinards surgelés reliés aux épinards crus (Ciqual 20059), signalé comme approximation | Ciqual n'a pas d'épinards surgelés ; blanchis avant surgélation, teneur en eau proche du cru |
| 04/12/2026 | Budget : seuil bas des tranches et de l'objectif porté de 2 à 2,50 EUR ; tranches <= 2,50, <= 3, <= 4, > 4 EUR ; objectif : au moins 40 % des recettes <= 2,50 EUR (médiane <= 2,50 EUR et au plus 15 % > 4 EUR inchangés) ; remplace l'objectif "40 % <= 2 EUR" | Décision de l'utilisateur ; l'objectif à 2 EUR était atteint (8/20), avec quelques centimes de marge (deux recettes à 1,98 et 1,99 EUR) |
| 04/12/2026 | Haut de cuisse de poulet désossé non ajouté au référentiel | Pas moins cher que le filet (environ 12,30 EUR/kg désossé sans peau, comme le filet) ; aucun prix Open Prices pour le désossé |
| 04/12/2026 | Pas d'ingrédient "crevettes surgelées" distinct | Les crevettes du référentiel sont déjà crues, décortiquées et rangées en surgelés ; moins de 10 prix Open Prices pour les seules crevettes crues surgelées |
| 04/12/2026 | Coriandre fraîche gardée à 100 EUR/kg (botte de 20 g à 2 EUR), à contrôler jusqu'à un relevé en magasin | Les barquettes de grande surface (11 g, environ 1,32 EUR chez Leclerc) ne sont pas moins chères au kg |
| 04/12/2026 | Une recette peut se passer de viande : c'est l'apport en protéines qui compte (seuil de 18 g inchangé) | Baisse du coût par des sources végétales ou des oeufs (chili, couscous, riz sauté) |
| 04/12/2026 | Objectif "au moins 40 % des recettes <= 2,50 EUR" remplacé par "au moins 25 % des recettes <= 2 EUR" (médiane <= 2,50 EUR et au plus 15 % > 4 EUR inchangés ; tranches du rapport inchangées : <= 2,50, <= 3, <= 4, > 4 EUR) | Redondant avec la médiane <= 2,50 EUR, qui impose déjà la moitié des recettes <= 2,50 EUR ; un objectif à 2 EUR garde des recettes vraiment pas chères |
| 04/12/2026 | Nom d'une pièce dans le référentiel : `nom_piece` {"singulier", "pluriel"}, unité naturelle comprise ("gousse d'ail"), obligatoire avec `poids_piece_g` et interdit sans ; affichage "3 oeufs", pluriel à partir de 2, demi et quart en "1/2 poivron", "1/4 oignon" (barre oblique simple) | Quantités lisibles dans l'appli sans règle de pluriel devinée par le code |
| 11/12/2026 | Ordre des cartes : à priorité égale (frigo, vue ou non, date de vue), mélange déterministe avec la date locale du jour comme graine, au lieu de l'ordre des identifiants ; pile de 5 composée sans répéter une cuisine ni une source de protéines (ingrédient qui apporte au moins 30 % des protéines, exporté par le pipeline) s'il reste une autre candidate du même palier de priorité ; la diversité ne fait jamais passer une recette devant une recette d'un palier plus prioritaire ; choix glouton, pas toujours optimal | L'ordre alphabétique enchaînait les bowls et les recettes les plus chères ; même pile toute la journée, autre ordre le lendemain |
| 11/12/2026 | Licences : code, recettes et référentiel sous MIT ; prix et sorties du pipeline (dont `app/data/recettes.json`) sous ODbL 1.0, dérivés d'Open Prices ; extrait Ciqual 2025 sous Licence Ouverte 2.0 (Etalab), avec attribution ; polices sous OFL 1.1 ; détail dans `data/LICENCE.md` | Dépôt public : l'ODbL impose le partage à l'identique des bases dérivées des prix, la Licence Ouverte impose de citer l'Anses et la date de mise à jour |
| 11/12/2026 | Navigation par l'historique du navigateur : chaque changement d'écran ajoute une entrée (le même écran redessiné la remplace) ; le retour du système et les boutons retour de l'appli remontent les écrans (fiche -> pile au même endroit -> filtres) ; position de défilement gardée par entrée ; depuis l'écran Filtres, le retour quitte l'appli normalement, sans entrée de garde | Retour naturel sur mobile ; bloquer la sortie piège l'utilisateur, et Chrome ignore les entrées d'historique créées sans geste de l'utilisateur |
| 11/12/2026 | Lisibilité : texte à 14 px minimum (13 px pour les mentions légales), contraste AA d'au moins 4,5:1 pour chaque paire texte / fond, hauteur de ligne 1,5 pour le corps (1,4 à 1,5 pour listes et étapes) ; pastille Nutri-Score E assombrie (#C84B1C) ; contrôlé par les tests de app/tests/style.test.js | Texte secondaire trop petit (11 à 13 px) ; seule la pastille E (blanc sur #D9531E, 4,0:1) était sous le seuil AA |
| 11/12/2026 | Toast effacé à chaque changement d'écran ; un message lié à un retour (recette masquée) s'affiche sur l'écran atteint | Un message ne doit pas survivre à l'écran qui l'a produit |
| 11/12/2026 | Puces d'envie : puce "Tout" en tête de chaque groupe, sélectionnée quand le groupe est vide (la choisir vide le groupe, choisir une autre puce la désélectionne) ; nombre de recettes sur chaque puce, calculé comme si elle était seule choisie dans son groupe, compte tenu des autres filtres (autre groupe, budget, temps, équipement, recettes masquées) ; puce à 0 masquée, sauf si elle est sélectionnée ; libellé au-dessus de chaque rangée ("Cuisine", "Type de plat") ; la rangée défile jusqu'à la puce touchée si elle n'est pas entièrement visible, et à l'ouverture de l'écran Filtres jusqu'à sa première puce sélectionnée (sans animation) | On voit d'avance ce que donne un choix ; une puce sélectionnée doit rester visible pour pouvoir la désélectionner |
| 11/12/2026 | Écran Pile : boutons Garder / Passer ancrés juste au-dessus de la barre de navigation, la carte prend la hauteur restante ; bandeau photo de la carte réduit à une ligne (cuisine) tant que la recette n'a pas de photo | Boutons dans la zone du pouce, pas de vide sous les boutons ; pas de grand bloc vide en attendant les photos |
| 11/12/2026 | Étiquettes de chaque ingrédient du référentiel, saisies à la main : régimes (viande, volaille, porc, poisson, fruits_de_mer, oeuf, produit_laitier) et allergènes (les 14 de l'annexe II du règlement (UE) 1169/2011) ; champs obligatoires (liste vide = aucune étiquette), valeur inconnue ou doublon = référentiel refusé ; justification obligatoire hors produit frais brut (rayons fruits et légumes, boucherie, poissonnerie et eau exceptés) ; cohérence contrôlée par le code : poisson <=> poissons, oeuf => oeufs, allergène oeufs => oeuf ou produit laitier, produit laitier => lait, crustacés ou mollusques => fruits_de_mer, porc => viande, poissonnerie => poisson ou fruits_de_mer | Exclusions fiables, traçables et vérifiées ; NOVA ne suffit pas à repérer les produits transformés (pâtes, semoule, curry en NOVA 1) |
| 11/12/2026 | Traces ("peut contenir") non étiquetées ; mention dans l'appli, sur les filtres et les fiches : "Les traces ("peut contenir") ne sont pas prises en compte. Vérifiez toujours les étiquettes des produits." | Les traces dépendent de la marque ; l'utilisateur doit le savoir |
| 11/12/2026 | Régimes proposés : végétarien (exclut viande, volaille, porc, poisson, fruits de mer), sans porc, sans poisson ni fruits de mer ; pas de régime végétalien ni d'étiquette miel. Présure animale : pas d'étiquette, les fromages comptent comme végétariens (convention courante ; un végétarien strict l'éviterait). | Décision de l'utilisateur |
| 11/12/2026 | Étiquettes des produits transformés : parmesan lait et oeufs (lysozyme d'oeuf, E1105, dans le Grana Padano souvent vendu pour du parmesan) ; crevettes crues surgelées crustacés et sulfites (traitement contre le noircissement) ; bouillon de légumes céleri et gluten (blé fréquent dans les cubes) ; curry en poudre moutarde ; sauce soja soja et gluten ; pâtes et semoule gluten ; tofu soja | Par prudence, sur la composition courante de ces produits ; justification dans data/ingredients.json |
| 11/12/2026 | Exclusion stricte "Je ne mange pas" : une recette est exclue dès qu'un ingrédient porte une étiquette exclue ; recette sans étiquettes exclue dès qu'une exclusion est active ; s'applique à la pile et aux comptes des puces ; réglage mémorisé, valeurs inconnues ignorées ; ligne "Allergènes : ..." sur chaque fiche | Jamais "à peu près" pour un régime ou une allergie |
| 11/12/2026 | Deux modes choisis en haut de l'écran Filtres, "Ce soir" par défaut, mémorisé avec les filtres : Ce soir, glisser à droite ouvre directement la fiche (rien n'est ajouté aux courses ; "Ajouter aux courses" reste sur la fiche), la carte compte comme décidée et le retour reprend à la suivante, le bilan liste les recettes choisies ; Mes courses, glisser à droite ajoute aux courses (comportement d'avant) | Deux usages distincts : décider du repas du soir, ou préparer les courses de la semaine |
| 11/12/2026 | Liste de courses agrégée : quantités additionnées par ingrédient sur les recettes gardées ; même unité partout : unité gardée, sinon somme des masses en grammes ; groupée par rayon dans l'ordre du magasin (fruits et légumes, boucherie, poissonnerie, crèmerie, épicerie, conserves, surgelés, boulangerie), triée par nom ; eau du robinet exclue | Une ligne par produit à acheter, dans l'ordre du parcours en magasin |
| 11/12/2026 | Pièces : quantité utilisée et nombre entier à acheter, "3/4 poivron rouge (1 à acheter)" ; rien d'ajouté quand la somme est entière ("5 oeufs") | On achète des pièces entières |
| 11/12/2026 | Grammes de la liste de courses arrondis à l'affichage seulement : à 5 g sous 100 g (jamais 0), à 10 g à partir de 100 g, en kg avec une décimale à partir de 1 000 g ; coûts calculés sur les valeurs exactes | Lisible en magasin, sans fausser le coût |
| 11/12/2026 | Fond de placard : champ `placard` (booléen obligatoire) du référentiel, vrai pour le sel, l'huile d'olive, le cumin, le paprika, le curry, la sauce soja et le bouillon ; listés en fin de liste dans "À vérifier dans le placard", sans quantité ; leur coût reste dans le coût des portions | On les a souvent déjà ; critère dans les données, pas en dur dans l'appli |
| 11/12/2026 | Case "déjà chez moi" par ingrédient, mémorisée ; ligne cochée barrée sur place et retirée du total ; coches oubliées quand l'ingrédient sort de la liste ; total libellé "Coût des portions", somme des coûts des lignes non cochées, "(incomplet)" si l'une n'a pas de coût ; coût d'achat (unités vendues) pas encore affiché | SPEC moment B ; les tailles d'emballage ne sont pas encore dans les données de l'appli |
| 11/12/2026 | Ingrédients "partiels" comptés en article d'achat, en pièces : citron (jus d'un citron), avocat (chair), concombre, laitue ; `poids_piece_g` = masse utile d'une pièce dans l'état du code Ciqual (jus pressé, chair...) ; liste de courses "1/4 citron (1 à acheter)" ; coriandre (3 g d'une botte) et conserves (égoutté) restent en grammes, l'unité d'achat (botte, boîte) viendra avec le coût d'achat | On achète des citrons, pas du jus ; un tiers de botte ou de boîte n'est pas une quantité lisible |
| 11/12/2026 | Quantités en pièces : multiples de 1/4 ou de 1/3 uniquement, écrits 0.25, 0.33, 0.5, 0.67, 0.75... (tolérance 0,005) ; 0.33 et 0.67 lus comme 1/3 et 2/3 exacts par le pipeline ; toute autre décimale rejette la recette ; affichage "1/3 citron", "2/3 citron", "1 1/3 citron" ; somme de quarts et de tiers non ronde affichée en décimale | Trois tiers font une pièce entière, sans "0,99 citron" ; fractions lisibles en cuisine et en magasin |
| 11/12/2026 | Source du poids par pièce obligatoire (`source_poids_piece`, interdit sans `poids_piece_g`) ; valeurs : USDA FoodData Central SR Legacy, portion "medium" (oeuf : "large", 50 g sans coquille ; ail 3 g, carotte 61 g, poivron rouge 119 g, oignon 110 g, tomate 123 g, courgette 196 g, jus d'un citron 48 g, laitue 360 g "green leaf, 1 head", confiance faible) ; concombre 360 g et avocat 100 g de chair d'après des étiquettes (Open Prices), part de chair de l'avocat à contrôler ; carotte et poivron probablement plus gros en France, à contrôler par une pesée | Masse utile traçable ; avant : 100 g (carotte, oignon), 150 g (poivron), 5 g (ail), 120 g (tomate), 200 g (courgette) sans source ; 20 recettes toujours en A, coûts en légère baisse |
| 11/12/2026 | Prix à la pièce d'un ingrédient qui a un poids par pièce : pas de `masse_utile` dans data/prix.json, le poids par pièce du référentiel fait foi (contrôlé par un test) | Une même valeur écrite à un seul endroit |
| 11/12/2026 | Pas de quota de recettes végétariennes par source de protéines principale | Décision de l'utilisateur : on continue d'ajouter des recettes ; la diversité de la pile de 5 est déjà assurée à l'affichage |
| 11/12/2026 | Filtre Budget de l'appli : 3, 4 ou 5 EUR max par portion, ou sans limite (au lieu de 2,50, 3 et 4 EUR) ; un budget mémorisé qui n'est plus proposé revient à "sans limite" ; objectifs de budget du rapport inchangés | Décision de l'utilisateur : bornes plus naturelles pour un repas |
| 11/12/2026 | Coût visé au moins 0,30 EUR sous une borne du filtre Budget (3, 4, 5 EUR) : recette entre 2,71 et 3,00, 3,71 et 4,00, 4,71 et 5,00 EUR listée dans le rapport (`pres_d_une_borne`, objectif "aucune") ; information, jamais un rejet ; bornes du pipeline et de l'appli contrôlées identiques par un test ; objectifs médiane <= 2,50 EUR, au moins 25 % <= 2 EUR et au plus 15 % > 4 EUR gardés | Décision de l'utilisateur : une recette à 2,95 EUR sort du budget de 3 EUR à la première hausse de prix ; garder des recettes pas chères |
| 11/12/2026 | Fruits et légumes frais comptés en pièces avec un poids moyen sourcé, sauf épinards frais (feuilles au poids), gingembre et coriandre (aromates, quelques grammes) ; surgelés et conserves en grammes ; poids : pomme de terre 213 g, champignon de Paris 18 g (USDA, medium), patate douce 130 g (USDA, confiance faible, souvent plus grosse en France), brocoli 400 g (tête de 300 à 500 g, les-calories.com, confiance faible) ; contrôlé par un test | Décision de l'utilisateur : plus naturel de compter un légume frais en pièces |
| 11/12/2026 | Remplace la décision "coût visé au moins 0,30 EUR sous une borne" : objectif en moyenne, par tranche du filtre Budget (<= 3, 3 à 4, 4 à 5 EUR), coût moyen des recettes de la tranche au moins 0,30 EUR sous la borne (2,70, 3,70, 4,70 EUR) ; une recette isolée près d'une borne est permise ; rapport : section `tranches_filtre`, objectif `moyennes_sous_les_bornes` ; jamais un rejet | Décision de l'utilisateur : la plupart des recettes nettement sous la borne choisie, en moyenne |
| 11/12/2026 | Tortilla de blé souple acceptée (exception NOVA 4, Ciqual 7815, 40 g par tortilla d'après le paquet courant de 320 g pour 8, allergène gluten) | Décision de l'utilisateur : des wraps sans tortilla se limitent aux feuilles de laitue ; pas d'équivalent peu transformé courant en magasin |
| 11/12/2026 | Tortilla de blé : prix manuel provisoire 9,11 EUR/kg, médiane des 7 prix Open Prices hors promotion (3 produits nature de 240 à 370 g), sous le seuil de 10 prix, à contrôler et à remplacer par un relevé en magasin | Aucun prix de grande surface vérifiable trouvé (page e.leclerc inaccessible) ; une médiane fragile mais sourcée vaut mieux qu'un coût incomplet, qui sortirait les wraps du filtre Budget |
| 14/12/2026 | Objectifs de variété, suivis dans le rapport (section `variete`), jamais un rejet : au moins 6 recettes par source de protéines principale pour chacune des 12 sources suivies (poulet, dinde, oeuf, lentilles vertes, lentilles corail, pois chiches, haricots rouges, tofu, thon, saumon, colin, crevettes ; une source absente compte 0, une source hors liste est signalée) ; parmi les recettes végétariennes, aucune source principale au-dessus de 20 % ; au moins 8 recettes en 15 min ou moins (préparation + cuisson) ; au moins 15 recettes végétariennes et tous les objectifs de budget tenus. Source principale : ingrédient qui apporte la plus grande part des protéines du plat. Végétarienne : admise par le régime végétarien de l'appli. Remplace la décision du 11/12/2026 "pas de quota de recettes végétariennes par source de protéines principale" | Décision de l'utilisateur : sur 63 recettes, le poulet était la source de 14, lentilles vertes et oeuf de 7 végétariennes sur 30 chacun, 3 recettes en 15 min ou moins ; une répartition à peu près homogène s'obtient par un minimum par source, pas par un plafond |
| 14/12/2026 | Rééquilibrage : 6 recettes changent de source (riz sauté et bowl fajitas aux crevettes, colin tikka, salade thaï au tofu, salade grecque aux pois chiches et feta, oeufs rancheros aux haricots rouges à la place de l'omelette mexicaine) et 13 recettes sont ajoutées, dont 6 en 15 min ou moins ; 76 recettes : poulet 9, lentilles vertes 7, chacune des 10 autres sources 6 ; 37 végétariennes, aucune source au-dessus de 19 % ; 10 recettes en 15 min ou moins ; budget : médiane 2,49 EUR, 26 % <= 2 EUR, 3 % > 4 EUR | Atteindre les objectifs de variété sans assouplir aucune règle ; salade de saumon au riz plutôt qu'au quinoa (sucres absents de Ciqual pour le quinoa : rejet maintenu) ; poivron retiré des oeufs rancheros et tofu réduit à 130 g dans le bowl airfryer pour garder la médiane sous 2,50 EUR |
| 14/12/2026 | Étapes au format structuré (`version_schema` 2) : 6 à 10 étapes `{texte, duree_min facultative}` (entier >= 1, texte de 250 caractères au plus), champ `astuce` facultatif (200 caractères au plus) ; recette hors format rejetée ; une étape faite pendant une autre ("pendant ce temps") ne porte pas de durée ; somme des durées au-delà du temps total : avertissement dans le rapport, pas un rejet ; aucun contrôle automatique du feu ou de la température, estimés à la rédaction ; l'eau de cuisson des pâtes peut être reprise dans une étape sans être listée en ingrédient ; fiche de l'appli : durée sous chaque étape, encadré "Astuce" | Décision de l'utilisateur : étapes trop sommaires (3 à 5, sans repère de cuisson) ; une précision au gramme d'eau près n'est pas recherchée ; 76 recettes réécrites (6 à 8 étapes, une astuce chacune), ingrédients et nutriments inchangés |
| 14/12/2026 | Contrôle "étapes seules" : référence figée `data/reference/avant_etapes.json` (empreinte de chaque recette de `data/generees/recettes.json` au commit 995375b, avant la réécriture des étapes : ingrédients avec quantité, unité, masse et préparation, nutriments par portion, Nutri-Score, masse du plat ; ni étapes, ni astuce, ni coûts, qui suivent les prix) ; section `controle_etapes` du rapport : recettes comparées, ingrédients ou nutriments modifiés, recettes ajoutées ou retirées, `identiques` ; information, jamais un rejet ; section nulle sans fichier de référence | Prouver dans le rapport, et à chaque passage de la CI, que la réécriture des étapes n'a changé ni les ingrédients ni les nutriments : 76 recettes comparées, identiques |
| 14/12/2026 | Pas de part maximale par source : l'objectif "aucune source au-dessus de 20 % des recettes végétariennes" est retiré du rapport ; la répartition des végétariennes par source reste affichée à titre d'information ; remplace cette partie de la décision du 14/12/2026 sur les objectifs de variété | Décision de l'utilisateur : l'objectif est d'avoir assez de recettes par type (minimum par source), pas une proportion |
| 14/12/2026 | Mesures ménagères : quantité en grammes strictement sous 15 g affichée sur la fiche et dans les étapes en pincées ou cuillères, calculée par le code ; conversion par ingrédient dans le référentiel (`g_par_cuillere_a_cafe` et `source_cuillere`, l'un exige l'autre ; USDA FoodData Central SR Legacy : sel 6, huile d'olive 4,5, sauce soja 5,3, cumin 2,1 (graines entières, approximation pour le moulu), paprika 2,3, curry 2, gingembre 2, parmesan râpé 1,67, coriandre 0,33 g par c. à café) ; sans conversion, densité de l'eau (5 g par c. à café) avec un avertissement, jamais un rejet ; moins de 3/16 de c. à café : 1 ou 2 pincées (1 pincée = 1/16 de c. à café) ; jusqu'à 2,5 c. à café : c. à café au quart sous 1, à la demie au-delà ; ensuite c. à soupe (3 c. à café) à la demie ; dans les étapes, `{ingredient}` est remplacé par la quantité de la recette (mesure ménagère ou grammes), référence vers un ingrédient absent ou en pièces = rejet ; une quantité partielle s'écrit en mots ("la moitié de l'huile") ; grammes conservés pour tous les calculs ; liste de courses inchangée | Décision de l'utilisateur : "2 g de cumin" ne se mesure pas en cuisine ; une étape ne peut plus contredire la liste d'ingrédients |
| 14/12/2026 | Étapes : minimum 5 au lieu de 6 ; étapes de service sans contenu supprimées ("Servir aussitôt.", "Servir bien chaud."...), gardées quand elles disent avec quoi servir, comment dresser, ajoutent un ingrédient ou portent un conseil | Décision de l'utilisateur : une étape qui n'apporte rien allonge la fiche ; 11 étapes supprimées |
