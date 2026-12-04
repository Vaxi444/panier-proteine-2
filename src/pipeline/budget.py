"""Synthèse budget du rapport : répartition des coûts par portion, médiane,
objectifs de budget et sources de protéines de chaque recette.

Règles (journal des décisions, SPEC section 12) :
- objectifs : coût médian <= 2,50 EUR, au moins 25 % des recettes <= 2 EUR,
  au plus 15 % au-dessus de 4 EUR ; information du rapport, jamais un rejet ;
- source de protéines : ingrédient qui apporte au moins 30 % des protéines du
  plat, calculé depuis Ciqual (protéine absente comptée 0) ;
- valeurs arrondies (centime, part à 2 décimales) avant comparaison aux seuils ;
- une recette au coût incomplet est exclue des statistiques et listée à part.
"""

import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from pipeline.modeles import AlimentCiqual, Ingredient, Recette
from pipeline.nutrition import masse_ligne_g
from pipeline.prix import CoutRecette

SEUIL_SOURCE_PROTEINES = 0.30
"""Part minimale des protéines du plat apportée par un ingrédient source."""

TRANCHES: tuple[tuple[float | None, str], ...] = (
    (2.5, "jusqu_a_2_50_eur"),
    (3.0, "de_2_50_a_3_eur"),
    (4.0, "de_3_a_4_eur"),
    (None, "plus_de_4_eur"),
)
OBJECTIF_MEDIANE_MAX_EUR = 2.50
SEUIL_BAS_EUR = 2.0
"""Les tranches commencent à 2,50 EUR ; la part <= 2 EUR est comptée à part."""
OBJECTIF_PART_MIN_JUSQU_A_2_EUR = 0.25
OBJECTIF_PART_MAX_PLUS_DE_4_EUR = 0.15

DECIMALES_EUROS = 2
DECIMALES_PARTS = 2


@dataclass(frozen=True)
class SourceProteines:
    ingredient: str
    part_proteines: float
    """Part des protéines du plat apportée par l'ingrédient (0 à 1)."""


def _proteines_ligne_g(
    masse_g: float | None, ingredient: Ingredient, table: Mapping[int, AlimentCiqual]
) -> float:
    if masse_g is None or ingredient.code_ciqual is None:
        return 0.0
    aliment = table.get(ingredient.code_ciqual)
    teneur = None if aliment is None else aliment.pour_100g.get("proteines_g")
    return masse_g * (teneur or 0.0) / 100


def sources_proteines(
    recette: Recette,
    referentiel: Mapping[str, Ingredient],
    table: Mapping[int, AlimentCiqual],
) -> tuple[SourceProteines, ...]:
    """Ingrédients apportant au moins `SEUIL_SOURCE_PROTEINES` des protéines du plat,
    par part décroissante. Les protéines se conservent à la cuisson : calcul sur
    les masses à l'achat."""
    proteines = {
        ligne.ingredient: _proteines_ligne_g(
            masse_ligne_g(ligne, referentiel[ligne.ingredient]),
            referentiel[ligne.ingredient],
            table,
        )
        for ligne in recette.ingredients
    }
    total = sum(proteines.values())
    if total <= 0:
        return ()
    sources = [
        SourceProteines(nom, quantite / total)
        for nom, quantite in proteines.items()
        if round(quantite / total, DECIMALES_PARTS) >= SEUIL_SOURCE_PROTEINES
    ]
    return tuple(sorted(sources, key=lambda source: (-source.part_proteines, source.ingredient)))


def _tranche(cout_eur: float) -> str:
    for plafond, nom in TRANCHES:
        if plafond is None or cout_eur <= plafond:
            return nom
    raise AssertionError("la dernière tranche n'a pas de plafond")


def _part(nombre: int, total: int) -> float | None:
    return None if total == 0 else round(nombre / total, DECIMALES_PARTS)


def _objectif(cible: float, valeur: float | None, atteint: bool) -> dict[str, Any]:
    return {"cible": cible, "valeur": valeur, "atteint": valeur is not None and atteint}


def _ligne_recette(
    identifiant: str, cout: CoutRecette, sources: Sequence[SourceProteines]
) -> dict[str, Any]:
    couts_sources = [cout.par_ingredient.get(source.ingredient) for source in sources]
    part_cout: float | None = None
    if sources and cout.cout_portion_eur > 0 and all(c is not None for c in couts_sources):
        part_cout = round(
            sum(c for c in couts_sources if c is not None) / cout.cout_portion_eur,
            DECIMALES_PARTS,
        )
    return {
        "id": identifiant,
        "cout_eur": round(cout.cout_portion_eur, DECIMALES_EUROS),
        "sources_proteines": [
            {
                "ingredient": source.ingredient,
                "part_proteines": round(source.part_proteines, DECIMALES_PARTS),
                "cout_eur": None if valeur is None else round(valeur, DECIMALES_EUROS),
            }
            for source, valeur in zip(sources, couts_sources, strict=True)
        ],
        "part_cout_sources": part_cout,
    }


def synthese_budget(
    couts: Mapping[str, CoutRecette], sources: Mapping[str, Sequence[SourceProteines]]
) -> dict[str, Any]:
    """Section `budget` du rapport. Recettes triées par coût décroissant, puis par id."""
    complets = {
        identifiant: round(cout.cout_portion_eur, DECIMALES_EUROS)
        for identifiant, cout in couts.items()
        if cout.complet
    }
    repartition = {nom: 0 for _, nom in TRANCHES}
    for valeur in complets.values():
        repartition[_tranche(valeur)] += 1

    nombre = len(complets)
    mediane = round(statistics.median(complets.values()), DECIMALES_EUROS) if complets else None
    part_2 = _part(sum(valeur <= SEUIL_BAS_EUR for valeur in complets.values()), nombre)
    part_4 = _part(repartition["plus_de_4_eur"], nombre)

    ordre = sorted(couts, key=lambda i: (-couts[i].cout_portion_eur, i))
    return {
        "recettes_comptees": nombre,
        "couts_incomplets": sorted(i for i, cout in couts.items() if not cout.complet),
        "repartition": repartition,
        "mediane_eur": mediane,
        "objectifs": {
            "mediane_max_eur": _objectif(
                OBJECTIF_MEDIANE_MAX_EUR,
                mediane,
                mediane is not None and mediane <= OBJECTIF_MEDIANE_MAX_EUR,
            ),
            "part_min_jusqu_a_2_eur": _objectif(
                OBJECTIF_PART_MIN_JUSQU_A_2_EUR,
                part_2,
                part_2 is not None and part_2 >= OBJECTIF_PART_MIN_JUSQU_A_2_EUR,
            ),
            "part_max_plus_de_4_eur": _objectif(
                OBJECTIF_PART_MAX_PLUS_DE_4_EUR,
                part_4,
                part_4 is not None and part_4 <= OBJECTIF_PART_MAX_PLUS_DE_4_EUR,
            ),
        },
        "recettes": [_ligne_recette(i, couts[i], sources.get(i, ())) for i in ordre],
    }
