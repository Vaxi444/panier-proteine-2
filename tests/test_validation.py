"""Tests de la validation d'une recette (critères "sain" de la SPEC, section 5).

Les valeurs nutritionnelles ci-dessous sont FICTIVES, choisies pour viser
une classe Nutri-Score précise ; elles ne viennent pas de Ciqual.
"""

from dataclasses import replace

import pytest

from pipeline.modeles import (
    AlimentCiqual,
    Cuisine,
    Etape,
    Ingredient,
    LettreNutriscore,
    LigneIngredient,
    Nutriments,
    Rayon,
    Recette,
    RecetteValidee,
    Rejet,
    TypePlat,
    Unite,
)
from pipeline.validation import valider_recette


def valeurs(
    energie_kj: float,
    proteines_g: float,
    sucres_g: float = 0,
    ag_satures_g: float = 0,
    sel_g: float = 0,
    fibres_g: float = 0,
) -> dict[str, float | None]:
    return Nutriments(
        energie_kj=energie_kj,
        energie_kcal=energie_kj / 4.184,
        proteines_g=proteines_g,
        glucides_g=0,
        sucres_g=sucres_g,
        lipides_g=ag_satures_g,
        ag_satures_g=ag_satures_g,
        fibres_g=fibres_g,
        sel_g=sel_g,
    ).en_dict()


TABLE = {
    1: AlimentCiqual("Volaille", valeurs(500, 23, ag_satures_g=1, sel_g=0.2)),
    2: AlimentCiqual("Légume", valeurs(100, 1, sucres_g=3, fibres_g=3.5)),
    3: AlimentCiqual("Charcuterie", valeurs(1500, 15, ag_satures_g=10, sel_g=3)),
    # Viande riche : 7 points négatifs, 7 points protéines -> A, ou C si plafonnée.
    4: AlimentCiqual("Viande riche", valeurs(900, 25, ag_satures_g=4, sel_g=0.5)),
    # Fromage : 4 + 5 + 4 = 13 points négatifs, protéines non comptées -> score 13, D.
    5: AlimentCiqual("Fromage", valeurs(1400, 25, ag_satures_g=6, sel_g=1)),
    # Tofu : 20 g de protéines pour 100 g, pour viser pile le seuil de 18 g.
    6: AlimentCiqual("Tofu", valeurs(500, 20)),
}


def ingredient(
    identifiant: str,
    code: int,
    *,
    flv: bool = False,
    viande_rouge: bool = False,
    nova: int = 1,
    exception: str | None = None,
    poids_piece_g: float | None = None,
) -> Ingredient:
    return Ingredient(
        id=identifiant,
        nom=identifiant,
        code_ciqual=code,
        nova=nova,
        exception_nova4=exception,
        rayon=Rayon.EPICERIE,
        fruit_legume_legumineuse=flv,
        viande_rouge=viande_rouge,
        quantite_min_g=5,
        quantite_max_g=250,
        poids_piece_g=poids_piece_g,
        code_ciqual_cuit=None,
        approximation=None,
        absences_a_zero={},
    )


REFERENTIEL = {
    "epice": ingredient("epice", 2),
    "epice_convertie": replace(
        ingredient("epice_convertie", 2), g_par_cuillere_a_cafe=2.0, source_cuillere="USDA"
    ),
    "poulet": ingredient("poulet", 1),
    # Densité fictive : les tests de bornes ne portent pas sur les mesures ménagères.
    "legume": replace(
        ingredient("legume", 2, flv=True), g_par_cuillere_a_cafe=3.0, source_cuillere="fictive"
    ),
    "charcuterie": ingredient("charcuterie", 3),
    "porc_gras": ingredient("porc_gras", 4, viande_rouge=True),
    "dinde_grasse": ingredient("dinde_grasse", 4),
    "fromage": ingredient("fromage", 5),
    "tofu": ingredient("tofu", 6),
    "oeuf": ingredient("oeuf", 6, poids_piece_g=50),
    "sauce_industrielle": ingredient("sauce_industrielle", 2, nova=4),
    "sauce_soja": ingredient("sauce_soja", 2, nova=4, exception="condiment, petite quantité"),
}


def recette(*lignes: tuple[str, float] | tuple[str, float, Unite]) -> Recette:
    return recette_unites(
        *((*ligne, Unite.GRAMME) if len(ligne) == 2 else ligne for ligne in lignes)
    )


