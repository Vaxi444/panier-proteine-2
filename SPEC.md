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

**Sortie**

- 5 cartes recette présentées une par une, en pile : nom, temps, prix par portion, protéines, Nutri-Score, résumé d'une ligne.
- Swipe à droite = garder (la recette est ajoutée à la liste de courses), swipe à gauche = passer. Boutons équivalents sous la pile (accessibilité).
- Après la 5e carte : bilan des recettes gardées, accès aux courses, bouton "5 autres idées".
- "Voir la recette" sur une carte affiche les ingrédients (1 portion) et des étapes courtes.

**Règles**

- Recettes déjà proposées récemment pénalisées (historique local de quelques jours).
- Si le frigo est renseigné, priorité aux recettes qui utilisent le plus d'ingrédients cochés.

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
- Production hors ligne : Claude Code génère des recettes au format JSON strict (schéma défini), l'exécution de l'appli reste 100 % déterministe.
- Validation automatique (CI) de chaque recette :
  - schéma JSON valide ;
  - chaque ingrédient relié à un aliment Ciqual ;
  - critères "sain" de la section 5 respectés ;
  - prix calculable ;
  - quantités plausibles (bornes par ingrédient pour 1 portion) ;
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
