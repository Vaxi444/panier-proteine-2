"""Contrôle des recettes contre une référence figée : ingrédients et nutriments
inchangés (par exemple par une réécriture des étapes).

La référence (`data/reference/avant_etapes.json`) garde, pour chaque recette,
une empreinte tirée de `recettes.json` à un état donné : ingrédients (quantité,
unité, masse, préparation), nutriments par portion, Nutri-Score et masse du plat.
Les étapes, l'astuce et les coûts (qui suivent les prix) n'en font pas partie.
Section `controle_etapes` du rapport : information, jamais un rejet.
"""

from collections.abc import Iterable, Mapping
from typing import Any

CHAMPS_INGREDIENT = ("id", "quantite", "unite", "masse_g", "preparation")
CHAMPS_NUTRIMENTS = ("nutrition_par_portion", "nutriscore", "masse_plat_g")


def empreinte(recette: Mapping[str, Any]) -> dict[str, Any]:
    """Ce qui ne doit pas changer quand seules les étapes changent."""
    return {
        "ingredients": [
            {champ: ligne[champ] for champ in CHAMPS_INGREDIENT} for ligne in recette["ingredients"]
        ],
        **{champ: recette[champ] for champ in CHAMPS_NUTRIMENTS},
    }


def reference_depuis(recettes: Iterable[Mapping[str, Any]], source: str) -> dict[str, Any]:
    """Référence à écrire dans data/reference/ ; `source` dit d'où viennent les recettes."""
    empreintes = {recette["id"]: empreinte(recette) for recette in recettes}
    return {"source": source, "recettes": {i: empreintes[i] for i in sorted(empreintes)}}


def comparer_a_reference(
    recettes: Iterable[Mapping[str, Any]], reference: Mapping[str, Any]
) -> dict[str, Any]:
    """Section `controle_etapes` du rapport : recettes dont les ingrédients ou les
    nutriments diffèrent de la référence, recettes ajoutées ou retirées."""
    actuelles = {recette["id"]: empreinte(recette) for recette in recettes}
    attendues: Mapping[str, Any] = reference["recettes"]
    communes = sorted(set(actuelles) & set(attendues))
    ingredients = [
        i for i in communes if actuelles[i]["ingredients"] != attendues[i]["ingredients"]
    ]
    nutriments = [
        i
        for i in communes
        if any(actuelles[i][champ] != attendues[i][champ] for champ in CHAMPS_NUTRIMENTS)
    ]
    ajoutees = sorted(set(actuelles) - set(attendues))
    retirees = sorted(set(attendues) - set(actuelles))
    return {
        "source": reference["source"],
        "recettes_comparees": len(communes),
        "ingredients_modifies": ingredients,
        "nutriments_modifies": nutriments,
        "absentes_de_la_reference": ajoutees,
        "absentes_des_recettes": retirees,
        "identiques": not (ingredients or nutriments or ajoutees or retirees),
    }