def recette_unites(*lignes: tuple[str, float, Unite]) -> Recette:
    return Recette(
        id="test",
        nom="Test",
        resume="Test.",
        cuisine=Cuisine.FRANCAISE,
        type_plat=TypePlat.POELEE,
        temps_preparation_min=10,
        temps_cuisson_min=10,
        equipement=(),
        ingredients=tuple(
            LigneIngredient(nom, quantite, unite, None) for nom, quantite, unite in lignes
        ),
        etapes=(Etape("Cuire."),),
    )


def motifs(r: Recette) -> list[str]:
    resultat = valider_recette(r, REFERENTIEL, TABLE)
    assert isinstance(resultat, Rejet), "la recette aurait dû être rejetée"
    assert resultat.recette_id == "test"
    return resultat.motifs


def test_recette_conforme_validee() -> None:
    # 150 g volaille + 150 g légume : 0 point négatif, score -5 -> A, 36 g de protéines.
    resultat = valider_recette(recette(("poulet", 150), ("legume", 150)), REFERENTIEL, TABLE)
    assert isinstance(resultat, RecetteValidee)
    assert resultat.profil.par_portion.proteines_g == pytest.approx(36.0)
    assert resultat.nutriscore.lettre is LettreNutriscore.A


def test_proteines_insuffisantes() -> None:
    messages = motifs(recette(("legume", 200)))
    assert any("protéines" in m and "18" in m for m in messages)


def test_proteines_pile_au_seuil_acceptees() -> None:
    resultat = valider_recette(recette(("tofu", 90)), REFERENTIEL, TABLE)
    assert isinstance(resultat, RecetteValidee)
    assert resultat.profil.par_portion.proteines_g == pytest.approx(18.0)


def test_proteines_juste_sous_le_seuil_rejetees() -> None:
    messages = motifs(recette(("tofu", 89)))
    assert any("protéines" in m and "17.8" in m for m in messages)


def test_nutriscore_c_accepte() -> None:
    resultat = valider_recette(recette(("porc_gras", 200)), REFERENTIEL, TABLE)
    assert isinstance(resultat, RecetteValidee)
    assert resultat.nutriscore.lettre is LettreNutriscore.C


def test_nutriscore_d_rejete() -> None:
    messages = motifs(recette(("fromage", 150)))
    assert messages == ["Nutri-Score D (score 13), A, B ou C exigé"]


def test_nutriscore_e_rejete() -> None:
    messages = motifs(recette(("charcuterie", 150)))
    assert messages == [m for m in messages if "Nutri-Score E" in m]
    assert messages


def test_plafond_viande_rouge_applique_des_qu_un_ingredient_est_marque() -> None:
    sans_viande_rouge = valider_recette(recette(("dinde_grasse", 200)), REFERENTIEL, TABLE)
    assert isinstance(sans_viande_rouge, RecetteValidee)
    assert sans_viande_rouge.nutriscore.lettre is LettreNutriscore.A

    avec_viande_rouge = valider_recette(recette(("porc_gras", 200)), REFERENTIEL, TABLE)
    assert isinstance(avec_viande_rouge, RecetteValidee)
    assert avec_viande_rouge.nutriscore.lettre is LettreNutriscore.C


def test_plafond_viande_rouge_meme_minoritaire() -> None:
    resultat = valider_recette(
        recette(("poulet", 150), ("legume", 150), ("porc_gras", 10)), REFERENTIEL, TABLE
    )
    assert isinstance(resultat, RecetteValidee)
    assert resultat.nutriscore.points["proteines"] <= 2


def test_ingredient_nova4_sans_exception_rejete() -> None:
    messages = motifs(recette(("poulet", 150), ("legume", 150), ("sauce_industrielle", 10)))
    assert messages == ["sauce_industrielle : ingrédient ultra-transformé (NOVA 4) non toléré"]


def test_ingredient_nova4_avec_exception_accepte() -> None:
    resultat = valider_recette(
        recette(("poulet", 150), ("legume", 150), ("sauce_soja", 10)), REFERENTIEL, TABLE
    )
    assert isinstance(resultat, RecetteValidee)


@pytest.mark.parametrize("quantite", [4, 251])
def test_quantite_hors_bornes_acceptee_avec_avertissement(quantite: float) -> None:
    resultat = valider_recette(recette(("poulet", 150), ("legume", quantite)), REFERENTIEL, TABLE)
    assert isinstance(resultat, RecetteValidee)
    assert len(resultat.avertissements) == 1
    assert "legume" in resultat.avertissements[0]
    assert "bornes" in resultat.avertissements[0]


@pytest.mark.parametrize("quantite", [5, 250])
def test_quantite_aux_bornes_sans_avertissement(quantite: float) -> None:
    resultat = valider_recette(recette(("poulet", 150), ("legume", quantite)), REFERENTIEL, TABLE)
    assert isinstance(resultat, RecetteValidee)
    assert resultat.avertissements == []


