"""Nutri-Score, algorithme actualisé (en vigueur depuis le 31/12/2023),
catégorie "aliments généraux".

Source : calculateur officiel de Santé publique France
"Nutri-Score_algorithme-actualise_20240404.xlsx" (onglets "Cas général",
"Viande rouge", "Scenario"). Chaque grille liste les bornes hautes des classes :
une valeur égale à une borne reste dans la classe basse (comparaison "<=").

Note : l'algorithme est conçu pour des produits préemballés ; l'appliquer à une
recette maison est une extrapolation (voir le plan, point 1).
"""

from bisect import bisect_left
from collections.abc import Sequence

from pipeline.modeles import LettreNutriscore, Nutriments, ResultatNutriscore

# Bornes hautes des classes ; points = nombre de bornes strictement dépassées.
GRILLE_ENERGIE_KJ = (335, 670, 1005, 1340, 1675, 2010, 2345, 2680, 3015, 3350)
GRILLE_SUCRES_G = (3.4, 6.8, 10, 14, 17, 20, 24, 27, 31, 34, 37, 41, 44, 48, 51)
GRILLE_AGS_G = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)
GRILLE_SEL_G = tuple(round(0.2 * rang, 1) for rang in range(1, 21))  # 0.2 à 4.0
GRILLE_FIBRES_G = (3, 4.1, 5.2, 6.3, 7.4)
GRILLE_PROTEINES_G = (2.4, 4.8, 7.2, 9.6, 12, 14, 17)
GRILLE_FLV_PCT = (40, 60, 80)
POINTS_FLV = (0, 1, 2, 5)

PLAFOND_PROTEINES_VIANDE_ROUGE = 2
SEUIL_EXCLUSION_PROTEINES = 11
# Bornes hautes des scores pour A, B, C, D ; au-delà : E.
SEUILS_LETTRES = (
    (0, LettreNutriscore.A),
    (2, LettreNutriscore.B),
    (10, LettreNutriscore.C),
    (18, LettreNutriscore.D),
)

# Les valeurs viennent de sommes pondérées : on arrondit à 2 décimales avant de
# comparer aux bornes pour qu'un 2.4000000000000004 ne change pas de classe.
DECIMALES = 2


def _classe(valeur: float, bornes: Sequence[float]) -> int:
    return bisect_left(bornes, round(valeur, DECIMALES))


def points_energie(kj: float) -> int:
    return _classe(kj, GRILLE_ENERGIE_KJ)


def points_sucres(grammes: float) -> int:
    return _classe(grammes, GRILLE_SUCRES_G)


def points_ags(grammes: float) -> int:
    return _classe(grammes, GRILLE_AGS_G)


def points_sel(grammes: float) -> int:
    return _classe(grammes, GRILLE_SEL_G)


def points_fibres(grammes: float) -> int:
    return _classe(grammes, GRILLE_FIBRES_G)


def points_proteines(grammes: float) -> int:
    return _classe(grammes, GRILLE_PROTEINES_G)


def points_flv(pourcentage: float) -> int:
    return POINTS_FLV[_classe(pourcentage, GRILLE_FLV_PCT)]


def lettre_depuis_score(score: int) -> LettreNutriscore:
    for borne, lettre in SEUILS_LETTRES:
        if score <= borne:
            return lettre
    return LettreNutriscore.E


def calculer_nutriscore(
    pour_100g: Nutriments, part_flv_pct: float, viande_rouge: bool
) -> ResultatNutriscore:
    """Calcule le Nutri-Score. `viande_rouge` plafonne les points protéines à 2."""
    proteines = points_proteines(pour_100g.proteines_g)
    if viande_rouge:
        proteines = min(proteines, PLAFOND_PROTEINES_VIANDE_ROUGE)
    points = {
        "energie": points_energie(pour_100g.energie_kj),
        "sucres": points_sucres(pour_100g.sucres_g),
        "ag_satures": points_ags(pour_100g.ag_satures_g),
        "sel": points_sel(pour_100g.sel_g),
        "flv": points_flv(part_flv_pct),
        "fibres": points_fibres(pour_100g.fibres_g),
        "proteines": proteines,
    }
    negatifs = points["energie"] + points["sucres"] + points["ag_satures"] + points["sel"]
    positifs = points["flv"] + points["fibres"] + points["proteines"]
    if negatifs < SEUIL_EXCLUSION_PROTEINES:
        score = negatifs - positifs
    else:
        score = negatifs - points["flv"] - points["fibres"]
    return ResultatNutriscore(
        points=points,
        points_negatifs=negatifs,
        points_positifs=positifs,
        score=score,
        lettre=lettre_depuis_score(score),
    )
