"""Analyse stricte des données JSON brutes en modèles typés.

Toutes les erreurs d'un même objet sont collectées puis levées ensemble,
pour qu'un rapport de rejet soit complet en une seule passe.
"""

import re
from collections.abc import Mapping
from enum import StrEnum
from typing import Any, TypeVar

from pipeline.mesures import references
from pipeline.modeles import (
    NUTRIMENTS_NEGATIFS,
    Allergene,
    Cuisine,
    Equipement,
    Etape,
    Ingredient,
    LigneIngredient,
    Rayon,
    Recette,
    Regime,
    TypePlat,
    Unite,
)

VERSION_SCHEMA = 2
LONGUEUR_MAX_RESUME = 90
NOMBRE_MIN_ETAPES = 6
NOMBRE_MAX_ETAPES = 10
LONGUEUR_MAX_ETAPE = 250
LONGUEUR_MAX_ASTUCE = 200

MOTIF_SLUG = re.compile(r"[a-z0-9_]+")

CLES_RECETTE = frozenset(
    {
        "version_schema",
        "id",
        "nom",
        "resume",
        "cuisine",
        "type_plat",
        "temps_preparation_min",
        "temps_cuisson_min",
        "equipement",
        "ingredients",
        "etapes",
    }
)
CLES_RECETTE_FACULTATIVES = frozenset({"astuce"})
CLES_ETAPE = frozenset({"texte"})
CLES_ETAPE_FACULTATIVES = frozenset({"duree_min"})
CLES_LIGNE = frozenset({"ingredient", "quantite", "unite", "preparation"})
CLES_LIGNE_FACULTATIVES = frozenset({"dans_le_liquide"})
CLES_INGREDIENT_FACULTATIVES = frozenset({"g_par_cuillere_a_cafe", "source_cuillere"})
CLES_INGREDIENT = frozenset(
    {
        "id",
        "nom",
        "code_ciqual",
        "nova",
        "exception_nova4",
        "rayon",
        "fruit_legume_legumineuse",
        "viande_rouge",
        "quantite_min_g",
        "quantite_max_g",
        "poids_piece_g",
        "nom_piece",
        "source_poids_piece",
        "code_ciqual_cuit",
        "approximation",
        "absences_a_zero",
        "prix_kg_plausible",
        "regimes",
        "allergenes",
        "justification_etiquettes",
        "placard",
    }
)

E = TypeVar("E", bound=StrEnum)


class ErreurAnalyse(Exception):
    """Données non conformes au schéma ; `erreurs` liste chaque problème."""

    def __init__(self, erreurs: list[str]) -> None:
        super().__init__("; ".join(erreurs))
        self.erreurs = erreurs


# --- Vérifications élémentaires (ajoutent à `erreurs`, renvoient None si invalide) ---


def _verifier_cles(
    donnees: Mapping[str, Any],
    attendues: frozenset[str],
    contexte: str,
    erreurs: list[str],
    facultatives: frozenset[str] = frozenset(),
) -> bool:
    inconnues = sorted(set(donnees) - attendues - facultatives)
    manquantes = sorted(attendues - set(donnees))
    for cle in inconnues:
        erreurs.append(f"{contexte}clé inconnue : {cle}")
    for cle in manquantes:
        erreurs.append(f"{contexte}clé manquante : {cle}")
    return not inconnues and not manquantes


def _est_entier(valeur: object) -> bool:
    return isinstance(valeur, int) and not isinstance(valeur, bool)


def _texte(valeur: object, champ: str, erreurs: list[str], longueur_max: int | None = None) -> str:
    if not isinstance(valeur, str) or not valeur.strip():
        erreurs.append(f"{champ} : texte non vide attendu")
        return ""
    if longueur_max is not None and len(valeur) > longueur_max:
        erreurs.append(f"{champ} : {len(valeur)} caractères, maximum {longueur_max}")
    return valeur


def _texte_ou_null(valeur: object, champ: str, erreurs: list[str]) -> str | None:
    return None if valeur is None else _texte(valeur, champ, erreurs)


def _slug(valeur: object, champ: str, erreurs: list[str]) -> str:
    if not isinstance(valeur, str) or not MOTIF_SLUG.fullmatch(valeur):
        erreurs.append(f"{champ} : identifiant [a-z0-9_]+ attendu, reçu {valeur!r}")
        return ""
    return valeur


