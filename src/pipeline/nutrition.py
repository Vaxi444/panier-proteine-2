"""Calcul des nutriments d'une recette à partir de la table Ciqual.

Les quantités sont dans l'état d'achat (cru, sec...), comme l'aliment Ciqual
associé : les nutriments par portion sont la somme des ingrédients. La masse du
plat cuit, base du "pour 100 g" du Nutri-Score, est estimée avec le rendement
de cuisson de chaque ingrédient : rapport des matières sèches de l'aliment Ciqual
cru et de l'aliment cuit correspondant (`code_ciqual_cuit`), en supposant la
matière sèche conservée à la cuisson. Un ingrédient cuit dans un liquide listé
dans la recette (`dans_le_liquide`) garde sa masse : l'eau échangée reste dans le plat.

Valeurs absentes de Ciqual :
- composante négative du Nutri-Score : erreur, sauf `absences_a_zero` justifiée ;
- fibres, protéines : comptées 0 avec avertissement (le score ne peut que baisser) ;
- kcal, glucides, lipides : `None` (affichage seulement).
"""

from collections.abc import Mapping

from pipeline.modeles import (
    NUTRIMENTS_FACULTATIFS,
    NUTRIMENTS_NEGATIFS,
    NUTRIMENTS_POSITIFS,
    AlimentCiqual,
    Ingredient,
    LigneIngredient,
    Nutriments,
    ProfilNutritionnel,
    Recette,
    Unite,
)


class ErreurNutrition(Exception):
    """Nutriments incalculables ; `erreurs` liste chaque cause."""

    def __init__(self, erreurs: list[str]) -> None:
        super().__init__("; ".join(erreurs))
        self.erreurs = erreurs


def masse_ligne_g(ligne: LigneIngredient, ingredient: Ingredient) -> float | None:
    """Masse à l'achat d'une ligne ; None si une quantité en pièces n'a pas de poids unitaire."""
    if ligne.unite is Unite.GRAMME:
        return ligne.quantite
    if ingredient.poids_piece_g is None:
        return None
    return ligne.quantite * ingredient.poids_piece_g


def rendement_cuisson(cru: AlimentCiqual, cuit: AlimentCiqual) -> float | None:
    """Masse cuite / masse crue à matière sèche constante ; None si une teneur en eau manque."""
    if cru.eau_g is None or cuit.eau_g is None:
        return None
    return (100 - cru.eau_g) / (100 - cuit.eau_g)


def _rendement(
    ingredient: Ingredient,
    aliment: AlimentCiqual,
    table: Mapping[int, AlimentCiqual],
    erreurs: list[str],
) -> float:
    if ingredient.code_ciqual_cuit is None:
        return 1.0
    cuit = table.get(ingredient.code_ciqual_cuit)
    if cuit is None:
        erreurs.append(
            f"{ingredient.id} : code cuit {ingredient.code_ciqual_cuit} absent de la table Ciqual"
        )
        return 1.0
    rendement = rendement_cuisson(aliment, cuit)
    if rendement is None:
        code = ingredient.code_ciqual if aliment.eau_g is None else ingredient.code_ciqual_cuit
        erreurs.append(
            f"{ingredient.id} : teneur en eau absente de Ciqual (code {code}),"
            " rendement de cuisson incalculable"
        )
        return 1.0
    return rendement


def _nutriments(totaux: Mapping[str, float | None], facteur: float) -> Nutriments:
    def valeur(champ: str) -> float:
        brute = totaux[champ]
        assert brute is not None, champ
        return brute * facteur

    def facultative(champ: str) -> float | None:
        brute = totaux[champ]
        return None if brute is None else brute * facteur

    return Nutriments(
        energie_kj=valeur("energie_kj"),
        energie_kcal=facultative("energie_kcal"),
        proteines_g=valeur("proteines_g"),
        glucides_g=facultative("glucides_g"),
        sucres_g=valeur("sucres_g"),
        lipides_g=facultative("lipides_g"),
        ag_satures_g=valeur("ag_satures_g"),
        fibres_g=valeur("fibres_g"),
        sel_g=valeur("sel_g"),
    )


def calculer_profil(
    recette: Recette,
    referentiel: Mapping[str, Ingredient],
    table: Mapping[int, AlimentCiqual],
) -> ProfilNutritionnel:
    """Somme pondérée des valeurs Ciqual pour 1 portion, puis ramenée à 100 g de plat."""
    erreurs: list[str] = []
    avertissements: list[str] = []
    totaux: dict[str, float | None] = {
        champ: 0.0 for champ in NUTRIMENTS_NEGATIFS + NUTRIMENTS_POSITIFS + NUTRIMENTS_FACULTATIFS
    }
    masse_crue = 0.0
    masse_plat = 0.0
    masse_flv = 0.0

    for ligne in recette.ingredients:
        ingredient = referentiel.get(ligne.ingredient)
        if ingredient is None:
            erreurs.append(f"{ligne.ingredient} : absent du référentiel d'ingrédients")
            continue
        masse = masse_ligne_g(ligne, ingredient)
        if masse is None:
            erreurs.append(f"{ingredient.id} : quantité en pièces mais poids_piece_g non renseigné")
            continue
        if ingredient.code_ciqual is None:
            erreurs.append(f"{ingredient.id} : pas encore relié à Ciqual (code_ciqual vide)")
            continue
        aliment = table.get(ingredient.code_ciqual)
        if aliment is None:
            erreurs.append(
                f"{ingredient.id} : code {ingredient.code_ciqual} absent de la table Ciqual"
            )
            continue

        origine = f"{ingredient.id} (Ciqual {ingredient.code_ciqual}, {aliment.nom})"
        if aliment.energie_calculee:
            avertissements.append(
                f"{origine} : énergie absente de Ciqual, calculée depuis les macronutriments"
                " (règlement UE 1169/2011)"
            )
        for champ in totaux:
            valeur = aliment.pour_100g.get(champ)
            if valeur is None:
                if champ in NUTRIMENTS_NEGATIFS and champ not in ingredient.absences_a_zero:
                    erreurs.append(f"{origine} : {champ} absent de Ciqual")
                    continue
                if champ in NUTRIMENTS_POSITIFS:
                    avertissements.append(f"{origine} : {champ} absent de Ciqual, compté 0")
                if champ in NUTRIMENTS_FACULTATIFS:
                    totaux[champ] = None
                    continue
                valeur = 0.0
            total = totaux[champ]
            if total is not None:
                totaux[champ] = total + valeur * masse / 100

        masse_crue += masse
        rendement = (
            1.0 if ligne.dans_le_liquide else _rendement(ingredient, aliment, table, erreurs)
        )
        masse_plat += masse * rendement
        if ingredient.fruit_legume_legumineuse:
            masse_flv += masse

    if erreurs:
        raise ErreurNutrition(erreurs)

    return ProfilNutritionnel(
        masse_crue_g=masse_crue,
        masse_plat_g=masse_plat,
        par_portion=_nutriments(totaux, 1.0),
        pour_100g=_nutriments(totaux, 100 / masse_plat),
        part_flv_pct=masse_flv * 100 / masse_crue,
        avertissements=avertissements,
    )
