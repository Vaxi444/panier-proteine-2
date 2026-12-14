"""Tests de la section "variété" du rapport : recettes par source de protéines
principale, part des sources chez les végétariennes, recettes rapides."""

from pipeline.modeles import Regime
from pipeline.variete import (
    MIN_PAR_SOURCE,
    SOURCES_VISEES,
    FicheVariete,
    est_vegetarienne,
    synthese_variete,
)


def fiche(
    identifiant: str, source: str | None, vegetarienne: bool = False, temps: int = 30
) -> FicheVariete:
    return FicheVariete(
        id=identifiant, source_principale=source, vegetarienne=vegetarienne, temps_total_min=temps
    )


def base_equilibree() -> list[FicheVariete]:
    """MIN_PAR_SOURCE recettes par source visée ; les sources végétales sont végétariennes."""
    vegetales = {"haricots_rouges", "lentilles_corail", "lentilles_vertes", "oeuf"}
    vegetales |= {"pois_chiches", "tofu"}
    return [
        fiche(f"{source}_{rang}", source, vegetarienne=source in vegetales, temps=10 + rang)
        for source in SOURCES_VISEES
        for rang in range(MIN_PAR_SOURCE)
    ]


def test_vegetarienne_sans_viande_volaille_porc_poisson_fruits_de_mer() -> None:
    assert est_vegetarienne([Regime.OEUF, Regime.PRODUIT_LAITIER])
    assert est_vegetarienne([])
    for regime in (Regime.VIANDE, Regime.VOLAILLE, Regime.PORC, Regime.POISSON):
        assert not est_vegetarienne([regime, Regime.OEUF])
    assert not est_vegetarienne([Regime.FRUITS_DE_MER])


def test_base_equilibree_atteint_tous_les_objectifs() -> None:
    synthese = synthese_variete(base_equilibree(), budget_tenu=True)
    assert all(objectif["atteint"] for objectif in synthese["objectifs"].values())
    assert synthese["recettes_comptees"] == len(SOURCES_VISEES) * MIN_PAR_SOURCE


def test_minimum_par_source_liste_les_sources_en_dessous() -> None:
    fiches = [f for f in base_equilibree() if f.id not in {"tofu_0", "saumon_0", "saumon_1"}]
    objectif = synthese_variete(fiches, budget_tenu=True)["objectifs"]["min_par_source"]
    assert objectif["cible"] == MIN_PAR_SOURCE
    assert objectif["valeur"] == {"saumon": 4, "tofu": 5}
    assert not objectif["atteint"]


def test_source_visee_absente_comptee_zero() -> None:
    fiches = [f for f in base_equilibree() if f.source_principale != "crevettes"]
    synthese = synthese_variete(fiches, budget_tenu=True)
    assert synthese["par_source"]["crevettes"] == 0
    assert synthese["objectifs"]["min_par_source"]["valeur"] == {"crevettes": 0}


def test_source_hors_liste_comptee_et_signalee() -> None:
    fiches = [*base_equilibree(), fiche("pates", "pates_completes")]
    synthese = synthese_variete(fiches, budget_tenu=True)
    assert synthese["par_source"]["pates_completes"] == 1
    assert synthese["sources_hors_liste"] == ["pates_completes"]


def test_par_source_trie_par_nombre_decroissant_puis_nom() -> None:
    fiches = [*base_equilibree(), fiche("poulet_x", "blanc_poulet")]
    par_source = synthese_variete(fiches, budget_tenu=True)["par_source"]
    assert next(iter(par_source)) == "blanc_poulet"
    assert list(par_source)[1:] == sorted(list(par_source)[1:])


def test_part_vegetarienne_au_dessus_de_20_pourcent() -> None:
    # 36 végétariennes, 6 par source ; 3 oeufs de plus : 9/39 = 23 %.
    fiches = [*base_equilibree(), *(fiche(f"o{i}", "oeuf", vegetarienne=True) for i in range(3))]
    synthese = synthese_variete(fiches, budget_tenu=True)
    objectif = synthese["objectifs"]["part_max_source_vegetarienne"]
    assert objectif["cible"] == 0.2
    assert objectif["valeur"] == {"oeuf": 0.23}
    assert not objectif["atteint"]
    assert synthese["vegetariennes"]["par_source"]["oeuf"] == 9


def test_part_vegetarienne_de_20_pourcent_exactement_admise() -> None:
    fiches = [fiche(f"v{i}", f"s{i % 5}", vegetarienne=True) for i in range(10)]
    objectif = synthese_variete(fiches, budget_tenu=True)["objectifs"][
        "part_max_source_vegetarienne"
    ]
    assert objectif["valeur"] == {}
    assert objectif["atteint"]


def test_recettes_rapides_15_min_inclus() -> None:
    fiches = [
        fiche("a", "oeuf", temps=15),
        fiche("b", "oeuf", temps=16),
        fiche("c", "tofu", temps=0),
    ]
    synthese = synthese_variete(fiches, budget_tenu=True)
    objectif = synthese["objectifs"]["min_15_min"]
    assert objectif["valeur"] == 2
    assert not objectif["atteint"]
    assert synthese["recettes_15_min"] == ["a", "c"]


def test_minimum_de_vegetariennes_et_budget_tenu() -> None:
    fiches = [fiche(f"v{i}", "oeuf", vegetarienne=True) for i in range(14)]
    objectifs = synthese_variete(fiches, budget_tenu=False)["objectifs"]
    assert objectifs["min_vegetariennes"] == {"cible": 15, "valeur": 14, "atteint": False}
    assert objectifs["budget_tenu"] == {"cible": True, "valeur": False, "atteint": False}


def test_recette_sans_source_comptee_a_part() -> None:
    synthese = synthese_variete([*base_equilibree(), fiche("vide", None)], budget_tenu=True)
    assert synthese["sans_source"] == ["vide"]
    assert None not in synthese["par_source"]