def _entier_positif_ou_nul(valeur: object, champ: str, erreurs: list[str]) -> int:
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 0:
        erreurs.append(f"{champ} : entier >= 0 attendu, reçu {valeur!r}")
        return 0
    return valeur


def _nombre_strictement_positif(valeur: object, champ: str, erreurs: list[str]) -> float:
    if isinstance(valeur, bool) or not isinstance(valeur, int | float) or valeur <= 0:
        erreurs.append(f"{champ} : nombre > 0 attendu, reçu {valeur!r}")
        return 0.0
    return float(valeur)


def _booleen(valeur: object, champ: str, erreurs: list[str]) -> bool:
    if not isinstance(valeur, bool):
        erreurs.append(f"{champ} : booléen attendu, reçu {valeur!r}")
        return False
    return valeur


def _enum(classe: type[E], valeur: object, champ: str, erreurs: list[str]) -> E | None:
    if isinstance(valeur, str):
        try:
            return classe(valeur)
        except ValueError:
            pass
    permises = ", ".join(membre.value for membre in classe)
    erreurs.append(f"{champ} : valeur inconnue {valeur!r} (permises : {permises})")
    return None


# --- Recettes ---

FRACTIONS_PIECE = 12
"""Quantités en pièces : multiples de 1/4 ou de 1/3, comptées en douzièmes."""
TOLERANCE_PIECE = 0.005
"""0.33 et 0.67 (deux décimales) désignent 1/3 et 2/3 exacts."""


def quantite_pieces(quantite: float) -> float | None:
    """Quantité en pièces lue en quarts ou en tiers exacts (0.33 -> 1/3), None sinon."""
    douziemes = round(quantite * FRACTIONS_PIECE)
    if abs(quantite - douziemes / FRACTIONS_PIECE) > TOLERANCE_PIECE:
        return None
    if douziemes % 3 != 0 and douziemes % 4 != 0:
        return None
    return douziemes / FRACTIONS_PIECE


def _analyser_ligne(donnees: object, rang: int, erreurs: list[str]) -> LigneIngredient | None:
    contexte = f"ingredients[{rang}] : "
    if not isinstance(donnees, Mapping):
        erreurs.append(f"{contexte}objet attendu")
        return None
    if not _verifier_cles(donnees, CLES_LIGNE, contexte, erreurs, CLES_LIGNE_FACULTATIVES):
        return None
    avant = len(erreurs)
    ingredient = _slug(donnees["ingredient"], f"{contexte}ingredient", erreurs)
    quantite = _nombre_strictement_positif(donnees["quantite"], f"{contexte}quantite", erreurs)
    unite = _enum(Unite, donnees["unite"], f"{contexte}unite", erreurs)
    preparation = _texte_ou_null(donnees["preparation"], f"{contexte}preparation", erreurs)
    dans_le_liquide = _booleen(
        donnees.get("dans_le_liquide", False), f"{contexte}dans_le_liquide", erreurs
    )
    if len(erreurs) > avant or unite is None:
        return None
    if unite is Unite.PIECE:
        exacte = quantite_pieces(quantite)
        if exacte is None:
            erreurs.append(
                f"{contexte}quantite : {quantite:g} pièce(s), en quarts ou en tiers attendue "
                "(0.25, 0.33, 0.5, 0.67, 0.75...)"
            )
            return None
        quantite = exacte
    return LigneIngredient(
        ingredient=ingredient,
        quantite=quantite,
        unite=unite,
        preparation=preparation,
        dans_le_liquide=dans_le_liquide,
    )


def _analyser_lignes(valeur: object, erreurs: list[str]) -> tuple[LigneIngredient, ...]:
    if not isinstance(valeur, list) or not valeur:
        erreurs.append("ingredients : liste non vide attendue")
        return ()
    lignes = [_analyser_ligne(element, rang, erreurs) for rang, element in enumerate(valeur)]
    vues: set[str] = set()
    for ligne in lignes:
        if ligne is None:
            continue
        if ligne.ingredient in vues:
            erreurs.append(f"ingredients : ingrédient en double : {ligne.ingredient}")
        vues.add(ligne.ingredient)
    return tuple(ligne for ligne in lignes if ligne is not None)


