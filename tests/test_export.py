"""Tests de la construction des sorties : recettes pour l'appli et rapport."""

from dataclasses import replace

from pipeline.budget import SourceProteines
from pipeline.export import (
    construire_rapport,
    construire_recettes,
    ingredients_a_ajouter,
    ingredients_a_relier,
)
from pipeline.modeles import (
    Allergene,
    Cuisine,
    Equipement,
    Etape,
    Ingredient,
    LettreNutriscore,
    LigneIngredient,
    Nutriments,
    ProfilNutritionnel,
    Rayon,
    Recette,
    RecetteValidee,
    Regime,
    Rejet,
    ResultatNutriscore,
    TypePlat,
    Unite,
)
from pipeline.prix import CoutRecette


def ingredient(
    identifiant: str,
    nom: str,
    poids_piece_g: float | None = None,
    code: int | None = 1,
    nom_piece: tuple[str, str] | None = None,
) -> Ingredient:
    return Ingredient(
        id=identifiant,
        nom=nom,
        code_ciqual=code,
        nova=1,
        exception_nova4=None,
        rayon=Rayon.CREMERIE,
        fruit_legume_legumineuse=False,
        viande_rouge=False,
        quantite_min_g=1,
        quantite_max_g=500,
        poids_piece_g=poids_piece_g,
        code_ciqual_cuit=None,
        approximation=None,
        absences_a_zero={},
        nom_piece=nom_piece,
    )


REFERENTIEL = {
    "oeuf": ingredient("oeuf", "Oeuf", poids_piece_g=50, nom_piece=("oeuf", "oeufs")),
    "epinards": ingredient("epinards", "Épinards"),
}


def recette(identifiant: str, *lignes: tuple[str, float, Unite]) -> Recette:
    return Recette(
        id=identifiant,
        nom="Omelette aux épinards",
        resume="Omelette rapide.",
        cuisine=Cuisine.FRANCAISE,
        type_plat=TypePlat.OMELETTE,
        temps_preparation_min=5,
        temps_cuisson_min=7,
        equipement=(Equipement.PLAQUES,),
        ingredients=tuple(LigneIngredient(i, q, u, None) for i, q, u in lignes),
        etapes=(Etape("Battre les oeufs.", 2), Etape("Cuire.")),
        astuce="Battre longuement.",
    )


NUTRIMENTS = Nutriments(
    energie_kj=1234.56,
    energie_kcal=None,
    proteines_g=21.04,
    glucides_g=3.0,
    sucres_g=1.26,
    lipides_g=None,
    ag_satures_g=4.449,
    fibres_g=2.0,
    sel_g=0.751,
)


def validee(identifiant: str, avertissements: list[str] | None = None) -> RecetteValidee:
    return RecetteValidee(
        recette=recette(identifiant, ("oeuf", 3, Unite.PIECE), ("epinards", 100, Unite.GRAMME)),
        profil=ProfilNutritionnel(
            masse_crue_g=250,
            masse_plat_g=212.345,
            par_portion=NUTRIMENTS,
            pour_100g=NUTRIMENTS,
            part_flv_pct=40,
            avertissements=[],
        ),
        nutriscore=ResultatNutriscore(
            points={}, points_negatifs=3, points_positifs=4, score=-1, lettre=LettreNutriscore.A
        ),
        avertissements=avertissements or [],
    )


def _cout_omelette() -> CoutRecette:
    return CoutRecette(
        cout_portion_eur=0.9012,
        complet=False,
        par_ingredient={"oeuf": 0.9012, "epinards": None},
        avertissements=("epinards : prix absent, coût non calculé",),
    )


COUTS = {identifiant: _cout_omelette() for identifiant in ("omelette", "a", "b", "c")}
SOURCES = {
    identifiant: (SourceProteines("oeuf", 0.82),) for identifiant in ("omelette", "a", "b", "c")
}


def test_recette_exportee_pour_l_appli() -> None:
    [sortie] = construire_recettes([validee("omelette")], REFERENTIEL, COUTS, SOURCES)
    assert sortie["id"] == "omelette"
    assert sortie["cuisine"] == "francaise"
    assert sortie["type_plat"] == "omelette"
    assert sortie["temps_total_min"] == 12
    assert sortie["equipement"] == ["plaques"]
    assert sortie["etapes"] == [
        {"texte": "Battre les oeufs.", "duree_min": 2},
        {"texte": "Cuire.", "duree_min": None},
    ]
    assert sortie["astuce"] == "Battre longuement."
    assert sortie["nutriscore"] == {"lettre": "A", "score": -1}


