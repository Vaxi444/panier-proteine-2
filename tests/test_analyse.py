"""Tests de l'analyse stricte des recettes et des ingrédients du référentiel."""

import copy
from typing import Any

import pytest

from pipeline.analyse import ErreurAnalyse, analyser_ingredient, analyser_recette
from pipeline.modeles import (
    Allergene,
    Cuisine,
    Equipement,
    Etape,
    Rayon,
    Regime,
    TypePlat,
    Unite,
)


def recette_valide() -> dict[str, Any]:
    return {
        "version_schema": 2,
        "id": "bowl_pois_chiches_feta",
        "nom": "Bowl pois chiches, feta et concombre",
        "resume": "Bowl frais et rapide, sans cuisson.",
        "cuisine": "mediterraneenne",
        "type_plat": "bowl",
        "temps_preparation_min": 10,
        "temps_cuisson_min": 0,
        "equipement": [],
        "ingredients": [
            {
                "ingredient": "pois_chiches_cuits",
                "quantite": 150,
                "unite": "g",
                "preparation": "rincés",
            },
            {"ingredient": "oeuf", "quantite": 2, "unite": "piece", "preparation": None},
        ],
        "etapes": [
            {"texte": "Rincer 150 g de pois chiches.", "duree_min": 2},
            {"texte": "Les égoutter."},
            {"texte": "Couper la feta en dés.", "duree_min": 2},
            {"texte": "Écaler les oeufs durs."},
            {"texte": "Mélanger le tout.", "duree_min": 1},
            {"texte": "Servir aussitôt."},
        ],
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
        "poids_piece_g": None,
        "nom_piece": None,
        "source_poids_piece": None,
        "code_ciqual_cuit": None,
        "approximation": None,
        "absences_a_zero": {},
        "prix_kg_plausible": None,
        "regimes": [],
        "allergenes": [],
        "justification_etiquettes": "pois chiches, eau, sel : aucune étiquette",
        "placard": False,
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
    assert recette.ingredients[0].quantite == 150.0
    assert recette.ingredients[0].unite is Unite.GRAMME
    assert recette.ingredients[0].preparation == "rincés"
    assert recette.ingredients[1].quantite == 2.0
    assert recette.ingredients[1].unite is Unite.PIECE
    assert recette.ingredients[1].preparation is None
    assert len(recette.etapes) == 6
    assert recette.etapes[0] == Etape("Rincer 150 g de pois chiches.", 2)
    assert recette.etapes[1] == Etape("Les égoutter.", None)
    assert recette.astuce is None


def test_astuce_facultative_analysee() -> None:
    donnees = recette_valide()
    donnees["astuce"] = "Ajouter la feta au dernier moment."
    assert analyser_recette(donnees).astuce == "Ajouter la feta au dernier moment."


@pytest.mark.parametrize("astuce", ["", "  ", None, 3, "x" * 201])
def test_astuce_invalide(astuce: object) -> None:
    donnees = recette_valide()
    donnees["astuce"] = astuce
    assert any("astuce" in e for e in erreurs_recette(donnees))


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
    donnees["version_schema"] = 1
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
    donnees["ingredients"][0]["quantite"] = quantite
    assert any("quantite" in e for e in erreurs_recette(donnees))


def test_quantite_decimale_acceptee() -> None:
    donnees = recette_valide()
    donnees["ingredients"][0]["quantite"] = 7.5
    assert analyser_recette(donnees).ingredients[0].quantite == 7.5


def test_unite_hors_enum() -> None:
    donnees = recette_valide()
    donnees["ingredients"][0]["unite"] = "tasse"
    assert any("tasse" in e for e in erreurs_recette(donnees))


def test_demi_piece_acceptee() -> None:
    donnees = recette_valide()
    donnees["ingredients"][1]["quantite"] = 0.5
    assert analyser_recette(donnees).ingredients[1].quantite == 0.5


@pytest.mark.parametrize(
    ("ecrite", "lue"),
    [
        (0.25, 0.25),
        (0.33, 1 / 3),
        (0.67, 2 / 3),
        (0.75, 0.75),
        (1.33, 4 / 3),
        (1.5, 1.5),
        (2, 2.0),
    ],
)
def test_pieces_en_quarts_ou_en_tiers(ecrite: float, lue: float) -> None:
    donnees = recette_valide()
    donnees["ingredients"][1]["quantite"] = ecrite
    assert analyser_recette(donnees).ingredients[1].quantite == pytest.approx(lue, abs=1e-12)


def test_tiers_lus_exacts() -> None:
    donnees = recette_valide()
    donnees["ingredients"][1]["quantite"] = 0.33
    assert analyser_recette(donnees).ingredients[1].quantite * 3 == 1.0


@pytest.mark.parametrize("quantite", [0.3, 0.2, 0.1, 0.6, 1.1, 0.125, 0.34])
def test_pieces_hors_quarts_et_tiers_refusees(quantite: float) -> None:
    donnees = recette_valide()
    donnees["ingredients"][1]["quantite"] = quantite
    assert any("quarts ou en tiers" in e for e in erreurs_recette(donnees))


def test_grammes_sans_contrainte_de_fraction() -> None:
    donnees = recette_valide()
    donnees["ingredients"][0]["quantite"] = 0.3
    assert analyser_recette(donnees).ingredients[0].quantite == 0.3


def test_dans_le_liquide_faux_par_defaut() -> None:
    assert analyser_recette(recette_valide()).ingredients[0].dans_le_liquide is False


def test_dans_le_liquide() -> None:
    donnees = recette_valide()
    donnees["ingredients"][0]["dans_le_liquide"] = True
    assert analyser_recette(donnees).ingredients[0].dans_le_liquide is True


def test_dans_le_liquide_non_booleen() -> None:
    donnees = recette_valide()
    donnees["ingredients"][0]["dans_le_liquide"] = "oui"
    assert any("dans_le_liquide" in e for e in erreurs_recette(donnees))


def test_ligne_ingredient_cle_inconnue() -> None:
    donnees = recette_valide()
    donnees["ingredients"][0]["mesure"] = "g"
    assert any("mesure" in e for e in erreurs_recette(donnees))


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


@pytest.mark.parametrize("nombre", [5, 11])
def test_nombre_d_etapes_hors_6_a_10(nombre: int) -> None:
    donnees = recette_valide()
    donnees["etapes"] = [{"texte": f"Étape {i}."} for i in range(nombre)]
    assert any("etapes" in e for e in erreurs_recette(donnees))


@pytest.mark.parametrize("nombre", [6, 10])
def test_6_a_10_etapes_acceptees(nombre: int) -> None:
    donnees = recette_valide()
    donnees["etapes"] = [{"texte": f"Étape {i}."} for i in range(nombre)]
    assert len(analyser_recette(donnees).etapes) == nombre


def test_ancien_format_texte_seul_rejete() -> None:
    donnees = recette_valide()
    donnees["etapes"] = [f"Étape {i}." for i in range(6)]
    assert any("etapes[0]" in e for e in erreurs_recette(donnees))


def avec_etape(etape: object) -> dict[str, Any]:
    donnees = recette_valide()
    donnees["etapes"][2] = etape
    return donnees


def test_etape_trop_longue() -> None:
    assert any("etapes[2]" in e for e in erreurs_recette(avec_etape({"texte": "x" * 251})))


def test_etape_vide() -> None:
    assert any("etapes[2]" in e for e in erreurs_recette(avec_etape({"texte": "  "})))


def test_etape_sans_texte() -> None:
    assert any("texte" in e for e in erreurs_recette(avec_etape({"duree_min": 3})))


def test_etape_cle_inconnue() -> None:
    erreurs = erreurs_recette(avec_etape({"texte": "Cuire.", "temperature": 180}))
    assert any("temperature" in e for e in erreurs)


@pytest.mark.parametrize("duree", [0, -1, 2.5, "5", True, None])
def test_duree_invalide(duree: object) -> None:
    erreurs = erreurs_recette(avec_etape({"texte": "Cuire.", "duree_min": duree}))
    assert any("duree_min" in e for e in erreurs)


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
    donnees["ingredients"][0]["quantite"] = 0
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


def test_ingredient_nouveaux_champs_analyses() -> None:
    donnees = ingredient_valide()
    donnees.update(
        {
            "poids_piece_g": 50,
            "nom_piece": {"singulier": "oeuf", "pluriel": "oeufs"},
            "source_poids_piece": "USDA FoodData Central 171287, 1 large",
            "code_ciqual_cuit": 20507,
            "approximation": "aliment Ciqual le plus proche",
            "absences_a_zero": {"sucres_g": "viande crue, pas de glucides"},
        }
    )
    ingredient = analyser_ingredient(donnees)
    assert ingredient.poids_piece_g == 50.0
    assert ingredient.nom_piece == ("oeuf", "oeufs")
    assert ingredient.source_poids_piece == "USDA FoodData Central 171287, 1 large"
    assert ingredient.code_ciqual_cuit == 20507
    assert ingredient.approximation == "aliment Ciqual le plus proche"
    assert ingredient.absences_a_zero == {"sucres_g": "viande crue, pas de glucides"}


def test_valeurs_par_defaut_du_referentiel() -> None:
    ingredient = analyser_ingredient(ingredient_valide())
    assert ingredient.poids_piece_g is None
    assert ingredient.nom_piece is None
    assert ingredient.source_poids_piece is None
    assert ingredient.code_ciqual_cuit is None
    assert ingredient.approximation is None
    assert ingredient.absences_a_zero == {}


@pytest.mark.parametrize("poids", [0, -50, "50"])
def test_poids_piece_invalide(poids: object) -> None:
    donnees = ingredient_valide()
    donnees["poids_piece_g"] = poids
    assert any("poids_piece_g" in e for e in erreurs_ingredient(donnees))


def test_poids_piece_sans_nom_piece() -> None:
    donnees = ingredient_valide()
    donnees["poids_piece_g"] = 5
    assert any("nom_piece" in e for e in erreurs_ingredient(donnees))


def test_poids_piece_sans_source() -> None:
    donnees = ingredient_valide()
    donnees["poids_piece_g"] = 5
    donnees["nom_piece"] = {"singulier": "gousse d'ail", "pluriel": "gousses d'ail"}
    assert any("source_poids_piece" in e for e in erreurs_ingredient(donnees))


def test_source_poids_piece_vide_refusee() -> None:
    donnees = ingredient_valide()
    donnees["poids_piece_g"] = 5
    donnees["nom_piece"] = {"singulier": "gousse d'ail", "pluriel": "gousses d'ail"}
    donnees["source_poids_piece"] = " "
    assert any("source_poids_piece" in e for e in erreurs_ingredient(donnees))


def test_source_poids_piece_sans_poids_piece() -> None:
    donnees = ingredient_valide()
    donnees["source_poids_piece"] = "USDA"
    assert any("source_poids_piece" in e for e in erreurs_ingredient(donnees))


def test_nom_piece_sans_poids_piece() -> None:
    donnees = ingredient_valide()
    donnees["nom_piece"] = {"singulier": "gousse d'ail", "pluriel": "gousses d'ail"}
    assert any("nom_piece" in e for e in erreurs_ingredient(donnees))


@pytest.mark.parametrize(
    "nom_piece",
    [
        "oeuf",
        ["oeuf", "oeufs"],
        {"singulier": "oeuf"},
        {"singulier": "", "pluriel": "oeufs"},
        {"singulier": "oeuf", "pluriel": "oeufs", "autre": "x"},
    ],
)
def test_nom_piece_invalide(nom_piece: object) -> None:
    donnees = ingredient_valide()
    donnees["poids_piece_g"] = 50
    donnees["source_poids_piece"] = "USDA"
    donnees["nom_piece"] = nom_piece
    assert any("nom_piece" in e for e in erreurs_ingredient(donnees))


@pytest.mark.parametrize("code", [0, -3, "20507", 1.5])
def test_code_ciqual_cuit_invalide(code: object) -> None:
    donnees = ingredient_valide()
    donnees["code_ciqual_cuit"] = code
    assert any("code_ciqual_cuit" in e for e in erreurs_ingredient(donnees))


def test_code_ciqual_cuit_identique_au_code_cru() -> None:
    donnees = ingredient_valide()
    donnees["code_ciqual_cuit"] = donnees["code_ciqual"]
    assert any("code_ciqual_cuit" in e for e in erreurs_ingredient(donnees))


def test_code_ciqual_cuit_sans_code_cru() -> None:
    donnees = ingredient_valide()
    donnees["code_ciqual"] = None
    donnees["code_ciqual_cuit"] = 20507
    assert any("code_ciqual_cuit" in e for e in erreurs_ingredient(donnees))


def test_approximation_vide_refusee() -> None:
    donnees = ingredient_valide()
    donnees["approximation"] = " "
    assert any("approximation" in e for e in erreurs_ingredient(donnees))


@pytest.mark.parametrize("nutriment", ["fibres_g", "proteines_g", "glucides_g", "vitamine_c"])
def test_absence_a_zero_limitee_aux_nutriments_negatifs(nutriment: str) -> None:
    donnees = ingredient_valide()
    donnees["absences_a_zero"] = {nutriment: "justification"}
    assert any(nutriment in e for e in erreurs_ingredient(donnees))


def test_absence_a_zero_exige_une_justification() -> None:
    donnees = ingredient_valide()
    donnees["absences_a_zero"] = {"sel_g": ""}
    assert any("sel_g" in e for e in erreurs_ingredient(donnees))


def test_absences_a_zero_doit_etre_un_objet() -> None:
    donnees = ingredient_valide()
    donnees["absences_a_zero"] = ["sel_g"]
    assert any("absences_a_zero" in e for e in erreurs_ingredient(donnees))


def test_code_ciqual_vide_accepte_en_attendant_ciqual() -> None:
    donnees = ingredient_valide()
    donnees["code_ciqual"] = None
    assert analyser_ingredient(donnees).code_ciqual is None


def test_fourchette_de_prix() -> None:
    donnees = ingredient_valide()
    donnees["prix_kg_plausible"] = {"min": 1.5, "max": 6}
    assert analyser_ingredient(donnees).prix_kg_plausible == (1.5, 6.0)


@pytest.mark.parametrize(
    "valeur",
    [{"min": 6, "max": 1.5}, {"min": 0, "max": 3}, {"min": 1}, {"min": 1, "max": "2"}, [1, 2]],
)
def test_fourchette_de_prix_invalide(valeur: object) -> None:
    donnees = ingredient_valide()
    donnees["prix_kg_plausible"] = valeur
    assert any("prix_kg_plausible" in e for e in erreurs_ingredient(donnees))


# --- Étiquettes de régime et allergènes (SPEC section 12) ---


def test_etiquettes_analysees() -> None:
    donnees = ingredient_valide()
    donnees.update(
        {
            "rayon": "epicerie",
            "regimes": [],
            "allergenes": ["soja", "gluten"],
            "justification_etiquettes": "sauce soja brassée avec du blé",
        }
    )
    ingredient = analyser_ingredient(donnees)
    assert ingredient.regimes == ()
    assert ingredient.allergenes == (Allergene.GLUTEN, Allergene.SOJA)
    assert ingredient.justification_etiquettes == "sauce soja brassée avec du blé"


@pytest.mark.parametrize("cle", ["regimes", "allergenes", "justification_etiquettes"])
def test_etiquettes_obligatoires(cle: str) -> None:
    donnees = ingredient_valide()
    del donnees[cle]
    assert any(cle in e for e in erreurs_ingredient(donnees))


@pytest.mark.parametrize(
    ("cle", "valeur"),
    [
        ("regimes", ["vegan"]),
        ("regimes", "volaille"),
        ("allergenes", ["arachide"]),
        ("allergenes", ["lait", "lait"]),
        ("allergenes", None),
    ],
)
def test_etiquettes_invalides(cle: str, valeur: object) -> None:
    donnees = ingredient_valide()
    donnees[cle] = valeur
    assert any(cle in e for e in erreurs_ingredient(donnees))


def test_quatorze_allergenes_du_reglement() -> None:
    assert {a.value for a in Allergene} == {
        "gluten",
        "crustaces",
        "oeufs",
        "poissons",
        "arachides",
        "soja",
        "lait",
        "fruits_a_coque",
        "celeri",
        "moutarde",
        "sesame",
        "sulfites",
        "lupin",
        "mollusques",
    }
    assert {r.value for r in Regime} == {
        "viande",
        "volaille",
        "porc",
        "poisson",
        "fruits_de_mer",
        "oeuf",
        "produit_laitier",
    }


@pytest.mark.parametrize("rayon", ["epicerie", "conserves", "cremerie", "surgeles", "boulangerie"])
def test_justification_obligatoire_hors_produit_frais_brut(rayon: str) -> None:
    donnees = ingredient_valide()
    donnees["rayon"] = rayon
    donnees["justification_etiquettes"] = None
    assert any("justification_etiquettes" in e for e in erreurs_ingredient(donnees))


@pytest.mark.parametrize("rayon", ["fruits_legumes", "boucherie", "poissonnerie", "aucun"])
def test_justification_facultative_pour_un_produit_frais_brut(rayon: str) -> None:
    donnees = ingredient_valide()
    donnees["rayon"] = rayon
    donnees["justification_etiquettes"] = None
    if rayon == "poissonnerie":
        donnees["regimes"] = ["poisson"]
        donnees["allergenes"] = ["poissons"]
    assert analyser_ingredient(donnees).justification_etiquettes is None


@pytest.mark.parametrize(
    ("regimes", "allergenes", "attendu"),
    [
        (["poisson"], [], "poisson"),
        ([], ["poissons"], "poisson"),
        (["oeuf"], [], "oeuf"),
        ([], ["oeufs"], "oeuf"),
        (["produit_laitier"], [], "lait"),
        ([], ["crustaces"], "fruits_de_mer"),
        ([], ["mollusques"], "fruits_de_mer"),
        (["porc"], [], "viande"),
    ],
)
def test_coherence_regimes_allergenes(
    regimes: list[str], allergenes: list[str], attendu: str
) -> None:
    donnees = ingredient_valide()
    donnees["regimes"] = regimes
    donnees["allergenes"] = allergenes
    assert any(attendu in e for e in erreurs_ingredient(donnees))


@pytest.mark.parametrize(
    ("regimes", "allergenes"),
    [
        (["poisson"], ["poissons"]),
        (["oeuf"], ["oeufs"]),
        (["produit_laitier"], ["lait"]),
        # Lysozyme d'oeuf dans certains fromages : allergène oeufs sans régime oeuf.
        (["produit_laitier"], ["lait", "oeufs"]),
        (["fruits_de_mer"], ["crustaces", "sulfites"]),
        (["viande", "porc"], []),
        (["volaille"], []),
    ],
)
def test_coherence_respectee(regimes: list[str], allergenes: list[str]) -> None:
    donnees = ingredient_valide()
    donnees["regimes"] = regimes
    donnees["allergenes"] = allergenes
    ingredient = analyser_ingredient(donnees)
    assert [r.value for r in ingredient.regimes] == sorted(regimes)


def test_poissonnerie_exige_poisson_ou_fruits_de_mer() -> None:
    donnees = ingredient_valide()
    donnees["rayon"] = "poissonnerie"
    assert any("poissonnerie" in e for e in erreurs_ingredient(donnees))


# --- Placard : ingrédients de fond de placard (liste de courses) ---


def test_placard_analyse() -> None:
    donnees = ingredient_valide()
    donnees["placard"] = True
    assert analyser_ingredient(donnees).placard is True
    assert analyser_ingredient(ingredient_valide()).placard is False


@pytest.mark.parametrize("valeur", [None, "oui", 1])
def test_placard_booleen_obligatoire(valeur: object) -> None:
    donnees = ingredient_valide()
    donnees["placard"] = valeur
    assert any("placard" in e for e in erreurs_ingredient(donnees))


def test_placard_cle_obligatoire() -> None:
    donnees = ingredient_valide()
    del donnees["placard"]
    assert any("placard" in e for e in erreurs_ingredient(donnees))


# --- Mesures ménagères ---


def test_reference_d_etape_vers_un_ingredient_de_la_recette() -> None:
    donnees = recette_valide()
    donnees["etapes"][0]["texte"] = "Rincer {pois_chiches_cuits} de pois chiches."
    assert (
        analyser_recette(donnees).etapes[0].texte == "Rincer {pois_chiches_cuits} de pois chiches."
    )


def test_reference_d_etape_inconnue_rejetee() -> None:
    donnees = recette_valide()
    donnees["etapes"][0]["texte"] = "Ajouter {cumin} de cumin."
    assert any("{cumin}" in e for e in erreurs_recette(donnees))


def test_reference_d_etape_vers_un_ingredient_en_pieces_rejetee() -> None:
    donnees = recette_valide()
    donnees["etapes"][0]["texte"] = "Battre {oeuf}."
    assert any("{oeuf}" in e for e in erreurs_recette(donnees))


def test_reference_dans_l_astuce_rejetee() -> None:
    donnees = recette_valide()
    donnees["astuce"] = "Moins de {pois_chiches_cuits}."
    assert any("astuce" in e for e in erreurs_recette(donnees))


def test_conversion_en_cuilleres_analysee() -> None:
    donnees = ingredient_valide()
    donnees["g_par_cuillere_a_cafe"] = 2.1
    donnees["source_cuillere"] = "USDA FoodData Central SR Legacy 170923, 1 tsp = 2,1 g"
    ingredient = analyser_ingredient(donnees)
    assert ingredient.g_par_cuillere_a_cafe == 2.1
    assert ingredient.source_cuillere is not None


def test_conversion_en_cuilleres_facultative() -> None:
    ingredient = analyser_ingredient(ingredient_valide())
    assert ingredient.g_par_cuillere_a_cafe is None
    assert ingredient.source_cuillere is None


def test_conversion_sans_source_refusee() -> None:
    donnees = ingredient_valide()
    donnees["g_par_cuillere_a_cafe"] = 2.1
    assert any("source_cuillere" in e for e in erreurs_ingredient(donnees))


def test_source_sans_conversion_refusee() -> None:
    donnees = ingredient_valide()
    donnees["source_cuillere"] = "USDA"
    assert any("source_cuillere" in e for e in erreurs_ingredient(donnees))


@pytest.mark.parametrize("valeur", [0, -1, "2", None])
def test_conversion_invalide(valeur: object) -> None:
    donnees = ingredient_valide()
    donnees["g_par_cuillere_a_cafe"] = valeur
    donnees["source_cuillere"] = "USDA"
    assert any("g_par_cuillere_a_cafe" in e for e in erreurs_ingredient(donnees))