def _analyser_equipement(valeur: object, erreurs: list[str]) -> tuple[Equipement, ...]:
    if not isinstance(valeur, list):
        erreurs.append("equipement : liste attendue (vide si aucun appareil)")
        return ()
    resultat: list[Equipement] = []
    for element in valeur:
        equipement = _enum(Equipement, element, "equipement", erreurs)
        if equipement is None:
            continue
        if equipement in resultat:
            erreurs.append(f"equipement : en double : {equipement.value}")
        else:
            resultat.append(equipement)
    return tuple(resultat)


def _analyser_etape(donnees: object, rang: int, erreurs: list[str]) -> Etape | None:
    """Étape {"texte": ..., "duree_min": entier >= 1 facultatif}."""
    contexte = f"etapes[{rang}] : "
    if not isinstance(donnees, Mapping):
        erreurs.append(f"{contexte}objet {{texte, duree_min facultative}} attendu")
        return None
    if not _verifier_cles(donnees, CLES_ETAPE, contexte, erreurs, CLES_ETAPE_FACULTATIVES):
        return None
    avant = len(erreurs)
    texte = _texte(donnees["texte"], f"{contexte}texte", erreurs, LONGUEUR_MAX_ETAPE)
    brute = donnees.get("duree_min")
    duree: int | None = None
    if "duree_min" in donnees:
        if isinstance(brute, int) and not isinstance(brute, bool) and brute >= 1:
            duree = brute
        else:
            erreurs.append(f"{contexte}duree_min : entier >= 1 attendu, reçu {brute!r}")
    if len(erreurs) > avant:
        return None
    return Etape(texte=texte, duree_min=duree)


def _analyser_etapes(valeur: object, erreurs: list[str]) -> tuple[Etape, ...]:
    if not isinstance(valeur, list) or not (NOMBRE_MIN_ETAPES <= len(valeur) <= NOMBRE_MAX_ETAPES):
        erreurs.append(
            f"etapes : liste de {NOMBRE_MIN_ETAPES} à {NOMBRE_MAX_ETAPES} étapes attendue"
        )
        return ()
    etapes = [_analyser_etape(element, rang, erreurs) for rang, element in enumerate(valeur)]
    return tuple(etape for etape in etapes if etape is not None)


def _controler_references(
    etapes: tuple[Etape, ...], astuce: str | None, lignes: tuple[LigneIngredient, ...]
) -> list[str]:
    """{ingredient} d'une étape : ingrédient de la recette, en grammes ; aucune
    référence dans l'astuce (elle ne porte pas de quantité)."""
    en_grammes = {ligne.ingredient for ligne in lignes if ligne.unite is Unite.GRAMME}
    erreurs = [
        f"etapes[{rang}] : {{{nom}}} ne désigne pas un ingrédient en grammes de la recette"
        for rang, etape in enumerate(etapes)
        for nom in references(etape.texte)
        if nom not in en_grammes
    ]
    if astuce is not None and references(astuce):
        erreurs.append("astuce : pas de référence {ingredient} dans l'astuce")
    return erreurs


