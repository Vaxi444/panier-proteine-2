"""Tests du calcul des nutriments d'une recette.

Les valeurs nutritionnelles ci-dessous sont FICTIVES : choisies pour rendre
les calculs vérifiables de tête, elles ne viennent pas de Ciqual.
"""

from collections.abc import Mapping
from dataclasses import replace

import pytest

from pipeline.modeles import (
    AlimentCiqual,
    Cuisine,
    Etape,
    Ingredient,
    LigneIngredient,
    Nutriments,
    Rayon,
    Recette,
    TypePlat,
    Unite,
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


def aliment(
    nom: str, valeurs: Nutriments, eau_g: float | None = None, **absentes: None
) -> AlimentCiqual:
    return AlimentCiqual(nom=nom, pour_100g={**valeurs.en_dict(), **absentes}, eau_g=eau_g)


TABLE = {
    1: aliment("Aliment A", VALEURS_A, eau_g=60),
    2: aliment("Aliment B", VALEURS_B),
    # A cuit : matière sèche 40 % cru, 16 % cuit, donc rendement 40 / 16 = 2,5.
    10: aliment("Aliment A cuit", VALEURS_A, eau_g=84),
    11: aliment("Aliment A cuit, eau inconnue", VALEURS_A),
}


def ingredient(
    identifiant: str,
    code: int,  # 0 : pas encore relié à Ciqual
    *,
    flv: bool = False,
    poids_piece_g: float | None = None,
    code_cuit: int | None = None,
    absences_a_zero: Mapping[str, str] | None = None,
) -> Ingredient:
    return Ingredient(
        id=identifiant,
        nom=identifiant,
        code_ciqual=code or None,
        nova=1,
        exception_nova4=None,
        rayon=Rayon.EPICERIE,
        fruit_legume_legumineuse=flv,
        viande_rouge=False,
        quantite_min_g=1,
        quantite_max_g=1000,
        poids_piece_g=poids_piece_g,
        code_ciqual_cuit=code_cuit,
        approximation=None,
        absences_a_zero=absences_a_zero or {},
    )


REFERENTIEL = {
    "a": ingredient("a", 1, flv=True),
    "b": ingredient("b", 2),
    "oeuf": ingredient("oeuf", 1, poids_piece_g=50),
    "a_sans_poids": ingredient("a_sans_poids", 1),
    "pates": ingredient("pates", 1, code_cuit=10),
    "pates_cuit_inconnu": ingredient("pates_cuit_inconnu", 1, code_cuit=99),
    "pates_cuit_sans_eau": ingredient("pates_cuit_sans_eau", 1, code_cuit=11),
    "b_cuit": ingredient("b_cuit", 2, code_cuit=10),
    "non_relie": ingredient("non_relie", 0),
    "b_sans_sucres_declare": ingredient(
        "b_sans_sucres_declare", 3, absences_a_zero={"sucres_g": "pas de glucides"}
    ),
}


def recette(*lignes: tuple[str, float] | tuple[str, float, Unite]) -> Recette:
    return Recette(
        id="test",
        nom="Test",
        resume="Test.",
        cuisine=Cuisine.FRANCAISE,
        type_plat=TypePlat.BOWL,
        temps_preparation_min=5,
        temps_cuisson_min=0,
        equipement=(),
        ingredients=tuple(
            LigneIngredient(
                ingredient=ligne[0],
                quantite=ligne[1],
                unite=ligne[2] if len(ligne) == 3 else Unite.GRAMME,
                preparation=None,
            )
            for ligne in lignes
        ),
        etapes=(Etape("Mélanger."),),
    )


def erreurs(r: Recette, table: Mapping[int, AlimentCiqual] = TABLE) -> list[str]:
    with pytest.raises(ErreurNutrition) as info:
        calculer_profil(r, REFERENTIEL, table)
    return info.value.erreurs


# --- Sommes pondérées ---


def test_100g_d_un_aliment_donne_ses_valeurs() -> None:
    profil = calculer_profil(recette(("a", 100)), REFERENTIEL, TABLE)
    assert profil.masse_crue_g == 100
    assert profil.masse_plat_g == 100
    assert profil.par_portion.en_dict() == pytest.approx(VALEURS_A.en_dict())
    assert profil.pour_100g.en_dict() == pytest.approx(VALEURS_A.en_dict())
    assert profil.avertissements == []


def test_portion_proportionnelle_a_la_quantite() -> None:
    profil = calculer_profil(recette(("a", 250)), REFERENTIEL, TABLE)
    assert profil.par_portion.proteines_g == pytest.approx(50.0)
    assert profil.par_portion.energie_kj == pytest.approx(1000.0)
    assert profil.pour_100g.en_dict() == pytest.approx(VALEURS_A.en_dict())


def test_melange_somme_par_portion() -> None:
    profil = calculer_profil(recette(("a", 50), ("b", 50)), REFERENTIEL, TABLE)
    assert profil.masse_crue_g == 100
    assert profil.par_portion.energie_kj == pytest.approx(600.0)
    assert profil.par_portion.proteines_g == pytest.approx(10.0)
    assert profil.par_portion.sel_g == pytest.approx(1.0)


def test_melange_desequilibre_pondere_par_la_masse() -> None:
    # 150 g de A + 50 g de B : pour 100 g = (3 x A + 1 x B) / 4
    profil = calculer_profil(recette(("a", 150), ("b", 50)), REFERENTIEL, TABLE)
    assert profil.masse_crue_g == 200
    assert profil.par_portion.proteines_g == pytest.approx(30.0)
    assert profil.pour_100g.proteines_g == pytest.approx(15.0)
    assert profil.pour_100g.energie_kj == pytest.approx(500.0)
    assert profil.pour_100g.ag_satures_g == pytest.approx(1.5)


# --- Unités ---


def test_quantite_en_pieces_convertie_avec_le_poids_unitaire() -> None:
    profil = calculer_profil(recette(("oeuf", 2, Unite.PIECE)), REFERENTIEL, TABLE)
    assert profil.masse_crue_g == 100
    assert profil.par_portion.proteines_g == pytest.approx(20.0)


def test_demi_piece() -> None:
    profil = calculer_profil(recette(("oeuf", 0.5, Unite.PIECE)), REFERENTIEL, TABLE)
    assert profil.masse_crue_g == 25


def test_piece_sans_poids_unitaire() -> None:
    messages = erreurs(recette(("a_sans_poids", 2, Unite.PIECE)))
    assert messages == ["a_sans_poids : quantité en pièces mais poids_piece_g non renseigné"]


# --- Rendement de cuisson ---


def test_rendement_change_la_masse_du_plat_pas_la_portion() -> None:
    # 100 g de pâtes sèches donnent 250 g cuites : mêmes nutriments, plus dilués.
    profil = calculer_profil(recette(("pates", 100)), REFERENTIEL, TABLE)
    assert profil.masse_crue_g == 100
    assert profil.masse_plat_g == pytest.approx(250.0)
    assert profil.par_portion.energie_kj == pytest.approx(400.0)
    assert profil.pour_100g.energie_kj == pytest.approx(160.0)
    assert profil.pour_100g.proteines_g == pytest.approx(8.0)


def test_rendement_par_ingredient() -> None:
    # 100 g de pâtes (x 2,5) + 50 g de B (x 1) : plat de 300 g.
    profil = calculer_profil(recette(("pates", 100), ("b", 50)), REFERENTIEL, TABLE)
    assert profil.masse_plat_g == pytest.approx(300.0)
    assert profil.pour_100g.energie_kj == pytest.approx((400 + 400) / 3)


def test_ingredient_cuit_dans_le_liquide_du_plat_garde_sa_masse() -> None:
    # Les pâtes absorbent l'eau listée dans la recette : ne pas la compter deux fois.
    base = recette(("pates", 100), ("b", 50))
    lignes = (replace(base.ingredients[0], dans_le_liquide=True), base.ingredients[1])
    profil = calculer_profil(replace(base, ingredients=lignes), REFERENTIEL, TABLE)
    assert profil.masse_plat_g == pytest.approx(150.0)


def test_code_cuit_absent_de_la_table() -> None:
    assert erreurs(recette(("pates_cuit_inconnu", 100))) == [
        "pates_cuit_inconnu : code cuit 99 absent de la table Ciqual"
    ]


def test_teneur_en_eau_absente_pour_le_rendement() -> None:
    assert erreurs(recette(("pates_cuit_sans_eau", 100), ("b_cuit", 10))) == [
        "pates_cuit_sans_eau : teneur en eau absente de Ciqual (code 11),"
        " rendement de cuisson incalculable",
        "b_cuit : teneur en eau absente de Ciqual (code 2), rendement de cuisson incalculable",
    ]


def test_part_flv_sur_les_masses_crues() -> None:
    profil = calculer_profil(recette(("a", 75), ("b", 25)), REFERENTIEL, TABLE)
    assert profil.part_flv_pct == pytest.approx(75.0)


def test_part_flv_nulle() -> None:
    profil = calculer_profil(recette(("b", 80)), REFERENTIEL, TABLE)
    assert profil.part_flv_pct == 0.0


# --- Valeurs absentes de Ciqual ---


@pytest.mark.parametrize("nutriment", ["fibres_g", "proteines_g"])
def test_composante_positive_absente_comptee_zero_avec_avertissement(nutriment: str) -> None:
    table = {**TABLE, 2: aliment("Aliment B", VALEURS_B, **{nutriment: None})}
    profil = calculer_profil(recette(("a", 50), ("b", 50)), REFERENTIEL, table)
    assert getattr(profil.par_portion, nutriment) == pytest.approx(
        getattr(VALEURS_A, nutriment) / 2
    )
    assert profil.avertissements == [
        f"b (Ciqual 2, Aliment B) : {nutriment} absent de Ciqual, compté 0"
    ]


@pytest.mark.parametrize("nutriment", ["energie_kj", "sucres_g", "ag_satures_g", "sel_g"])
def test_composante_negative_absente_rejetee(nutriment: str) -> None:
    table = {**TABLE, 2: aliment("Aliment B", VALEURS_B, **{nutriment: None})}
    messages = erreurs(recette(("a", 99), ("b", 1)), table)
    assert messages == [f"b (Ciqual 2, Aliment B) : {nutriment} absent de Ciqual"]


def test_composante_negative_absente_declaree_a_zero() -> None:
    table = {**TABLE, 3: aliment("Aliment B bis", VALEURS_B, sucres_g=None)}
    profil = calculer_profil(recette(("b_sans_sucres_declare", 100)), REFERENTIEL, table)
    assert profil.par_portion.sucres_g == 0.0
    assert profil.par_portion.sel_g == pytest.approx(1.5)


@pytest.mark.parametrize("nutriment", ["energie_kcal", "glucides_g", "lipides_g"])
def test_nutriment_facultatif_absent_donne_none(nutriment: str) -> None:
    table = {**TABLE, 2: aliment("Aliment B", VALEURS_B, **{nutriment: None})}
    profil = calculer_profil(recette(("a", 50), ("b", 50)), REFERENTIEL, table)
    assert getattr(profil.par_portion, nutriment) is None
    assert getattr(profil.pour_100g, nutriment) is None
    assert profil.avertissements == []


# --- Erreurs ---


def test_ingredient_absent_du_referentiel() -> None:
    messages = erreurs(recette(("inconnu", 100)))
    assert messages == ["inconnu : absent du référentiel d'ingrédients"]


def test_code_ciqual_absent_de_la_table() -> None:
    messages = erreurs(recette(("a", 100)), {2: TABLE[2]})
    assert messages == ["a : code 1 absent de la table Ciqual"]


def test_toutes_les_erreurs_collectees() -> None:
    table = {2: aliment("Aliment B", VALEURS_B, sucres_g=None, sel_g=None)}
    messages = erreurs(recette(("a", 50), ("b", 50), ("inconnu", 10)), table)
    assert len(messages) == 4


def test_ingredient_pas_encore_relie_a_ciqual() -> None:
    messages = erreurs(recette(("a", 100), ("non_relie", 50)))
    assert messages == ["non_relie : pas encore relié à Ciqual (code_ciqual vide)"]


def test_energie_calculee_signalee_en_avertissement() -> None:
    table = {
        **TABLE,
        2: AlimentCiqual("Aliment B", VALEURS_B.en_dict(), energie_calculee=True),
    }
    profil = calculer_profil(recette(("a", 50), ("b", 50)), REFERENTIEL, table)
    assert profil.par_portion.energie_kj == pytest.approx(600.0)
    assert profil.avertissements == [
        "b (Ciqual 2, Aliment B) : énergie absente de Ciqual, calculée depuis les macronutriments"
        " (règlement UE 1169/2011)"
    ]
