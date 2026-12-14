"""Tests de la synthèse budget du rapport : répartition des coûts, médiane,
objectifs et sources de protéines (aliments et valeurs fictifs)."""

import re
from pathlib import Path

import pytest

from pipeline.budget import BORNES_FILTRE_EUR, SourceProteines, sources_proteines, synthese_budget
from pipeline.modeles import (
    AlimentCiqual,
    Cuisine,
    Equipement,
    Etape,
    Ingredient,
    LigneIngredient,
    Rayon,
    Recette,
    TypePlat,
    Unite,
)
from pipeline.prix import CoutRecette


def ingredient(identifiant: str, code: int, poids_piece_g: float | None = None) -> Ingredient:
    return Ingredient(
        id=identifiant,
        nom=identifiant,
        code_ciqual=code,
        nova=1,
        exception_nova4=None,
        rayon=Rayon.EPICERIE,
        fruit_legume_legumineuse=False,
        viande_rouge=False,
        quantite_min_g=1,
        quantite_max_g=500,
        poids_piece_g=poids_piece_g,
        code_ciqual_cuit=None,
        approximation=None,
        absences_a_zero={},
    )


def aliment(proteines: float | None) -> AlimentCiqual:
    valeurs: dict[str, float | None] = {
        "energie_kj": 400.0,
        "energie_kcal": 100.0,
        "proteines_g": proteines,
        "glucides_g": 1.0,
        "sucres_g": 0.0,
        "lipides_g": 1.0,
        "ag_satures_g": 0.0,
        "fibres_g": 0.0,
        "sel_g": 0.0,
    }
    return AlimentCiqual(nom="fictif", pour_100g=valeurs)


REFERENTIEL = {
    "poulet": ingredient("poulet", 1),
    "riz": ingredient("riz", 2),
    "brocoli": ingredient("brocoli", 3),
    "oeuf": ingredient("oeuf", 4, poids_piece_g=50),
    "sel": ingredient("sel", 5),
}
TABLE = {
    1: aliment(20.0),
    2: aliment(7.0),
    3: aliment(3.0),
    4: aliment(12.0),
    5: aliment(None),
}


def recette(*lignes: tuple[str, float, Unite]) -> Recette:
    return Recette(
        id="plat",
        nom="Plat",
        resume="Plat fictif.",
        cuisine=Cuisine.FRANCAISE,
        type_plat=TypePlat.BOWL,
        temps_preparation_min=5,
        temps_cuisson_min=10,
        equipement=(Equipement.PLAQUES,),
        ingredients=tuple(LigneIngredient(i, q, u, None) for i, q, u in lignes),
        etapes=(Etape("Cuire."),),
    )


# --- Sources de protéines ---


def test_source_au_moins_30_pourcent_des_proteines() -> None:
    # poulet 100 g = 20 g, riz 100 g = 7 g, brocoli 100 g = 3 g ; total 30 g.
    plat = recette(
        ("poulet", 100, Unite.GRAMME), ("riz", 100, Unite.GRAMME), ("brocoli", 100, Unite.GRAMME)
    )
    [source] = sources_proteines(plat, REFERENTIEL, TABLE)
    assert source.ingredient == "poulet"
    assert source.part_proteines == pytest.approx(20 / 30)


def test_seuil_de_30_pourcent_inclus() -> None:
    # poulet 30 g = 6 g, riz 200 g = 14 g ; total 20 g : poulet à 30 % exactement.
    plat = recette(("poulet", 30, Unite.GRAMME), ("riz", 200, Unite.GRAMME))
    noms = [source.ingredient for source in sources_proteines(plat, REFERENTIEL, TABLE)]
    assert noms == ["riz", "poulet"]


def test_plusieurs_sources_triees_par_part_decroissante() -> None:
    # oeuf 2 pièces = 100 g = 12 g, poulet 50 g = 10 g, brocoli 100 g = 3 g.
    plat = recette(
        ("poulet", 50, Unite.GRAMME), ("oeuf", 2, Unite.PIECE), ("brocoli", 100, Unite.GRAMME)
    )
    sources = sources_proteines(plat, REFERENTIEL, TABLE)
    assert [source.ingredient for source in sources] == ["oeuf", "poulet"]
    assert sources[0].part_proteines == pytest.approx(12 / 25)