def analyser_recette(donnees: object) -> Recette:
    """Convertit le JSON d'une recette en `Recette`, ou lève `ErreurAnalyse`."""
    if not isinstance(donnees, Mapping):
        raise ErreurAnalyse(["recette : objet JSON attendu"])
    erreurs: list[str] = []
    if not _verifier_cles(donnees, CLES_RECETTE, "", erreurs, CLES_RECETTE_FACULTATIVES):
        raise ErreurAnalyse(erreurs)

    if donnees["version_schema"] != VERSION_SCHEMA or not _est_entier(donnees["version_schema"]):
        erreurs.append(f"version_schema : {VERSION_SCHEMA} attendu")
    identifiant = _slug(donnees["id"], "id", erreurs)
    nom = _texte(donnees["nom"], "nom", erreurs)
    resume = _texte(donnees["resume"], "resume", erreurs, LONGUEUR_MAX_RESUME)
    cuisine = _enum(Cuisine, donnees["cuisine"], "cuisine", erreurs)
    type_plat = _enum(TypePlat, donnees["type_plat"], "type_plat", erreurs)
    preparation = _entier_positif_ou_nul(
        donnees["temps_preparation_min"], "temps_preparation_min", erreurs
    )
    cuisson = _entier_positif_ou_nul(donnees["temps_cuisson_min"], "temps_cuisson_min", erreurs)
    equipement = _analyser_equipement(donnees["equipement"], erreurs)
    lignes = _analyser_lignes(donnees["ingredients"], erreurs)
    etapes = _analyser_etapes(donnees["etapes"], erreurs)
    astuce = (
        _texte(donnees["astuce"], "astuce", erreurs, LONGUEUR_MAX_ASTUCE)
        if "astuce" in donnees
        else None
    )
    erreurs.extend(_controler_references(etapes, astuce, lignes))

    if erreurs or cuisine is None or type_plat is None:
        raise ErreurAnalyse(erreurs)
    return Recette(
        id=identifiant,
        nom=nom,
        resume=resume,
        cuisine=cuisine,
        type_plat=type_plat,
        temps_preparation_min=preparation,
        temps_cuisson_min=cuisson,
        equipement=equipement,
        ingredients=lignes,
        etapes=etapes,
        astuce=astuce,
    )


# --- Référentiel d'ingrédients ---


def _analyser_absences(valeur: object, erreurs: list[str]) -> dict[str, str]:
    """`absences_a_zero` : nutriment négatif -> justification non vide."""
    if not isinstance(valeur, Mapping):
        erreurs.append("absences_a_zero : objet {nutriment: justification} attendu")
        return {}
    absences: dict[str, str] = {}
    for nutriment, justification in valeur.items():
        if nutriment not in NUTRIMENTS_NEGATIFS:
            permis = ", ".join(NUTRIMENTS_NEGATIFS)
            erreurs.append(f"absences_a_zero : {nutriment} non autorisé (permis : {permis})")
            continue
        absences[nutriment] = _texte(justification, f"absences_a_zero.{nutriment}", erreurs)
    return absences


def _analyser_fourchette(valeur: object, erreurs: list[str]) -> tuple[float, float] | None:
    """{"min": a, "max": b} en euros par kg, 0 < a <= b ; ou null."""
    if valeur is None:
        return None
    if not isinstance(valeur, Mapping) or set(valeur) != {"min", "max"}:
        erreurs.append('prix_kg_plausible : objet {"min", "max"} ou null attendu')
        return None
    avant = len(erreurs)
    minimum = _nombre_strictement_positif(valeur["min"], "prix_kg_plausible.min", erreurs)
    maximum = _nombre_strictement_positif(valeur["max"], "prix_kg_plausible.max", erreurs)
    if len(erreurs) == avant and minimum > maximum:
        erreurs.append(f"prix_kg_plausible : min ({minimum}) supérieur à max ({maximum})")
    if len(erreurs) > avant:
        return None
    return float(minimum), float(maximum)


def _analyser_nom_piece(
    valeur: object, poids_piece: object, erreurs: list[str]
) -> tuple[str, str] | None:
    """{"singulier", "pluriel"} si l'ingrédient a un poids par pièce, null sinon."""
    if poids_piece is None:
        if valeur is not None:
            erreurs.append("nom_piece : réservé aux ingrédients avec poids_piece_g")
        return None
    if not isinstance(valeur, Mapping) or set(valeur) != {"singulier", "pluriel"}:
        erreurs.append('nom_piece : objet {"singulier", "pluriel"} attendu avec poids_piece_g')
        return None
    singulier = _texte(valeur["singulier"], "nom_piece.singulier", erreurs)
    pluriel = _texte(valeur["pluriel"], "nom_piece.pluriel", erreurs)
    return (singulier, pluriel) if singulier and pluriel else None


RAYONS_FRAIS_BRUTS = frozenset(
    {Rayon.FRUITS_LEGUMES, Rayon.BOUCHERIE, Rayon.POISSONNERIE, Rayon.AUCUN}
)
"""Produits frais bruts : étiquettes évidentes, justification facultative."""

