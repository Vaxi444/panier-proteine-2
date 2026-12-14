"""Synthèse "variété" du rapport : recettes par source de protéines principale,
part de chaque source chez les végétariennes, recettes rapides.

Règles (journal des décisions, SPEC section 12) :
- source principale : ingrédient qui apporte la plus grande part des protéines du
  plat (première des sources de protéines, au moins 30 %) ;
- au moins `MIN_PAR_SOURCE` recettes pour chaque source de `SOURCES_VISEES` ;
- parmi les végétariennes, aucune source principale au-dessus de 20 % ;
- au moins `MIN_RECETTES_RAPIDES` recettes en `TEMPS_RAPIDE_MAX_MIN` min ou moins
  (préparation + cuisson) ;
- au moins `MIN_VEGETARIENNES` recettes végétariennes, objectifs de budget tenus ;
- information du rapport, jamais un rejet.
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from pipeline.modeles import Regime

SOURCES_VISEES: tuple[str, ...] = (
    "blanc_poulet",
    "colin_alaska",
    "crevettes",
    "escalope_dinde",
    "haricots_rouges",
    "lentilles_corail",
    "lentilles_vertes",
    "oeuf",
    "pois_chiches",
    "saumon",
    "thon_naturel",
    "tofu",
)
"""Sources de protéines principales suivies : une source absente compte 0."""
MIN_PAR_SOURCE = 6
PART_MAX_SOURCE_VEGETARIENNE = 0.20
MIN_RECETTES_RAPIDES = 8
TEMPS_RAPIDE_MAX_MIN = 15
MIN_VEGETARIENNES = 15
REGIMES_NON_VEGETARIENS = frozenset(
    {Regime.VIANDE, Regime.VOLAILLE, Regime.PORC, Regime.POISSON, Regime.FRUITS_DE_MER}
)
"""Mêmes exclusions que le régime végétarien de l'appli (REGIMES_EXCLUS)."""

DECIMALES_PARTS = 2


@dataclass(frozen=True)
class FicheVariete:
    id: str
    source_principale: str | None
    vegetarienne: bool
    temps_total_min: int


def est_vegetarienne(regimes: Iterable[Regime]) -> bool:
    return not REGIMES_NON_VEGETARIENS.intersection(regimes)


def _par_nombre(compte: Counter[str]) -> dict[str, int]:
    return {nom: compte[nom] for nom in sorted(compte, key=lambda nom: (-compte[nom], nom))}


def _objectif(cible: Any, valeur: Any, atteint: bool) -> dict[str, Any]:
    return {"cible": cible, "valeur": valeur, "atteint": atteint}


def synthese_variete(fiches: Sequence[FicheVariete], budget_tenu: bool) -> dict[str, Any]:
    """Section `variete` du rapport. `budget_tenu` : tous les objectifs de la
    section budget atteints."""
    compte: Counter[str] = Counter({source: 0 for source in SOURCES_VISEES})
    compte.update(f.source_principale for f in fiches if f.source_principale is not None)

    vegetariennes = [f for f in fiches if f.vegetarienne]
    compte_vege: Counter[str] = Counter(
        f.source_principale for f in vegetariennes if f.source_principale is not None
    )
    parts_vege = {
        source: round(nombre / len(vegetariennes), DECIMALES_PARTS)
        for source, nombre in compte_vege.items()
    }
    rapides = sorted(f.id for f in fiches if f.temps_total_min <= TEMPS_RAPIDE_MAX_MIN)

    sous_le_minimum = {
        source: compte[source] for source in SOURCES_VISEES if compte[source] < MIN_PAR_SOURCE
    }
    au_dessus = {
        source: part
        for source, part in sorted(parts_vege.items())
        if part > PART_MAX_SOURCE_VEGETARIENNE
    }
    return {
        "recettes_comptees": len(fiches),
        "par_source": _par_nombre(compte),
        "sources_hors_liste": sorted(set(compte) - set(SOURCES_VISEES)),
        "sans_source": sorted(f.id for f in fiches if f.source_principale is None),
        "vegetariennes": {
            "nombre": len(vegetariennes),
            "par_source": _par_nombre(compte_vege),
            "parts": {source: parts_vege[source] for source in _par_nombre(compte_vege)},
        },
        "recettes_15_min": rapides,
        "objectifs": {
            "min_par_source": _objectif(MIN_PAR_SOURCE, sous_le_minimum, not sous_le_minimum),
            "part_max_source_vegetarienne": _objectif(
                PART_MAX_SOURCE_VEGETARIENNE, au_dessus, not au_dessus
            ),
            "min_15_min": _objectif(
                MIN_RECETTES_RAPIDES, len(rapides), len(rapides) >= MIN_RECETTES_RAPIDES
            ),
            "min_vegetariennes": _objectif(
                MIN_VEGETARIENNES, len(vegetariennes), len(vegetariennes) >= MIN_VEGETARIENNES
            ),
            "budget_tenu": _objectif(True, budget_tenu, budget_tenu),
        },
    }
