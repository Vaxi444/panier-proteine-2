"""Tests du calcul des nutriments d'une recette.

Les valeurs nutritionnelles ci-dessous sont FICTIVES : choisies pour rendre
les calculs vérifiables de tête, elles ne viennent pas de Ciqual.
"""

from dataclasses import replace

import pytest

from pipeline.modeles import (
    AlimentCiqual,
    Cuisine,
    Ingredient,
    LigneIngredient,
    Nutriments,
    Rayon,
    Recette,
    TypePlat,
)
from pipeline.nutrition import ErreurNutrition, calculer_profil

VALEURS_A = Nutriments(
    energie_kj=400.0,
    energie_kcal=100.0,
    proteines_g=20.0,
    glucides_g=10.0,
    sucres_g=2.0,
    lipides_g=4.0,
    ag_satures_g=1.0,
    fibres_g=6.0,
    sel_g=0.5,
)
VALEURS_B = Nutriments(
    energie_kj=800.0,
    energie_kcal=200.0,
    proteines_g=0.0,
    glucides_g=30.0,
    sucres_g=4.0,
    lipides_g=8.0,
    ag_satures_g=3.0,
    fibres_g=0.0,
    sel_g=1.5,
)


def aliment(nom: str, valeurs: Nutriments) -> AlimentCiqual:
    return AlimentCiqual(nom=nom, pour_100g=valeurs.en_dict())


TABLE = {
    1: aliment("Aliment A", VALEURS_A),
    2: aliment("Aliment B", VALEURS_B),
}


def ingredient(identifiant: str, code: int, flv: bool) -> Ingredient:
    return Ingredient(
        id=identifiant,
        nom=identifiant,
        code_ciqual=code,
        nova=1,
        exception_nova4=None,
        rayon=Rayon.EPICERIE,
        fruit_legume_legumineuse=flv,
        viande_rouge=False,
        quantite_min_g=1,
        quantite_max_g=1000,
    )


REFERENTIEL = {
    "a": ingredient("a", 1, flv=True),
    "b": ingredient("b", 2, flv=False),
}


def recette(*lignes: tuple[str, float]) -> Recette:
    return Recette(
        id="test",
        nom="Test",
        resume="Test.",
        cuisine=Cuisine.FRANCAISE,
        type_plat=TypePlat.BOWL,
        temps_preparation_min=5,
        temps_cuisson_min=0,
        equipement=(),
        ingredients=tuple(LigneIngredient(nom, quantite, None) for nom, quantite in lignes),
        etapes=("Mélanger.",),
    )


def erreurs(r: Recette, table: dict[int, AlimentCiqual] = TABLE) -> list[str]:
    with pytest.raises(ErreurNutrition) as info:
        calculer_profil(r, REFERENTIEL, table)
    return info.value.erreurs


def test_100g_d_un_aliment_donne_ses_valeurs() -> None:
    profil = calculer_profil(recette(("a", 100)), REFERENTIEL, TABLE)
    assert profil.masse_g == 100
    assert profil.par_portion.en_dict() == pytest.approx(VALEURS_A.en_dict())
    assert profil.pour_100g.en_dict() == pytest.approx(VALEURS_A.en_dict())


def test_portion_proportionnelle_a_la_quantite() -> None:
    profil = calculer_profil(recette(("a", 250)), REFERENTIEL, TABLE)
    assert profil.par_portion.proteines_g == pytest.approx(50.0)
    assert profil.par_portion.energie_kj == pytest.approx(1000.0)
    assert profil.pour_100g.en_dict() == pytest.approx(VALEURS_A.en_dict())


def test_melange_somme_par_portion_et_moyenne_pour_100g() -> None:
    profil = calculer_profil(recette(("a", 50), ("b", 50)), REFERENTIEL, TABLE)
    assert profil.masse_g == 100
    assert profil.par_portion.energie_kj == pytest.approx(600.0)
    assert profil.par_portion.proteines_g == pytest.approx(10.0)
    assert profil.par_portion.sel_g == pytest.approx(1.0)


def test_melange_desequilibre_pondere_par_la_masse() -> None:
    # 150 g de A + 50 g de B : pour 100 g = (3 x A + 1 x B) / 4
    profil = calculer_profil(recette(("a", 150), ("b", 50)), REFERENTIEL, TABLE)
    assert profil.masse_g == 200
    assert profil.par_portion.proteines_g == pytest.approx(30.0)
    assert profil.pour_100g.proteines_g == pytest.approx(15.0)
    assert profil.pour_100g.energie_kj == pytest.approx(500.0)
    assert profil.pour_100g.ag_satures_g == pytest.approx(1.5)


def test_part_fruits_legumes_legumineuses_en_masse() -> None:
    profil = calculer_profil(recette(("a", 75), ("b", 25)), REFERENTIEL, TABLE)
    assert profil.part_flv_pct == pytest.approx(75.0)


def test_part_flv_nulle() -> None:
    profil = calculer_profil(recette(("b", 80)), REFERENTIEL, TABLE)
    assert profil.part_flv_pct == 0.0


def test_ingredient_absent_du_referentiel() -> None:
    messages = erreurs(recette(("inconnu", 100)))
    assert any("inconnu" in m and "référentiel" in m for m in messages)


def test_code_ciqual_absent_de_la_table() -> None:
    table = {2: TABLE[2]}
    messages = erreurs(recette(("a", 100)), table)
    assert any("a" in m and "1" in m and "Ciqual" in m for m in messages)


def test_nutriment_manquant_nomme_ingredient_et_nutriment() -> None:
    valeurs = VALEURS_B.en_dict()
    valeurs["fibres_g"] = None
    table = {1: TABLE[1], 2: replace(TABLE[2], pour_100g=valeurs)}
    messages = erreurs(recette(("a", 50), ("b", 50)), table)
    assert messages == ["b (Ciqual 2, Aliment B) : valeur absente pour fibres_g"]


def test_nutriment_manquant_ne_se_remplace_pas_par_zero_meme_en_petite_quantite() -> None:
    valeurs = VALEURS_B.en_dict()
    valeurs["sel_g"] = None
    table = {1: TABLE[1], 2: replace(TABLE[2], pour_100g=valeurs)}
    assert erreurs(recette(("a", 99), ("b", 1)), table)


def test_toutes_les_erreurs_collectees() -> None:
    valeurs = VALEURS_B.en_dict()
    valeurs["sucres_g"] = None
    valeurs["sel_g"] = None
    table = {2: replace(TABLE[2], pour_100g=valeurs)}
    messages = erreurs(recette(("a", 50), ("b", 50), ("inconnu", 10)), table)
    assert len(messages) == 4
