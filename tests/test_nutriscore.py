"""Tests du Nutri-Score, algorithme actualisé (2023), catégorie aliments généraux.

Source des grilles et des exemples : calculateur officiel de Santé publique
France, "Nutri-Score_algorithme-actualise_20240404.xlsx", onglets "Cas général",
"Viande rouge" et "Scenario" (colonnes "Algorithme actualisé").
"""

import pytest

from pipeline.modeles import LettreNutriscore, Nutriments
from pipeline.nutriscore import (
    calculer_nutriscore,
    lettre_depuis_score,
    points_ags,
    points_energie,
    points_fibres,
    points_flv,
    points_proteines,
    points_sel,
    points_sucres,
)


def nutriments(
    energie_kj: float = 0,
    sucres_g: float = 0,
    ag_satures_g: float = 0,
    sel_g: float = 0,
    fibres_g: float = 0,
    proteines_g: float = 0,
) -> Nutriments:
    return Nutriments(
        energie_kj=energie_kj,
        energie_kcal=0,
        proteines_g=proteines_g,
        glucides_g=0,
        sucres_g=sucres_g,
        lipides_g=0,
        ag_satures_g=ag_satures_g,
        fibres_g=fibres_g,
        sel_g=sel_g,
    )


# --- Grilles, aux bornes exactes (seuil inclus dans la classe basse) ---


@pytest.mark.parametrize(
    ("valeur", "points"),
    [(0, 0), (335, 0), (335.01, 1), (670, 1), (2010, 5), (3350, 9), (3350.01, 10), (5000, 10)],
)
def test_points_energie(valeur: float, points: int) -> None:
    assert points_energie(valeur) == points


@pytest.mark.parametrize(
    ("valeur", "points"),
    [
        (0, 0),
        (3.4, 0),
        (3.41, 1),
        (6.8, 1),
        (10, 2),
        (14, 3),
        (17, 4),
        (17.1, 5),
        (20, 5),
        (24, 6),
        (27, 7),
        (31, 8),
        (34, 9),
        (37, 10),
        (41, 11),
        (44, 12),
        (48, 13),
        (51, 14),
        (51.01, 15),
        (100, 15),
    ],
)
def test_points_sucres(valeur: float, points: int) -> None:
    assert points_sucres(valeur) == points


@pytest.mark.parametrize(
    ("valeur", "points"), [(0, 0), (1, 0), (1.01, 1), (2, 1), (5.5, 5), (10, 9), (10.01, 10)]
)
def test_points_ags(valeur: float, points: int) -> None:
    assert points_ags(valeur) == points


@pytest.mark.parametrize(
    ("valeur", "points"),
    [(0, 0), (0.2, 0), (0.21, 1), (0.4, 1), (0.6, 2), (1, 4), (2.2, 10), (4, 19), (4.01, 20)],
)
def test_points_sel(valeur: float, points: int) -> None:
    assert points_sel(valeur) == points


@pytest.mark.parametrize(
    ("valeur", "points"), [(0, 0), (40, 0), (40.1, 1), (60, 1), (60.1, 2), (80, 2), (80.1, 5)]
)
def test_points_flv(valeur: float, points: int) -> None:
    assert points_flv(valeur) == points


@pytest.mark.parametrize(
    ("valeur", "points"),
    [(0, 0), (3, 0), (3.01, 1), (4.1, 1), (5.2, 2), (6.3, 3), (7.4, 4), (7.41, 5)],
)
def test_points_fibres(valeur: float, points: int) -> None:
    assert points_fibres(valeur) == points


@pytest.mark.parametrize(
    ("valeur", "points"),
    [
        (0, 0),
        (2.4, 0),
        (2.41, 1),
        (4.8, 1),
        (7.2, 2),
        (9.6, 3),
        (12, 4),
        (14, 5),
        (17, 6),
        (17.01, 7),
        (30, 7),
    ],
)
def test_points_proteines(valeur: float, points: int) -> None:
    assert points_proteines(valeur) == points


def test_bruit_flottant_neutralise_aux_seuils() -> None:
    # 0.1 + 0.2 = 0.30000000000000004 en flottant ; une somme pondérée qui vaut
    # 2.4 g de protéines ne doit pas basculer dans la classe supérieure.
    assert 0.8 * 3 > 2.4
    assert points_proteines(0.8 * 3) == 0
    assert (0.1 + 0.2) - 0.1 > 0.2
    assert points_sel((0.1 + 0.2) - 0.1) == 0


