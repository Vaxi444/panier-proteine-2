"""Calcul des nutriments d'une recette à partir de la table Ciqual.

Hypothèse : la masse du plat est la somme des masses des ingrédients, chacun
pesé dans l'état (cru ou cuit) de son aliment Ciqual. L'eau perdue ou absorbée
à la cuisson n'est pas modélisée (voir le plan, point "masse du plat").
"""

from collections.abc import Mapping

from pipeline.modeles import (
    CHAMPS_NUTRIMENTS,
    AlimentCiqual,
    Ingredient,
    Nutriments,
    ProfilNutritionnel,
    Recette,
)


class ErreurNutrition(Exception):
    """Nutriments incalculables ; `erreurs` liste chaque cause."""

    def __init__(self, erreurs: list[str]) -> None:
        super().__init__("; ".join(erreurs))
        self.erreurs = erreurs


def calculer_profil(
    recette: Recette,
    referentiel: Mapping[str, Ingredient],
    table: Mapping[int, AlimentCiqual],
) -> ProfilNutritionnel:
    """Somme pondérée des valeurs Ciqual pour 1 portion, puis ramenée à 100 g."""
    erreurs: list[str] = []
    totaux = dict.fromkeys(CHAMPS_NUTRIMENTS, 0.0)
    masse = 0.0
    masse_flv = 0.0

    for ligne in recette.ingredients:
        ingredient = referentiel.get(ligne.ingredient)
        if ingredient is None:
            erreurs.append(f"{ligne.ingredient} : absent du référentiel d'ingrédients")
            continue
        aliment = table.get(ingredient.code_ciqual)
        if aliment is None:
            erreurs.append(
                f"{ingredient.id} : code {ingredient.code_ciqual} absent de la table Ciqual"
            )
            continue
        for champ in CHAMPS_NUTRIMENTS:
            valeur = aliment.pour_100g.get(champ)
            if valeur is None:
                erreurs.append(
                    f"{ingredient.id} (Ciqual {ingredient.code_ciqual}, {aliment.nom}) : "
                    f"valeur absente pour {champ}"
                )
                continue
            totaux[champ] += valeur * ligne.quantite_g / 100
        masse += ligne.quantite_g
        if ingredient.fruit_legume_legumineuse:
            masse_flv += ligne.quantite_g

    if erreurs:
        raise ErreurNutrition(erreurs)

    return ProfilNutritionnel(
        masse_g=masse,
        par_portion=Nutriments(**totaux),
        pour_100g=Nutriments(**{champ: totaux[champ] * 100 / masse for champ in totaux}),
        part_flv_pct=masse_flv * 100 / masse,
    )
