"""Tests de l'analyse stricte des recettes et des ingrédients du référentiel."""

import copy
from typing import Any

import pytest

from pipeline.analyse import ErreurAnalyse, analyser_ingredient, analyser_recette
from pipeline.modeles import Cuisine, Equipement, Rayon, TypePlat


def recette_valide() -> dict[str, Any]:
    return {
        "version_schema": 1,
        "id": "bowl_pois_chiches_feta",
        "nom": "Bowl pois chiches, feta et concombre",
        "resume": "Bowl frais et rapide, sans cuisson.",
        "cuisine": "mediterraneenne",
        "type_plat": "bowl",
        "temps_preparation_min": 10,
        "temps_cuisson_min": 0,
        "equipement": [],
        "ingredients": [
            {"ingredient": "pois_chiches_cuits", "quantite_g": 150, "preparation": "rincés"},
            {"ingredient": "feta", "quantite_g": 40, "preparation": None},
        ],
        "etapes": ["Rincer les pois chiches.", "Couper la feta et mélanger."],
    }


def ingredient_valide() -> dict[str, Any]:
    return {
        "id": "pois_chiches_cuits",
        "nom": "Pois chiches cuits",
        "code_ciqual": 20532,
        "nova": 1,
        "exception_nova4": None,
        "rayon": "conserves",
        "fruit_legume_legumineuse": True,
        "viande_rouge": False,
        "quantite_min_g": 50,
        "quantite_max_g": 250,
    }


def erreurs_recette(donnees: dict[str, Any]) -> list[str]:
    with pytest.raises(ErreurAnalyse) as info:
        analyser_recette(donnees)
    return info.value.erreurs


def erreurs_ingredient(donnees: dict[str, Any]) -> list[str]:
    with pytest.raises(ErreurAnalyse) as info:
        analyser_ingredient(donnees)
    return info.value.erreurs


# --- Recettes ---


def test_recette_valide_analysee() -> None:
    recette = analyser_recette(recette_valide())
    assert recette.id == "bowl_pois_chiches_feta"
    assert recette.cuisine is Cuisine.MEDITERRANEENNE
    assert recette.type_plat is TypePlat.BOWL
    assert recette.equipement == ()
    assert recette.temps_total_min == 10
    assert recette.ingredients[0].ingredient == "pois_chiches_cuits"
    assert recette.ingredients[0].quantite_g == 150.0
    assert recette.ingredients[0].preparation == "rincés"
    assert recette.ingredients[1].preparation is None
    assert len(recette.etapes) == 2


def test_equipement_analyse() -> None:
    donnees = recette_valide()
    donnees["equipement"] = ["plaques", "four"]
    recette = analyser_recette(donnees)
    assert recette.equipement == (Equipement.PLAQUES, Equipement.FOUR)


def test_recette_non_objet() -> None:
    with pytest.raises(ErreurAnalyse):
        analyser_recette([])


def test_cle_inconnue() -> None:
    donnees = recette_valide()
    donnees["calories"] = 500
    assert any("calories" in e for e in erreurs_recette(donnees))


def test_cle_manquante() -> None:
    donnees = recette_valide()
    del donnees["cuisine"]
    assert any("cuisine" in e for e in erreurs_recette(donnees))


def test_version_schema_inconnue() -> None:
    donnees = recette_valide()
    donnees["version_schema"] = 2
    assert any("version_schema" in e for e in erreurs_recette(donnees))


@pytest.mark.parametrize("identifiant", ["Bowl", "bowl-feta", "", "bowl feta", "bowlé"])
def test_id_non_slug(identifiant: str) -> None:
    donnees = recette_valide()
    donnees["id"] = identifiant
    assert any("id" in e for e in erreurs_recette(donnees))


def test_cuisine_hors_enum() -> None:
    donnees = recette_valide()
    donnees["cuisine"] = "martienne"
    assert any("martienne" in e for e in erreurs_recette(donnees))


def test_type_plat_hors_enum() -> None:
    donnees = recette_valide()
    donnees["type_plat"] = "dessert"
    assert any("dessert" in e for e in erreurs_recette(donnees))


def test_equipement_hors_enum() -> None:
    donnees = recette_valide()
    donnees["equipement"] = ["barbecue"]
    assert any("barbecue" in e for e in erreurs_recette(donnees))


def test_equipement_duplique() -> None:
    donnees = recette_valide()
    donnees["equipement"] = ["four", "four"]
    assert any("four" in e for e in erreurs_recette(donnees))


@pytest.mark.parametrize("quantite", [0, -10, "150", None, True])
def test_quantite_invalide(quantite: object) -> None:
    donnees = recette_valide()
    donnees["ingredients"][0]["quantite_g"] = quantite
    assert any("quantite_g" in e for e in erreurs_recette(donnees))