def test_proteines_absentes_comptees_zero() -> None:
    plat = recette(("poulet", 100, Unite.GRAMME), ("sel", 2, Unite.GRAMME))
    assert [s.ingredient for s in sources_proteines(plat, REFERENTIEL, TABLE)] == ["poulet"]


def test_plat_sans_proteines_sans_source() -> None:
    assert sources_proteines(recette(("sel", 2, Unite.GRAMME)), REFERENTIEL, TABLE) == ()


# --- Synthèse budget ---


def cout(total: float, complet: bool = True, **par_ingredient: float | None) -> CoutRecette:
    return CoutRecette(
        cout_portion_eur=total,
        complet=complet,
        par_ingredient=dict(par_ingredient),
        avertissements=(),
    )


def test_repartition_par_tranche_bornes_incluses() -> None:
    couts = {
        "a": cout(1.5),
        "b": cout(2.5),
        "c": cout(2.504),  # arrondi au centime : 2,50 EUR, tranche "jusqu'à 2,50"
        "d": cout(2.51),
        "e": cout(3.0),
        "f": cout(3.5),
        "g": cout(4.0),
        "h": cout(4.01),
    }
    synthese = synthese_budget(couts, {})
    assert synthese["repartition"] == {
        "jusqu_a_2_50_eur": 3,
        "de_2_50_a_3_eur": 2,
        "de_3_a_4_eur": 2,
        "plus_de_4_eur": 1,
    }


def test_mediane_nombre_pair_de_recettes() -> None:
    couts = {"a": cout(1.0), "b": cout(2.0), "c": cout(3.0), "d": cout(5.0)}
    assert synthese_budget(couts, {})["mediane_eur"] == 2.5


def test_objectifs_atteints() -> None:
    # 10 recettes : 2 à 1,90 et 1 à 2,00 (30 % <= 2), 2 à 2,40, 4 à 2,60,
    # 1 à 4,50 (10 %) ; médiane = moyenne des 5e et 6e = (2,40 + 2,60) / 2 = 2,50.
    couts = {"r0": cout(1.9), "r1": cout(1.9), "r2": cout(2.0)}
    couts |= {f"s{i}": cout(2.4) for i in range(2)}
    couts |= {f"t{i}": cout(2.6) for i in range(4)}
    couts["u"] = cout(4.5)
    objectifs = synthese_budget(couts, {})["objectifs"]
    assert objectifs == {
        "mediane_max_eur": {"cible": 2.5, "valeur": 2.5, "atteint": True},
        "part_min_jusqu_a_2_eur": {"cible": 0.25, "valeur": 0.3, "atteint": True},
        "part_max_plus_de_4_eur": {"cible": 0.15, "valeur": 0.1, "atteint": True},
        "moyennes_sous_les_bornes": {"cible": 0.3, "valeur": [], "atteint": True},
    }


def test_part_jusqu_a_2_eur_seuil_inclus() -> None:
    # 1 recette sur 4 à 2,004 EUR (2,00 au centime) : 25 % exactement.
    couts = {"a": cout(2.004), "b": cout(2.5), "c": cout(3.0), "d": cout(3.5)}
    objectif = synthese_budget(couts, {})["objectifs"]["part_min_jusqu_a_2_eur"]
    assert objectif == {"cible": 0.25, "valeur": 0.25, "atteint": True}


def test_objectifs_manques() -> None:
    couts = {"a": cout(2.4), "b": cout(3.0), "c": cout(4.2), "d": cout(5.0)}
    objectifs = synthese_budget(couts, {})["objectifs"]
    assert objectifs["mediane_max_eur"] == {"cible": 2.5, "valeur": 3.6, "atteint": False}
    assert objectifs["part_min_jusqu_a_2_eur"] == {"cible": 0.25, "valeur": 0.0, "atteint": False}
    assert objectifs["part_max_plus_de_4_eur"] == {"cible": 0.15, "valeur": 0.5, "atteint": False}


def test_cout_incomplet_hors_statistiques_et_signale() -> None:
    couts = {"a": cout(1.0), "b": cout(0.5, complet=False), "c": cout(3.0)}
    synthese = synthese_budget(couts, {})
    assert synthese["recettes_comptees"] == 2
    assert synthese["couts_incomplets"] == ["b"]
    assert synthese["mediane_eur"] == 2.0
    assert sum(synthese["repartition"].values()) == 2


