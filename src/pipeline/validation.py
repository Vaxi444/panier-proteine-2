"""Validation d'une recette : critères "sain" de la SPEC (section 5) et plausibilité.

Une recette non conforme est rejetée avec tous ses motifs ; elle n'est jamais
corrigée ici.
"""

from collections.abc import Mapping

from pipeline.mesures import sous_le_seuil
from pipeline.modeles import (
    AlimentCiqual,
    Ingredient,
    LettreNutriscore,
    Recette,
    RecetteValidee,
    Rejet,
    Unite,
)
from pipeline.nutriscore import DECIMALES, calculer_nutriscore
from pipeline.nutrition import ErreurNutrition, calculer_profil, masse_ligne_g

# SPEC section 5 : seuil à réévaluer en phase de test.
SEUIL_PROTEINES_PAR_PORTION_G = 18.0
LETTRES_ACCEPTEES = frozenset({LettreNutriscore.A, LettreNutriscore.B, LettreNutriscore.C})


def _controler_ingredients(
    recette: Recette, referentiel: Mapping[str, Ingredient]
) -> tuple[list[str], list[str]]:
    """Renvoie (motifs, avertissements) : NOVA 4 non toléré = rejet, quantité hors
    bornes = avertissement. Les ingrédients inconnus sont signalés par la nutrition."""
    motifs: list[str] = []
    avertissements: list[str] = []
    for ligne in recette.ingredients:
        ingredient = referentiel.get(ligne.ingredient)
        if ingredient is None:
            continue
        masse = masse_ligne_g(ligne, ingredient)
        if masse is not None and not (
            ingredient.quantite_min_g <= masse <= ingredient.quantite_max_g
        ):
            en_pieces = f" ({ligne.quantite:g} pièce(s))" if ligne.unite is Unite.PIECE else ""
            avertissements.append(
                f"{ingredient.id} : {masse:g} g{en_pieces} hors bornes "
                f"[{ingredient.quantite_min_g:g} ; {ingredient.quantite_max_g:g}] g"
            )
        if ingredient.nova == 4 and ingredient.exception_nova4 is None:
            motifs.append(f"{ingredient.id} : ingrédient ultra-transformé (NOVA 4) non toléré")
    return motifs, avertissements


def _controler_mesures(recette: Recette, referentiel: Mapping[str, Ingredient]) -> list[str]:
    """Petite quantité sans conversion en cuillères : densité de l'eau, avertissement."""
    return [
        f"{ligne.ingredient} : {ligne.quantite:g} g sans conversion en cuillères, "
        "densité de l'eau utilisée (approximation)"
        for ligne in recette.ingredients
        if sous_le_seuil(ligne)
        and ligne.ingredient in referentiel
        and referentiel[ligne.ingredient].g_par_cuillere_a_cafe is None
    ]


def _controler_durees(recette: Recette) -> list[str]:
    """Somme des durées d'étapes au-delà du temps total : avertissement, pas rejet
    (une étape faite pendant une autre ne porte pas de durée)."""
    cumul = sum(etape.duree_min or 0 for etape in recette.etapes)
    if cumul > recette.temps_total_min:
        return [
            f"étapes : {cumul} min de durées cumulées pour "
            f"{recette.temps_total_min} min de temps total"
        ]
    return []


def valider_recette(
    recette: Recette,
    referentiel: Mapping[str, Ingredient],
    table: Mapping[int, AlimentCiqual],
) -> RecetteValidee | Rejet:
    motifs, avertissements = _controler_ingredients(recette, referentiel)
    avertissements += _controler_durees(recette)
    avertissements += _controler_mesures(recette, referentiel)
    try:
        profil = calculer_profil(recette, referentiel, table)
    except ErreurNutrition as erreur:
        return Rejet(recette.id, motifs + erreur.erreurs, avertissements)
    avertissements += profil.avertissements

    # Choix prudent (validé) : le plafond viande rouge s'applique dès qu'un
    # ingrédient est de la viande rouge, même minoritaire.
    viande_rouge = any(referentiel[ligne.ingredient].viande_rouge for ligne in recette.ingredients)
    nutriscore = calculer_nutriscore(profil.pour_100g, profil.part_flv_pct, viande_rouge)

    proteines = round(profil.par_portion.proteines_g, DECIMALES)
    if proteines < SEUIL_PROTEINES_PAR_PORTION_G:
        motifs.append(
            f"protéines : {proteines:g} g par portion, minimum {SEUIL_PROTEINES_PAR_PORTION_G:g} g"
        )
    if nutriscore.lettre not in LETTRES_ACCEPTEES:
        motifs.append(
            f"Nutri-Score {nutriscore.lettre} (score {nutriscore.score}), A, B ou C exigé"
        )

    if motifs:
        return Rejet(recette.id, motifs, avertissements)
    return RecetteValidee(
        recette=recette, profil=profil, nutriscore=nutriscore, avertissements=avertissements
    )
