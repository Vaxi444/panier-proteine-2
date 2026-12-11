# CLAUDE.md - Panier Protéiné

Lire `SPEC.md` avant toute tâche : il fait foi sur le périmètre. Ce qui n'y est pas n'est pas à faire.

## Projet

Appli d'aide à la décision ponctuelle : "qu'est-ce que je mange ce soir" et "je fais les courses".
Recettes saines (protéines, Nutri-Score A/B/C, peu transformé), pour 1 portion, pas de suivi.

## Architecture

- `src/pipeline/` : pipeline Python qui produit les JSON de l'appli (recettes, nutriments, Nutri-Score, prix).
- `data/brutes/` : sources téléchargées (Ciqual, Open Prices), non versionnées.
- `data/recettes/` : recettes source au format JSON, une par fichier.
- `data/generees/` : sorties du pipeline lues par l'appli.
- `app/` : PWA statique, sans serveur. Toute la logique de recommandation tourne côté client.
- `tests/` : pytest.

## Commandes (Windows : toujours `python -m`, jamais `pip.exe`)

```
python -m pip install -e ".[dev]"
python -m pre_commit install
python -m pytest
python -m pre_commit run --all-files
```

## Règles de données (non négociables)

- Les nutriments viennent UNIQUEMENT de la table Ciqual, calculés par le code. Jamais de valeur nutritionnelle écrite à la main ou générée par un LLM.
- Le Nutri-Score est calculé par le code à partir de ces nutriments.
- Chaque prix porte sa source (`open_prices` ou `manuel`) et sa date.
- Une recette qui échoue à une validation est rejetée, jamais corrigée en silence.
- Quantités des recettes dans l'état d'achat (cru, sec), en `g` ou en `piece` (poids unitaire dans le référentiel), code Ciqual du même état. Le rendement de cuisson (masse du plat pour le Nutri-Score) est calculé par le code depuis l'aliment Ciqual cuit (`code_ciqual_cuit`, matière sèche constante). L'eau et le bouillon qui restent dans le plat sont des ingrédients ; un ingrédient cuit dans ce liquide porte `dans_le_liquide` (pas de rendement, l'eau n'est pas comptée deux fois).
- Valeur absente de Ciqual : composante négative du Nutri-Score = rejet, sauf `absences_a_zero` justifiée ; fibres et protéines = 0 avec avertissement.
- Aucune API payante, aucun appel LLM à l'exécution de l'appli.

## Conventions de code

- Tout en français : noms de variables, fonctions, commentaires, docs, messages de commit.
- Python typé, mypy strict ; ruff pour lint et format.
- Fonctions pures autant que possible ; les entrées/sorties fichiers restent en bordure.
- Pas de dépendance ajoutée sans le dire et la justifier.

## Façon de travailler

1. Pour une nouvelle fonctionnalité : proposer un plan court avant de coder.
2. Écrire les tests d'abord, les voir échouer, puis implémenter.
3. Petits pas : une fonctionnalité verticale à la fois, sur peu de données (20 recettes avant 500).
4. Avant de dire "fini" : `python -m pytest` et `python -m pre_commit run --all-files` passent.
5. Signaler franchement une approche bancale ou une valeur non défendable scientifiquement.
6. Ne jamais assouplir un critère de validation (seuils, lettres Nutri-Score, rejets) sans mon accord explicite. Si des recettes échouent, corriger les données ou me signaler le problème.
7. Toute décision de règle validée est ajoutée au journal des décisions de `SPEC.md` (section 12).
8. Réponds-moi toujours en français.

## Fichiers générés

- Guillemets droits, pas de tiret long, pas d'espace insécable, pas de caractère invisible.
- Aucune mention de Claude : pas de ligne Co-Authored-By, pas d'attribution dans les commits, commentaires ou fichiers.