def test_aucune_recette_comptee() -> None:
    synthese = synthese_budget({}, {})
    assert synthese["mediane_eur"] is None
    assert synthese["objectifs"]["mediane_max_eur"] == {
        "cible": 2.5,
        "valeur": None,
        "atteint": False,
    }


def test_sources_et_part_dans_le_cout_par_recette() -> None:
    couts = {
        "plat": cout(4.0, poulet=1.5, riz=0.3, oeuf=0.5, brocoli=1.7),
        "salade": cout(1.0, oeuf=0.4, riz=0.6),
    }
    sources = {
        "plat": (SourceProteines("poulet", 0.6), SourceProteines("oeuf", 0.31)),
        "salade": (SourceProteines("oeuf", 0.8),),
    }
    recettes = synthese_budget(couts, sources)["recettes"]
    assert recettes == [
        {
            "id": "plat",
            "cout_eur": 4.0,
            "sources_proteines": [
                {"ingredient": "poulet", "part_proteines": 0.6, "cout_eur": 1.5},
                {"ingredient": "oeuf", "part_proteines": 0.31, "cout_eur": 0.5},
            ],
            "part_cout_sources": 0.5,
        },
        {
            "id": "salade",
            "cout_eur": 1.0,
            "sources_proteines": [{"ingredient": "oeuf", "part_proteines": 0.8, "cout_eur": 0.4}],
            "part_cout_sources": 0.4,
        },
    ]


def test_part_du_cout_inconnue_si_une_source_sans_prix() -> None:
    couts = {"plat": cout(2.0, complet=False, poulet=None, riz=2.0)}
    [ligne] = synthese_budget(couts, {"plat": (SourceProteines("poulet", 0.9),)})["recettes"]
    assert ligne["sources_proteines"] == [
        {"ingredient": "poulet", "part_proteines": 0.9, "cout_eur": None}
    ]
    assert ligne["part_cout_sources"] is None


def test_moyenne_par_tranche_du_filtre() -> None:
    # Tranches du filtre : <= 3, ]3 ; 4], ]4 ; 5] ; au-delà de 5 EUR : hors tranche.
    couts = {
        "a": cout(2.0),
        "b": cout(2.95),  # permise seule : c'est la moyenne qui compte
        "c": cout(3.5),
        "d": cout(3.95),
        "e": cout(4.6),
        "f": cout(5.2),
    }
    synthese = synthese_budget(couts, {})
    assert synthese["tranches_filtre"] == [
        {"borne_eur": 3.0, "nombre": 2, "moyenne_eur": 2.48, "cible_eur": 2.7, "atteint": True},
        {"borne_eur": 4.0, "nombre": 2, "moyenne_eur": 3.73, "cible_eur": 3.7, "atteint": False},
        {"borne_eur": 5.0, "nombre": 1, "moyenne_eur": 4.6, "cible_eur": 4.7, "atteint": True},
    ]
    assert synthese["objectifs"]["moyennes_sous_les_bornes"] == {
        "cible": 0.3,
        "valeur": ["de_3_a_4_eur"],
        "atteint": False,
    }


def test_tranche_vide_sans_moyenne_et_sans_echec() -> None:
    synthese = synthese_budget({"a": cout(2.5)}, {})
    assert synthese["tranches_filtre"][1] == {
        "borne_eur": 4.0,
        "nombre": 0,
        "moyenne_eur": None,
        "cible_eur": 3.7,
        "atteint": True,
    }
    assert synthese["objectifs"]["moyennes_sous_les_bornes"]["atteint"] is True


def test_bornes_identiques_au_filtre_de_l_appli() -> None:
    source = (
        Path(__file__).resolve().parent.parent / "app" / "js" / "recommandation.js"
    ).read_text(encoding="utf-8")
    trouve = re.search(r"export const BUDGETS = \[([^\]]*)\]", source)
    assert trouve is not None
    valeurs = [float(v) for v in trouve.group(1).split(",") if v.strip() != "null"]
    assert tuple(valeurs) == BORNES_FILTRE_EUR
