"""Construction des sorties JSON : recettes pour l'appli et rapport de validation.

Fonctions pures : elles renvoient des structures prêtes à sérialiser, triées
pour que la sortie soit déterministe (diffs lisibles).
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from pipeline.budget import SourceProteines
from pipeline.mesures import quantite_affichee, rendre_texte
from pipeline.modeles import Ingredient, Recette, RecetteValidee, Rejet
from pipeline.nutrition import masse_ligne_g
from pipeline.prix import CoutRecette

DECIMALES_AFFICHAGE = 1
DECIMALES_EUROS = 2


def _arrondi(valeur: float | None) -> float | None:
    return None if valeur is None else round(valeur, DECIMALES_AFFICHAGE)


def _euros(valeur: float | None) -> float | None:
    return None if valeur is None else round(valeur, DECIMALES_EUROS)


def _exporter_recette(
    validee: RecetteValidee,
    referentiel: Mapping[str, Ingredient],
    cout: CoutRecette,
    sources: Sequence[SourceProteines],
) -> dict[str, Any]:
    recette = validee.recette
    ingredients = []
    for ligne in recette.ingredients:
        ingredient = referentiel[ligne.ingredient]
        ingredients.append(
            {
                "id": ingredient.id,
                "nom": ingredient.nom,
                "quantite": ligne.quantite,
                "unite": ligne.unite.value,
                "masse_g": masse_ligne_g(ligne, ingredient),
                "nom_piece": (
                    None
                    if ingredient.nom_piece is None
                    else {"singulier": ingredient.nom_piece[0], "pluriel": ingredient.nom_piece[1]}
                ),
                "rayon": ingredient.rayon.value,
                "preparation": ligne.preparation,
                "cout_eur": _euros(cout.par_ingredient[ligne.ingredient]),
                "placard": ingredient.placard,
                # Mesure ménagère (sous 15 g) affichée sur la fiche ; grammes ailleurs.
                "mesure": quantite_affichee(ligne, ingredient),
            }
        )
    return {
        "id": recette.id,
        "nom": recette.nom,
        "resume": recette.resume,
        "cuisine": recette.cuisine.value,
        "type_plat": recette.type_plat.value,
        "temps_preparation_min": recette.temps_preparation_min,
        "temps_cuisson_min": recette.temps_cuisson_min,
        "temps_total_min": recette.temps_total_min,
        "equipement": [equipement.value for equipement in recette.equipement],
        "ingredients": ingredients,
        "etapes": [
            {
                "texte": rendre_texte(etape.texte, recette.ingredients, referentiel),
                "duree_min": etape.duree_min,
            }
            for etape in recette.etapes
        ],
        "astuce": recette.astuce,
        # Réunion des étiquettes des ingrédients : exclusions "Je ne mange pas" de l'appli.
        "regimes": sorted(
            {
                regime.value
                for ligne in recette.ingredients
                for regime in referentiel[ligne.ingredient].regimes
            }
        ),
        "allergenes": sorted(
            {
                allergene.value
                for ligne in recette.ingredients
                for allergene in referentiel[ligne.ingredient].allergenes
            }
        ),
        # Ingrédients sources de protéines (au moins 30 % des protéines du plat),
        # par part décroissante : l'appli varie les sources dans une pile.
        "sources_proteines": [
            source.ingredient
            for source in sorted(sources, key=lambda source: -source.part_proteines)
        ],
        "nutrition_par_portion": {
            champ: _arrondi(valeur)
            for champ, valeur in validee.profil.par_portion.en_dict().items()
        },
        "masse_plat_g": round(validee.profil.masse_plat_g),
        "nutriscore": {
            "lettre": validee.nutriscore.lettre.value,
            "score": validee.nutriscore.score,
        },
        "cout_portion": {
            "eur": _euros(cout.cout_portion_eur),
            "complet": cout.complet,
            "ingredients_sans_cout": sorted(
                nom for nom, valeur in cout.par_ingredient.items() if valeur is None
            ),
        },
    }


def construire_recettes(
    validees: Iterable[RecetteValidee],
    referentiel: Mapping[str, Ingredient],
    couts: Mapping[str, CoutRecette],
    sources: Mapping[str, Sequence[SourceProteines]],
) -> list[dict[str, Any]]:
    """Recettes validées au format lu par l'appli, triées par id. Le coût par
    portion est partiel (`complet` faux) quand un ingrédient n'a pas de coût."""
    sorties = [
        _exporter_recette(
            validee,
            referentiel,
            couts[validee.recette.id],
            sources[validee.recette.id],
        )
        for validee in validees
    ]
    return sorted(sorties, key=lambda sortie: str(sortie["id"]))


def _ingredients_bloquants(
    recettes: Iterable[Recette], bloque: Callable[[str], bool]
) -> list[dict[str, Any]]:
    """Ingrédients pour lesquels `bloque` est vrai, avec les recettes concernées.
    Tri : les plus bloquants d'abord, puis par nom."""
    bloquees: dict[str, list[str]] = {}
    for recette in recettes:
        for ligne in recette.ingredients:
            if bloque(ligne.ingredient):
                bloquees.setdefault(ligne.ingredient, []).append(recette.id)
    ordre = sorted(bloquees, key=lambda nom: (-len(bloquees[nom]), nom))
    return [{"ingredient": nom, "recettes": sorted(bloquees[nom])} for nom in ordre]


def ingredients_a_ajouter(
    recettes: Iterable[Recette], referentiel: Mapping[str, Ingredient]
) -> list[dict[str, Any]]:
    """Ingrédients absents du référentiel."""
    return _ingredients_bloquants(recettes, lambda nom: nom not in referentiel)


def ingredients_a_relier(
    recettes: Iterable[Recette], referentiel: Mapping[str, Ingredient]
) -> list[dict[str, Any]]:
    """Ingrédients du référentiel sans code Ciqual, utilisés par au moins une recette."""
    return _ingredients_bloquants(
        recettes, lambda nom: nom in referentiel and referentiel[nom].code_ciqual is None
    )


def construire_rapport(
    validees: Sequence[RecetteValidee],
    rejets: Sequence[Rejet],
    manquants: list[dict[str, Any]],
    a_relier: list[dict[str, Any]],
    prix: Mapping[str, list[dict[str, Any]]],
    budget: Mapping[str, Any],
    variete: Mapping[str, Any],
    controle_etapes: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """`controle_etapes` : comparaison à la référence figée, None sans référence."""
    return {
        "resume": {"validees": len(validees), "rejetees": len(rejets)},
        "ingredients_a_ajouter": manquants,
        "ingredients_a_relier": a_relier,
        "rejets": [
            {"id": rejet.recette_id, "motifs": rejet.motifs, "avertissements": rejet.avertissements}
            for rejet in sorted(rejets, key=lambda rejet: rejet.recette_id)
        ],
        "avertissements": [
            {"id": validee.recette.id, "avertissements": validee.avertissements}
            for validee in sorted(validees, key=lambda validee: validee.recette.id)
            if validee.avertissements
        ],
        "prix": dict(prix),
        "budget": dict(budget),
        "variete": dict(variete),
        "controle_etapes": None if controle_etapes is None else dict(controle_etapes),
    }