def test_avertissement_conserve_sur_une_recette_rejetee() -> None:
    resultat = valider_recette(recette(("legume", 300)), REFERENTIEL, TABLE)
    assert isinstance(resultat, Rejet)
    assert any("protéines" in m for m in resultat.motifs)
    assert any("bornes" in a for a in resultat.avertissements)


def test_ingredient_inconnu_rejete() -> None:
    messages = motifs(recette(("poulet", 150), ("licorne", 50)))
    assert any("licorne" in m for m in messages)


def test_code_ciqual_absent_rejete() -> None:
    referentiel = {**REFERENTIEL, "fantome": ingredient("fantome", 999)}
    resultat = valider_recette(recette(("poulet", 150), ("fantome", 50)), referentiel, TABLE)
    assert isinstance(resultat, Rejet)
    assert any("999" in m for m in resultat.motifs)


def test_motifs_cumules() -> None:
    # NOVA 4 + Nutri-Score E : 2 motifs ; la quantité hors bornes reste un avertissement.
    resultat = valider_recette(
        recette(("charcuterie", 300), ("sauce_industrielle", 10)), REFERENTIEL, TABLE
    )
    assert isinstance(resultat, Rejet)
    assert len(resultat.motifs) == 2
    assert any("NOVA 4" in m for m in resultat.motifs)
    assert any("Nutri-Score" in m for m in resultat.motifs)
    assert any("bornes" in a for a in resultat.avertissements)


def test_bornes_controlees_en_grammes_pour_les_pieces() -> None:
    # 6 oeufs x 50 g = 300 g > 250 g : avertissement exprimé en grammes.
    resultat = valider_recette(recette(("oeuf", 6, Unite.PIECE)), REFERENTIEL, TABLE)
    assert isinstance(resultat, RecetteValidee)
    assert resultat.avertissements == ["oeuf : 300 g (6 pièce(s)) hors bornes [5 ; 250] g"]


def test_avertissements_de_nutrition_remontes() -> None:
    table = {
        **TABLE,
        7: AlimentCiqual("Légume sans fibres", {**TABLE[2].pour_100g, "fibres_g": None}),
    }
    referentiel = {**REFERENTIEL, "legume_nd": ingredient("legume_nd", 7, flv=True)}
    resultat = valider_recette(recette(("poulet", 150), ("legume_nd", 150)), referentiel, table)
    assert isinstance(resultat, RecetteValidee)
    assert any("fibres_g absent de Ciqual" in a for a in resultat.avertissements)


# --- Durées des étapes ---


def test_somme_des_durees_au_dela_du_temps_total_avertissement() -> None:
    # Temps total 20 min ; 12 + 9 = 21 min.
    plat = replace(
        recette(("poulet", 150), ("legume", 150)),
        etapes=(Etape("Couper.", 12), Etape("Pendant ce temps, chauffer."), Etape("Cuire.", 9)),
    )
    resultat = valider_recette(plat, REFERENTIEL, TABLE)
    assert isinstance(resultat, RecetteValidee)
    assert resultat.avertissements == [
        "étapes : 21 min de durées cumulées pour 20 min de temps total"
    ]


def test_somme_des_durees_egale_au_temps_total_sans_avertissement() -> None:
    plat = replace(
        recette(("poulet", 150), ("legume", 150)),
        etapes=(Etape("Couper.", 11), Etape("Cuire.", 9)),
    )
    resultat = valider_recette(plat, REFERENTIEL, TABLE)
    assert isinstance(resultat, RecetteValidee)
    assert resultat.avertissements == []


# --- Mesures ménagères ---


def test_petite_quantite_sans_conversion_avertissement() -> None:
    resultat = valider_recette(
        recette(("poulet", 150), ("legume", 150), ("epice", 6)), REFERENTIEL, TABLE
    )
    assert isinstance(resultat, RecetteValidee)
    assert resultat.avertissements == [
        "epice : 6 g sans conversion en cuillères, densité de l'eau utilisée (approximation)"
    ]


def test_petite_quantite_convertie_sans_avertissement() -> None:
    resultat = valider_recette(
        recette(("poulet", 150), ("legume", 150), ("epice_convertie", 6)), REFERENTIEL, TABLE
    )
    assert isinstance(resultat, RecetteValidee)
    assert resultat.avertissements == []


def test_quantite_de_15_g_sans_conversion_sans_avertissement() -> None:
    resultat = valider_recette(
        recette(("poulet", 150), ("legume", 150), ("epice", 15)), REFERENTIEL, TABLE
    )
    assert isinstance(resultat, RecetteValidee)
    assert resultat.avertissements == []
