"""Tests des mesures ménagères : petites quantités en pincées et cuillères,
références {ingredient} des étapes remplacées par la quantité de la recette."""

import pytest

from pipeline.mesures import (
    G_PAR_CUILLERE_A_CAFE_EAU,
    mesure_menagere,
    quantite_affichee,
    references,
    rendre_texte,
)
from pipeline.modeles import Ingredient, LigneIngredient, Rayon, Unite


def ingredient(identifiant: str, g_par_cac: float | None = None) -> Ingredient:
    return Ingredient(
        id=identifiant,
        nom=identifiant,
        code_ciqual=1,
        nova=1,
        exception_nova4=None,
        rayon=Rayon.EPICERIE,
        fruit_legume_legumineuse=False,
        viande_rouge=False,
        quantite_min_g=0.1,
        quantite_max_g=500,
        poids_piece_g=50 if identifiant == "oeuf" else None,
        code_ciqual_cuit=None,
        approximation=None,
        absences_a_zero={},
        g_par_cuillere_a_cafe=g_par_cac,
        source_cuillere=None if g_par_cac is None else "USDA",
    )


REFERENTIEL = {
    "sel": ingredient("sel", 6.0),
    "cumin": ingredient("cumin", 2.1),
    "huile": ingredient("huile", 4.5),
    "parmesan": ingredient("parmesan", 5 / 3),
    "riz": ingredient("riz"),
    "epice_inconnue": ingredient("epice_inconnue"),
    "oeuf": ingredient("oeuf"),
}


@pytest.mark.parametrize(
    ("grammes", "g_par_cac", "attendu"),
    [
        (0.2, 6.0, "1 pincée"),  # 1/30 c. à café
        (0.5, 6.0, "1 pincée"),  # 1/12 c. à café : 1,3 pincée
        (0.8, 6.0, "2 pincées"),  # 0,13 c. à café : 2,1 pincées
        (1.0, 2.1, "1/2 c. à café"),  # 0,48
        (1.0, 2.0, "1/2 c. à café"),
        (3.0, 4.5, "3/4 c. à café"),  # 0,67
        (2.0, 2.1, "1 c. à café"),  # 0,95
        (5.0, 4.5, "1 c. à café"),  # 1,11
        (8.0, 5.33, "1 1/2 c. à café"),  # 1,5
        (8.0, 4.5, "2 c. à café"),  # 1,78
        (10.0, 5.0, "2 c. à café"),  # 2
        (5.0, 2.0, "1 c. à soupe"),  # 2,5 c. à café : 0,83 c. à soupe
        (10.0, 5 / 3, "2 c. à soupe"),  # 6 c. à café
        (3.0, 1 / 3, "3 c. à soupe"),  # 9 c. à café
        (14.0, 2.0, "2 1/2 c. à soupe"),  # 7 c. à café : 2,33
    ],
)
def test_mesure_menagere(grammes: float, g_par_cac: float, attendu: str) -> None:
    assert mesure_menagere(grammes, g_par_cac) == attendu


def test_seuil_des_pincees() -> None:
    # 3/16 de c. à café : première quantité en cuillères (1/4 après arrondi).
    assert mesure_menagere(3 / 16 * 6 - 0.01, 6.0) == "2 pincées"
    assert mesure_menagere(3 / 16 * 6, 6.0) == "1/4 c. à café"


def ligne(nom: str, quantite: float, unite: Unite = Unite.GRAMME) -> LigneIngredient:
    return LigneIngredient(nom, quantite, unite, None)


def test_quantite_affichee_sous_15_g_seulement() -> None:
    assert quantite_affichee(ligne("cumin", 2), REFERENTIEL["cumin"]) == "1 c. à café"
    assert quantite_affichee(ligne("cumin", 14.9), REFERENTIEL["cumin"]) == "2 1/2 c. à soupe"
    assert quantite_affichee(ligne("riz", 15), REFERENTIEL["riz"]) is None
    assert quantite_affichee(ligne("oeuf", 1, Unite.PIECE), REFERENTIEL["oeuf"]) is None


def test_sans_conversion_densite_de_l_eau() -> None:
    assert G_PAR_CUILLERE_A_CAFE_EAU == 5.0
    assert quantite_affichee(ligne("epice_inconnue", 5), REFERENTIEL["epice_inconnue"]) == (
        "1 c. à café"
    )


def test_references_de_l_etape() -> None:
    assert references("Ajouter {cumin} de cumin et {sel} de sel.") == ["cumin", "sel"]
    assert references("Cuire 10 min.") == []


def test_rendre_texte_remplace_par_la_quantite() -> None:
    lignes = [ligne("cumin", 2), ligne("sel", 0.5), ligne("riz", 60)]
    texte = "Ajouter {cumin} de cumin, {sel} de sel et {riz} de riz."
    assert rendre_texte(texte, lignes, REFERENTIEL) == (
        "Ajouter 1 c. à café de cumin, 1 pincée de sel et 60 g de riz."
    )


def test_rendre_texte_grammes_decimaux_en_virgule() -> None:
    assert rendre_texte("{riz} de riz", [ligne("riz", 62.5)], REFERENTIEL) == "62,5 g de riz"


def test_rendre_texte_sans_reference_inchange() -> None:
    assert rendre_texte("Servir.", [ligne("riz", 60)], REFERENTIEL) == "Servir."