def test_ingredients_exportes_avec_unite_et_masse() -> None:
    [sortie] = construire_recettes([validee("omelette")], REFERENTIEL, COUTS, SOURCES)
    assert sortie["ingredients"] == [
        {
            "id": "oeuf",
            "nom": "Oeuf",
            "quantite": 3,
            "unite": "piece",
            "masse_g": 150,
            "nom_piece": {"singulier": "oeuf", "pluriel": "oeufs"},
            "rayon": "cremerie",
            "preparation": None,
            "cout_eur": 0.9,
            "placard": False,
            "mesure": None,
        },
        {
            "id": "epinards",
            "nom": "Épinards",
            "quantite": 100,
            "unite": "g",
            "masse_g": 100,
            "nom_piece": None,
            "rayon": "cremerie",
            "preparation": None,
            "cout_eur": None,
            "placard": False,
            "mesure": None,
        },
    ]


def test_nutriments_arrondis_a_une_decimale_et_none_conserve() -> None:
    [sortie] = construire_recettes([validee("omelette")], REFERENTIEL, COUTS, SOURCES)
    assert sortie["nutrition_par_portion"] == {
        "energie_kj": 1234.6,
        "energie_kcal": None,
        "proteines_g": 21.0,
        "glucides_g": 3.0,
        "sucres_g": 1.3,
        "lipides_g": None,
        "ag_satures_g": 4.4,
        "fibres_g": 2.0,
        "sel_g": 0.8,
    }
    assert sortie["masse_plat_g"] == 212


def test_recettes_triees_par_id() -> None:
    sorties = construire_recettes(
        [validee("b"), validee("a"), validee("c")], REFERENTIEL, COUTS, SOURCES
    )
    assert [s["id"] for s in sorties] == ["a", "b", "c"]


def test_ingredients_a_ajouter_regroupes_et_tries() -> None:
    recettes = [
        recette("r1", ("tempeh", 100, Unite.GRAMME), ("oeuf", 2, Unite.PIECE)),
        recette("r2", ("tempeh", 80, Unite.GRAMME), ("seitan", 50, Unite.GRAMME)),
        recette("r3", ("seitan", 50, Unite.GRAMME), ("tempeh", 90, Unite.GRAMME)),
        recette("r4", ("oeuf", 2, Unite.PIECE)),
    ]
    assert ingredients_a_ajouter(recettes, REFERENTIEL) == [
        {"ingredient": "tempeh", "recettes": ["r1", "r2", "r3"]},
        {"ingredient": "seitan", "recettes": ["r2", "r3"]},
    ]


def test_rapport() -> None:
    rapport = construire_rapport(
        validees=[validee("ok", ["oeuf : 600 g hors bornes"]), validee("ok2")],
        rejets=[
            Rejet("zz", ["protéines : 10 g"], []),
            Rejet("aa", ["tempeh : absent du référentiel d'ingrédients"], ["x"]),
        ],
        manquants=[{"ingredient": "tempeh", "recettes": ["aa"]}],
        a_relier=[{"ingredient": "quinoa", "recettes": ["aa"]}],
        prix={"prix_absents": [{"ingredient": "epinards", "recettes": ["ok"]}]},
        budget={"mediane_eur": 2.1},
        variete={"recettes_comptees": 2},
        controle_etapes={"identiques": True},
    )
    assert rapport == {
        "resume": {"validees": 2, "rejetees": 2},
        "ingredients_a_ajouter": [{"ingredient": "tempeh", "recettes": ["aa"]}],
        "ingredients_a_relier": [{"ingredient": "quinoa", "recettes": ["aa"]}],
        "rejets": [
            {
                "id": "aa",
                "motifs": ["tempeh : absent du référentiel d'ingrédients"],
                "avertissements": ["x"],
            },
            {"id": "zz", "motifs": ["protéines : 10 g"], "avertissements": []},
        ],
        "avertissements": [{"id": "ok", "avertissements": ["oeuf : 600 g hors bornes"]}],
        "prix": {"prix_absents": [{"ingredient": "epinards", "recettes": ["ok"]}]},
        "budget": {"mediane_eur": 2.1},
        "variete": {"recettes_comptees": 2},
        "controle_etapes": {"identiques": True},
    }