def test_quantite_decimale_acceptee() -> None:
    donnees = recette_valide()
    donnees["ingredients"][0]["quantite_g"] = 7.5
    assert analyser_recette(donnees).ingredients[0].quantite_g == 7.5


def test_ligne_ingredient_cle_inconnue() -> None:
    donnees = recette_valide()
    donnees["ingredients"][0]["unite"] = "g"
    assert any("unite" in e for e in erreurs_recette(donnees))


def test_ingredient_duplique() -> None:
    donnees = recette_valide()
    donnees["ingredients"].append(copy.deepcopy(donnees["ingredients"][0]))
    assert any("pois_chiches_cuits" in e for e in erreurs_recette(donnees))


def test_liste_ingredients_vide() -> None:
    donnees = recette_valide()
    donnees["ingredients"] = []
    assert any("ingredients" in e for e in erreurs_recette(donnees))


def test_aucune_etape() -> None:
    donnees = recette_valide()
    donnees["etapes"] = []
    assert any("etapes" in e for e in erreurs_recette(donnees))


def test_trop_d_etapes() -> None:
    donnees = recette_valide()
    donnees["etapes"] = [f"Étape {i}." for i in range(9)]
    assert any("etapes" in e for e in erreurs_recette(donnees))


def test_etape_trop_longue() -> None:
    donnees = recette_valide()
    donnees["etapes"] = ["x" * 201]
    assert any("etapes" in e for e in erreurs_recette(donnees))


def test_etape_vide() -> None:
    donnees = recette_valide()
    donnees["etapes"] = ["  "]
    assert any("etapes" in e for e in erreurs_recette(donnees))


def test_resume_trop_long() -> None:
    donnees = recette_valide()
    donnees["resume"] = "x" * 91
    assert any("resume" in e for e in erreurs_recette(donnees))


def test_nom_vide() -> None:
    donnees = recette_valide()
    donnees["nom"] = ""
    assert any("nom" in e for e in erreurs_recette(donnees))


@pytest.mark.parametrize("temps", [-1, 1.5, "10", True])
def test_temps_invalide(temps: object) -> None:
    donnees = recette_valide()
    donnees["temps_cuisson_min"] = temps
    assert any("temps_cuisson_min" in e for e in erreurs_recette(donnees))


def test_toutes_les_erreurs_renvoyees() -> None:
    donnees = recette_valide()
    donnees["cuisine"] = "martienne"
    donnees["resume"] = "x" * 91
    donnees["ingredients"][0]["quantite_g"] = 0
    erreurs = erreurs_recette(donnees)
    assert len(erreurs) == 3


# --- Ingrédients du référentiel ---


def test_ingredient_valide_analyse() -> None:
    ingredient = analyser_ingredient(ingredient_valide())
    assert ingredient.id == "pois_chiches_cuits"
    assert ingredient.code_ciqual == 20532
    assert ingredient.nova == 1
    assert ingredient.rayon is Rayon.CONSERVES
    assert ingredient.fruit_legume_legumineuse is True
    assert ingredient.viande_rouge is False


def test_ingredient_nova4_sans_exception_accepte_a_l_analyse() -> None:
    # Le rejet d'un ingrédient NOVA 4 non toléré se fait en validation de recette.
    donnees = ingredient_valide()
    donnees["nova"] = 4
    assert analyser_ingredient(donnees).nova == 4


def test_exception_nova4_sur_ingredient_non_nova4() -> None:
    donnees = ingredient_valide()
    donnees["exception_nova4"] = "toléré"
    assert any("exception_nova4" in e for e in erreurs_ingredient(donnees))


@pytest.mark.parametrize("nova", [0, 5, "1", None])
def test_nova_invalide(nova: object) -> None:
    donnees = ingredient_valide()
    donnees["nova"] = nova
    assert any("nova" in e for e in erreurs_ingredient(donnees))


def test_bornes_inversees() -> None:
    donnees = ingredient_valide()
    donnees["quantite_min_g"] = 300
    assert any("quantite_min_g" in e for e in erreurs_ingredient(donnees))


def test_ingredient_cle_inconnue() -> None:
    donnees = ingredient_valide()
    donnees["prix"] = 1.2
    assert any("prix" in e for e in erreurs_ingredient(donnees))


def test_rayon_hors_enum() -> None:
    donnees = ingredient_valide()
    donnees["rayon"] = "bijouterie"
    assert any("bijouterie" in e for e in erreurs_ingredient(donnees))


@pytest.mark.parametrize("code", [0, -3, "20532", 1.5])
def test_code_ciqual_invalide(code: object) -> None:
    donnees = ingredient_valide()
    donnees["code_ciqual"] = code
    assert any("code_ciqual" in e for e in erreurs_ingredient(donnees))