# Cohérence des étiquettes (SPEC section 12) : (condition, conséquence, message).
_REGLES_ETIQUETTES: tuple[tuple[Regime | Allergene, Regime | Allergene, str], ...] = (
    (Regime.POISSON, Allergene.POISSONS, "régime poisson sans allergène poissons"),
    (Allergene.POISSONS, Regime.POISSON, "allergène poissons sans régime poisson"),
    (Regime.OEUF, Allergene.OEUFS, "régime oeuf sans allergène oeufs"),
    (Regime.PRODUIT_LAITIER, Allergene.LAIT, "produit laitier sans allergène lait"),
    (Allergene.CRUSTACES, Regime.FRUITS_DE_MER, "crustacés sans régime fruits_de_mer"),
    (Allergene.MOLLUSQUES, Regime.FRUITS_DE_MER, "mollusques sans régime fruits_de_mer"),
    (Regime.PORC, Regime.VIANDE, "porc sans régime viande"),
)


def _incoherences_etiquettes(regimes: set[Regime], allergenes: set[Allergene]) -> list[str]:
    presentes: set[Regime | Allergene] = {*regimes, *allergenes}
    erreurs = [
        f"étiquettes incohérentes : {message}"
        for condition, consequence, message in _REGLES_ETIQUETTES
        if condition in presentes and consequence not in presentes
    ]
    # Un oeuf est toujours allergène oeufs ; l'inverse non (lysozyme d'oeuf dans un fromage).
    if (
        Allergene.OEUFS in allergenes
        and Regime.OEUF not in regimes
        and Regime.PRODUIT_LAITIER not in regimes
    ):
        erreurs.append("étiquettes incohérentes : allergène oeufs sans régime oeuf")
    return erreurs


def _liste_enum(classe: type[E], valeur: object, champ: str, erreurs: list[str]) -> tuple[E, ...]:
    """Liste de valeurs d'une énumération, sans doublon, rendue triée."""
    if not isinstance(valeur, list):
        erreurs.append(f"{champ} : liste attendue, reçu {valeur!r}")
        return ()
    valeurs = [_enum(classe, element, champ, erreurs) for element in valeur]
    connues = [v for v in valeurs if v is not None]
    if len(set(connues)) != len(connues):
        erreurs.append(f"{champ} : valeur en double dans {valeur!r}")
    return tuple(sorted(set(connues)))


