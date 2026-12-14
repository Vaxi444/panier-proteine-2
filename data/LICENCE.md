# Licences des données

Le code du dépôt est sous licence MIT (`LICENSE` à la racine). Les données suivent
les licences de leurs sources, détaillées ici.

| Fichiers | Contenu | Licence |
|---|---|---|
| `data/recettes/`, `data/ingredients.json` | Recettes et référentiel d'ingrédients écrits pour ce projet | MIT, comme le code |
| `data/prix.json` | Prix dérivés d'Open Prices (médianes, unités de vente) et relevés manuels | ODbL 1.0 |
| `data/generees/recettes.json`, `data/generees/rapport.json`, `data/generees/sondage_prix.json`, `app/data/recettes.json`, `data/reference/avant_etapes.json` | Sorties du pipeline : prix et coûts dérivés d'Open Prices, nutriments calculés depuis Ciqual | ODbL 1.0 (attribution Ciqual ci-dessous) |
| `data/generees/ciqual.json` | Extrait de la table Ciqual 2025 | Licence Ouverte / Open Licence 2.0 (Etalab) |
| `app/fonts/` | Polices Inter et Space Grotesk | SIL Open Font License 1.1 (`app/fonts/OFL-Inter.txt`, `app/fonts/OFL-SpaceGrotesk.txt`) |

Les sources brutes téléchargées (`data/brutes/`) ne sont pas versionnées.

## Open Prices (prix)

Contient des informations issues d'Open Prices (Open Food Facts),
https://prices.openfoodfacts.org, mises à disposition sous la licence Open Database
License (ODbL) 1.0 : https://opendatacommons.org/licenses/odbl/1-0/.

Les bases dérivées listées ci-dessus sont elles aussi diffusées sous ODbL 1.0
(partage à l'identique) : toute base de données qui les réutilise ou les adapte doit
être diffusée sous la même licence, avec cette attribution. Les prix manuels portent
leur propre source dans `data/prix.json` (champ `reference`).

## Ciqual (nutriments)

Anses. 2025. Table de composition nutritionnelle des aliments Ciqual 2025.
Recherche Data Gouv, https://doi.org/10.57745/RDMHWY. Fichier
"Table Ciqual 2025_FR_2025_11_03.xlsx", dernière mise à jour du 03/11/2025.

Réutilisé sous la Licence Ouverte / Open Licence version 2.0 (Etalab) :
https://www.etalab.gouv.fr/licence-ouverte-open-licence/. Les nutriments des recettes
et le Nutri-Score sont calculés par le code du pipeline à partir de cet extrait ;
l'Anses n'a ni produit ni validé ces calculs.

## Polices

Inter (The Inter Project Authors) et Space Grotesk (The Space Grotesk Project Authors),
sous SIL Open Font License 1.1 ; textes complets dans `app/fonts/`.