def test_ingredients_a_relier() -> None:
    referentiel = {
        **REFERENTIEL,
        "quinoa": ingredient("quinoa", "Quinoa", code=None),
        "lentilles": ingredient("lentilles", "Lentilles", code=None),
    }
    recettes = [
        recette("r1", ("quinoa", 60, Unite.GRAMME), ("oeuf", 2, Unite.PIECE)),
        recette("r2", ("quinoa", 50, Unite.GRAMME), ("tempeh", 50, Unite.GRAMME)),
    ]
    # Seuls les ingrédients utilisés par une recette sont listés ; "tempeh",
    # inconnu, relève de ingredients_a_ajouter.
    assert ingredients_a_relier(recettes, referentiel) == [
        {"ingredient": "quinoa", "recettes": ["r1", "r2"]}
    ]


def test_cout_par_portion_exporte() -> None:
    [sortie] = construire_recettes([validee("omelette")], REFERENTIEL, COUTS, SOURCES)
    assert sortie["cout_portion"] == {
        "eur": 0.9,
        "complet": False,
        "ingredients_sans_cout": ["epinards"],
    }


def test_sources_de_proteines_exportees_par_part_decroissante() -> None:
    sources = {"omelette": (SourceProteines("oeuf", 0.6), SourceProteines("epinards", 0.35))}
    [sortie] = construire_recettes([validee("omelette")], REFERENTIEL, COUTS, sources)
    assert sortie["sources_proteines"] == ["oeuf", "epinards"]


def test_etiquettes_de_la_recette_reunion_de_celles_des_ingredients() -> None:
    referentiel = {
        "oeuf": replace(REFERENTIEL["oeuf"], regimes=(Regime.OEUF,), allergenes=(Allergene.OEUFS,)),
        "epinards": replace(
            REFERENTIEL["epinards"],
            regimes=(Regime.PRODUIT_LAITIER,),
            allergenes=(Allergene.LAIT, Allergene.OEUFS),
        ),
    }
    [sortie] = construire_recettes([validee("omelette")], referentiel, COUTS, SOURCES)
    assert sortie["regimes"] == ["oeuf", "produit_laitier"]
    assert sortie["allergenes"] == ["lait", "oeufs"]


def test_recette_sans_etiquette() -> None:
    [sortie] = construire_recettes([validee("omelette")], REFERENTIEL, COUTS, SOURCES)
    assert sortie["regimes"] == []
    assert sortie["allergenes"] == []


def test_ingredient_de_placard_exporte() -> None:
    referentiel = {**REFERENTIEL, "epinards": replace(REFERENTIEL["epinards"], placard=True)}
    [sortie] = construire_recettes([validee("omelette")], referentiel, COUTS, SOURCES)
    assert [ligne["placard"] for ligne in sortie["ingredients"]] == [False, True]


def test_mesure_menagere_et_references_des_etapes() -> None:
    referentiel = {
        **REFERENTIEL,
        "sel": replace(ingredient("sel", "Sel"), g_par_cuillere_a_cafe=6.0, source_cuillere="USDA"),
    }
    base = validee("omelette")
    plat = replace(
        base,
        recette=replace(
            base.recette,
            ingredients=(
                *base.recette.ingredients,
                LigneIngredient("sel", 0.5, Unite.GRAMME, None),
            ),
            etapes=(Etape("Battre les oeufs avec {sel} de sel.", 2), Etape("Cuire {epinards}.")),
        ),
    )
    cout = replace(_cout_omelette(), par_ingredient={"oeuf": 0.9, "epinards": None, "sel": 0.01})
    [sortie] = construire_recettes([plat], referentiel, {"omelette": cout}, SOURCES)
    mesures = {ligne["id"]: ligne["mesure"] for ligne in sortie["ingredients"]}
    assert mesures == {"oeuf": None, "epinards": None, "sel": "1 pincée"}
    assert [etape["texte"] for etape in sortie["etapes"]] == [
        "Battre les oeufs avec 1 pincée de sel.",
        "Cuire 100 g.",
    ]