def analyser_ingredient(donnees: object) -> Ingredient:
    """Convertit une entrée du référentiel en `Ingredient`, ou lève `ErreurAnalyse`."""
    if not isinstance(donnees, Mapping):
        raise ErreurAnalyse(["ingrédient : objet JSON attendu"])
    erreurs: list[str] = []
    if not _verifier_cles(donnees, CLES_INGREDIENT, "", erreurs, CLES_INGREDIENT_FACULTATIVES):
        raise ErreurAnalyse(erreurs)

    identifiant = _slug(donnees["id"], "id", erreurs)
    nom = _texte(donnees["nom"], "nom", erreurs)

    code = donnees["code_ciqual"]
    if code is not None and (not _est_entier(code) or code <= 0):
        erreurs.append(f"code_ciqual : entier > 0 ou null attendu, reçu {code!r}")

    nova = donnees["nova"]
    if not _est_entier(nova) or not 1 <= nova <= 4:
        erreurs.append(f"nova : entier de 1 à 4 attendu, reçu {nova!r}")

    exception = _texte_ou_null(donnees["exception_nova4"], "exception_nova4", erreurs)
    if exception is not None and nova != 4:
        erreurs.append("exception_nova4 : réservé aux ingrédients NOVA 4")

    rayon = _enum(Rayon, donnees["rayon"], "rayon", erreurs)
    flv = _booleen(donnees["fruit_legume_legumineuse"], "fruit_legume_legumineuse", erreurs)
    viande_rouge = _booleen(donnees["viande_rouge"], "viande_rouge", erreurs)
    minimum = _nombre_strictement_positif(donnees["quantite_min_g"], "quantite_min_g", erreurs)
    maximum = _nombre_strictement_positif(donnees["quantite_max_g"], "quantite_max_g", erreurs)
    if minimum and maximum and minimum > maximum:
        erreurs.append(f"quantite_min_g ({minimum}) supérieure à quantite_max_g ({maximum})")

    poids_piece = donnees["poids_piece_g"]
    if poids_piece is not None:
        poids_piece = _nombre_strictement_positif(poids_piece, "poids_piece_g", erreurs)
    nom_piece = _analyser_nom_piece(donnees["nom_piece"], donnees["poids_piece_g"], erreurs)
    source_poids_piece = _texte_ou_null(
        donnees["source_poids_piece"], "source_poids_piece", erreurs
    )
    if donnees["poids_piece_g"] is None and source_poids_piece is not None:
        erreurs.append("source_poids_piece : réservé aux ingrédients avec poids_piece_g")
    if donnees["poids_piece_g"] is not None and source_poids_piece is None:
        erreurs.append("source_poids_piece : obligatoire avec poids_piece_g (masse utile sourcée)")
    code_cuit = donnees["code_ciqual_cuit"]
    if code_cuit is not None:
        if not _est_entier(code_cuit) or code_cuit <= 0:
            erreurs.append(f"code_ciqual_cuit : entier > 0 ou null attendu, reçu {code_cuit!r}")
        elif code is None:
            erreurs.append("code_ciqual_cuit : exige un code_ciqual (aliment cru)")
        elif code_cuit == code:
            erreurs.append("code_ciqual_cuit : identique à code_ciqual")
    approximation = _texte_ou_null(donnees["approximation"], "approximation", erreurs)
    absences = _analyser_absences(donnees["absences_a_zero"], erreurs)
    fourchette = _analyser_fourchette(donnees["prix_kg_plausible"], erreurs)

    placard = _booleen(donnees["placard"], "placard", erreurs)
    g_par_cac: float | None = None
    if "g_par_cuillere_a_cafe" in donnees:
        g_par_cac = _nombre_strictement_positif(
            donnees["g_par_cuillere_a_cafe"], "g_par_cuillere_a_cafe", erreurs
        )
    source_cuillere = _texte_ou_null(donnees.get("source_cuillere"), "source_cuillere", erreurs)
    if "g_par_cuillere_a_cafe" in donnees and source_cuillere is None:
        erreurs.append("source_cuillere : obligatoire avec g_par_cuillere_a_cafe (densité sourcée)")
    if "g_par_cuillere_a_cafe" not in donnees and source_cuillere is not None:
        erreurs.append("source_cuillere : réservé aux ingrédients avec g_par_cuillere_a_cafe")
    regimes = _liste_enum(Regime, donnees["regimes"], "regimes", erreurs)
    allergenes = _liste_enum(Allergene, donnees["allergenes"], "allergenes", erreurs)
    justification = _texte_ou_null(
        donnees["justification_etiquettes"], "justification_etiquettes", erreurs
    )
    if rayon is not None and rayon not in RAYONS_FRAIS_BRUTS and justification is None:
        erreurs.append(
            f"justification_etiquettes : obligatoire pour un produit du rayon {rayon.value} "
            "(étiquettes d'un produit transformé ou emballé)"
        )
    if rayon is Rayon.POISSONNERIE and not {Regime.POISSON, Regime.FRUITS_DE_MER} & set(regimes):
        erreurs.append("regimes : un produit de poissonnerie porte poisson ou fruits_de_mer")
    erreurs.extend(_incoherences_etiquettes(set(regimes), set(allergenes)))

    if erreurs or rayon is None:
        raise ErreurAnalyse(erreurs)
    return Ingredient(
        id=identifiant,
        nom=nom,
        code_ciqual=code,
        nova=nova,
        exception_nova4=exception,
        rayon=rayon,
        fruit_legume_legumineuse=flv,
        viande_rouge=viande_rouge,
        quantite_min_g=minimum,
        quantite_max_g=maximum,
        poids_piece_g=poids_piece,
        code_ciqual_cuit=code_cuit,
        approximation=approximation,
        absences_a_zero=absences,
        prix_kg_plausible=fourchette,
        nom_piece=nom_piece,
        source_poids_piece=source_poids_piece,
        regimes=regimes,
        allergenes=allergenes,
        justification_etiquettes=justification,
        placard=placard,
        g_par_cuillere_a_cafe=g_par_cac,
        source_cuillere=source_cuillere,
    )