# --- Lettre ---


@pytest.mark.parametrize(
    ("score", "lettre"),
    [
        (-15, LettreNutriscore.A),
        (0, LettreNutriscore.A),
        (1, LettreNutriscore.B),
        (2, LettreNutriscore.B),
        (3, LettreNutriscore.C),
        (10, LettreNutriscore.C),
        (11, LettreNutriscore.D),
        (18, LettreNutriscore.D),
        (19, LettreNutriscore.E),
        (40, LettreNutriscore.E),
    ],
)
def test_lettre_depuis_score(score: int, lettre: LettreNutriscore) -> None:
    assert lettre_depuis_score(score) is lettre


# --- Exemples officiels du calculateur ---


def test_exemple_officiel_compote() -> None:
    resultat = calculer_nutriscore(
        nutriments(321, 17.1, 0, 0.025, 1.9, 0.2), part_flv_pct=90, viande_rouge=False
    )
    assert resultat.points_negatifs == 5
    assert resultat.points_positifs == 5
    assert resultat.score == 0
    assert resultat.lettre is LettreNutriscore.A


def test_exemple_officiel_sel_de_mer() -> None:
    resultat = calculer_nutriscore(nutriments(sel_g=84.5), part_flv_pct=0, viande_rouge=False)
    assert resultat.score == 20
    assert resultat.lettre is LettreNutriscore.E


def test_exemple_officiel_sucre_cristal() -> None:
    resultat = calculer_nutriscore(
        nutriments(1700, sucres_g=100), part_flv_pct=0, viande_rouge=False
    )
    assert resultat.score == 20
    assert resultat.lettre is LettreNutriscore.E


def test_exemple_officiel_filet_de_boeuf() -> None:
    resultat = calculer_nutriscore(
        nutriments(489, 0, 0.9, 0.125, 0, 23.7), part_flv_pct=0, viande_rouge=True
    )
    assert resultat.points["proteines"] == 2
    assert resultat.score == -1
    assert resultat.lettre is LettreNutriscore.A


def test_exemple_officiel_cotelette_de_porc() -> None:
    resultat = calculer_nutriscore(
        nutriments(653, 0, 2.8, 0.1275, 0, 23.2), part_flv_pct=0, viande_rouge=True
    )
    assert resultat.score == 1
    assert resultat.lettre is LettreNutriscore.B


# --- Règles de calcul (cas construits sur les grilles) ---


def test_viande_rouge_plafonne_les_proteines_a_2_points() -> None:
    valeurs = nutriments(proteines_g=20)
    assert calculer_nutriscore(valeurs, 0, viande_rouge=False).points["proteines"] == 7
    assert calculer_nutriscore(valeurs, 0, viande_rouge=True).points["proteines"] == 2


def test_proteines_comptees_sous_11_points_negatifs() -> None:
    # énergie 1340 kJ -> 3, AGS 5 -> 4, sel 0.6 -> 2 : 9 points négatifs
    # protéines 20 g -> 7, fibres 3.5 g -> 1, FLV 50 % -> 1 : 9 points positifs
    resultat = calculer_nutriscore(
        nutriments(1340, 0, 5, 0.6, 3.5, 20), part_flv_pct=50, viande_rouge=False
    )
    assert resultat.points_negatifs == 9
    assert resultat.score == 0
    assert resultat.lettre is LettreNutriscore.A


def test_proteines_ignorees_a_partir_de_11_points_negatifs() -> None:
    # énergie 1340 kJ -> 3, AGS 5 -> 4, sel 1 -> 4 : 11 points négatifs
    # protéines non comptées ; fibres 3.5 g -> 1, FLV 50 % -> 1
    resultat = calculer_nutriscore(
        nutriments(1340, 0, 5, 1, 3.5, 20), part_flv_pct=50, viande_rouge=False
    )
    assert resultat.points_negatifs == 11
    assert resultat.points_positifs == 9
    assert resultat.score == 9
    assert resultat.lettre is LettreNutriscore.C


def test_detail_des_points_par_composante() -> None:
    resultat = calculer_nutriscore(
        nutriments(321, 17.1, 0, 0.025, 1.9, 0.2), part_flv_pct=90, viande_rouge=False
    )
    assert resultat.points == {
        "energie": 0,
        "sucres": 5,
        "ag_satures": 0,
        "sel": 0,
        "flv": 5,
        "fibres": 0,
        "proteines": 0,
    }
