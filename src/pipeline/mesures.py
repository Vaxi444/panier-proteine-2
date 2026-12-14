"""Mesures ménagères : petites quantités (moins de 15 g) en pincées et cuillères,
et références {ingredient} des étapes remplacées par la quantité de la recette.

Règles (journal des décisions, SPEC section 12) :
- conversion par ingrédient (`g_par_cuillere_a_cafe` du référentiel, sourcée) ;
  sans conversion, densité de l'eau (5 g par c. à café), approximation signalée ;
- moins de 3/16 de c. à café : 1 ou 2 pincées (1 pincée = 1/16 de c. à café) ;
- jusqu'à 2,5 c. à café : c. à café, au quart sous 1, à la demie au-delà ;
- au-delà : c. à soupe (3 c. à café), à la demie ;
- affichage seulement : les grammes restent la base de tous les calculs.
"""

import math
import re
from collections.abc import Iterable, Mapping

from pipeline.modeles import Ingredient, LigneIngredient, Unite

SEUIL_MESURE_MENAGERE_G = 15.0
"""En dessous (strictement), une quantité en grammes s'affiche en mesure ménagère."""
G_PAR_CUILLERE_A_CAFE_EAU = 5.0
"""5 ml d'eau : conversion approximative d'un ingrédient sans densité sourcée."""
PINCEES_PAR_CUILLERE_A_CAFE = 16
SEUIL_PINCEES_CAC = 3 / 16
SEUIL_CUILLERE_A_SOUPE_CAC = 2.5
CAC_PAR_CUILLERE_A_SOUPE = 3

MOTIF_REFERENCE = re.compile(r"\{([a-z0-9_]+)\}")

FRACTIONS = {0.25: "1/4", 0.5: "1/2", 0.75: "3/4"}


def _arrondi(valeur: float, pas: float) -> float:
    """Arrondi au pas le plus proche, moitié vers le haut (pas d'arrondi bancaire)."""
    return math.floor(valeur / pas + 0.5) * pas


def _nombre(valeur: float) -> str:
    """1.5 -> "1 1/2", 0.25 -> "1/4", 2.0 -> "2"."""
    entier = int(valeur)
    reste = round(valeur - entier, 2)
    if reste == 0:
        return str(entier)
    fraction = FRACTIONS[reste]
    return fraction if entier == 0 else f"{entier} {fraction}"


def mesure_menagere(grammes: float, g_par_cuillere_a_cafe: float) -> str:
    cuilleres = grammes / g_par_cuillere_a_cafe
    if cuilleres < SEUIL_PINCEES_CAC:
        pincees = 1 if cuilleres * PINCEES_PAR_CUILLERE_A_CAFE < 1.5 else 2
        return "1 pincée" if pincees == 1 else "2 pincées"
    if cuilleres < SEUIL_CUILLERE_A_SOUPE_CAC:
        arrondi = _arrondi(cuilleres, 0.25) if cuilleres < 1 else _arrondi(cuilleres, 0.5)
        return f"{_nombre(max(arrondi, 0.25))} c. à café"
    soupe = max(_arrondi(cuilleres / CAC_PAR_CUILLERE_A_SOUPE, 0.5), 1.0)
    return f"{_nombre(soupe)} c. à soupe"


def sous_le_seuil(ligne: LigneIngredient) -> bool:
    return ligne.unite is Unite.GRAMME and ligne.quantite < SEUIL_MESURE_MENAGERE_G


def quantite_affichee(ligne: LigneIngredient, ingredient: Ingredient) -> str | None:
    """Mesure ménagère d'une ligne en grammes sous le seuil, sinon None."""
    if not sous_le_seuil(ligne):
        return None
    densite = ingredient.g_par_cuillere_a_cafe or G_PAR_CUILLERE_A_CAFE_EAU
    return mesure_menagere(ligne.quantite, densite)


def references(texte: str) -> list[str]:
    """Identifiants cités entre accolades, dans l'ordre."""
    return MOTIF_REFERENCE.findall(texte)


def _grammes(quantite: float) -> str:
    return f"{quantite:g}".replace(".", ",") + " g"


def rendre_texte(
    texte: str, lignes: Iterable[LigneIngredient], referentiel: Mapping[str, Ingredient]
) -> str:
    """Remplace chaque {ingredient} par sa quantité dans la recette : mesure ménagère
    sous 15 g, grammes sinon. Les références sont contrôlées à l'analyse."""
    par_id = {ligne.ingredient: ligne for ligne in lignes}

    def quantite(correspondance: re.Match[str]) -> str:
        ligne = par_id[correspondance.group(1)]
        mesure = quantite_affichee(ligne, referentiel[ligne.ingredient])
        return mesure if mesure is not None else _grammes(ligne.quantite)

    return MOTIF_REFERENCE.sub(quantite, texte)
