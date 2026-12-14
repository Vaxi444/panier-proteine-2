"""Tests du contrôle des recettes contre une référence figée (ingrédients et
nutriments inchangés par une réécriture des étapes)."""

import copy
from typing import Any

from pipeline.controle import comparer_a_reference, empreinte, reference_depuis


def recette(identifiant: str, oeufs: float = 2, proteines: float = 12.0) -> dict[str, Any]:
    return {
        "id": identifiant,
        "nom": "Omelette",
        "ingredients": [
            {
                "id": "oeuf",
                "nom": "Oeuf",
                "quantite": oeufs,
                "unite": "piece",
                "masse_g": 50.0 * oeufs,
                "preparation": None,
                "cout_eur": 0.58,
                "rayon": "cremerie",
            }
        ],
        "etapes": [{"texte": "Cuire.", "duree_min": 5}],
        "astuce": None,
        "nutrition_par_portion": {"proteines_g": proteines, "sel_g": 0.3},
        "nutriscore": {"lettre": "A", "score": -2},
        "masse_plat_g": 100,
        "cout_portion": {"eur": 0.58, "complet": True, "ingredients_sans_cout": []},
    }


def test_empreinte_ignore_etapes_astuce_et_couts() -> None:
    base = recette("omelette")
    autre = copy.deepcopy(base)
    autre["etapes"] = [{"texte": "Battre puis cuire 5 min à feu doux.", "duree_min": None}]
    autre["astuce"] = "Couvrir."
    autre["ingredients"][0]["cout_eur"] = 0.70
    autre["cout_portion"]["eur"] = 0.70
    assert empreinte(base) == empreinte(autre)


def test_reference_depuis_garde_l_origine() -> None:
    reference = reference_depuis([recette("b"), recette("a")], "commit abc")
    assert reference["source"] == "commit abc"
    assert list(reference["recettes"]) == ["a", "b"]


def test_recettes_identiques() -> None:
    reference = reference_depuis([recette("a"), recette("b")], "commit abc")
    controle = comparer_a_reference([recette("a"), recette("b")], reference)
    assert controle == {
        "source": "commit abc",
        "recettes_comparees": 2,
        "ingredients_modifies": [],
        "nutriments_modifies": [],
        "absentes_de_la_reference": [],
        "absentes_des_recettes": [],
        "identiques": True,
    }


def test_ingredient_modifie_signale() -> None:
    reference = reference_depuis([recette("a")], "commit abc")
    controle = comparer_a_reference([recette("a", oeufs=3)], reference)
    assert controle["ingredients_modifies"] == ["a"]
    assert not controle["identiques"]


def test_nutriments_modifies_signales() -> None:
    reference = reference_depuis([recette("a")], "commit abc")
    controle = comparer_a_reference([recette("a", proteines=13.0)], reference)
    assert controle["ingredients_modifies"] == []
    assert controle["nutriments_modifies"] == ["a"]
    assert not controle["identiques"]


def test_recettes_ajoutees_ou_retirees_signalees() -> None:
    reference = reference_depuis([recette("a"), recette("b")], "commit abc")
    controle = comparer_a_reference([recette("a"), recette("c")], reference)
    assert controle["recettes_comparees"] == 1
    assert controle["absentes_de_la_reference"] == ["c"]
    assert controle["absentes_des_recettes"] == ["b"]
    assert not controle["identiques"]
