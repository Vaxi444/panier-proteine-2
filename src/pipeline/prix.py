"""Prix des ingrédients (data/prix.json) et coût par portion des recettes.

Règles (journal des décisions, SPEC section 12) :
- un prix porte sa source (`open_prices` ou `manuel`) et sa date ;
- prix absent : pas de coût pour l'ingrédient, avertissement, jamais de prix inventé ;
- prix de plus de 12 mois : utilisé, avec un avertissement ;
- un problème de prix ne rejette pas la recette.

Coût d'une ligne = quantité dans l'unité du prix x prix. Pour passer des grammes
de la recette à l'unité du prix : `masse_utile` (grammes utiles par kg, litre ou
pièce, avec sa source), sinon 1000 g par kg, ou le poids unitaire du référentiel
pour un prix à la pièce.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from pipeline.analyse import ErreurAnalyse, _booleen, _est_entier, _texte, _verifier_cles
from pipeline.modeles import Ingredient, LigneIngredient, Rayon, Recette, Unite
from pipeline.nutrition import masse_ligne_g

UNITES_PRIX = ("kg", "l", "piece")
UNITES_VENTE = ("g", "ml", "piece", "au_poids")
SOURCES = ("open_prices", "manuel")
PERIMETRES = ("leclerc", "france")
DUREE_VALIDITE = timedelta(days=365)
GRAMMES_PAR_KG = 1000.0

CLES_FICHIER = frozenset({"open_prices", "ingredients"})
CLES_ENTREE = frozenset({"prix", "unite_vente", "masse_utile"})
CLES_PRIX = frozenset(
    {
        "valeur",
        "unite",
        "source",
        "date_recente",
        "date_mediane",
        "reference",
        "nb_prix",
        "perimetre",
        "a_controler",
    }
)
CLES_UNITE_VENTE = frozenset({"quantite", "unite", "source", "nb_produits"})
CLES_MASSE_UTILE = frozenset({"grammes", "source"})


@dataclass(frozen=True)
class Prix:
    valeur: float
    """Euros par `unite`."""
    unite: str
    source: str
    date_recente: date
    """Relevé le plus récent pris en compte ; sert à la péremption."""
    date_mediane: date
    """Date médiane des relevés (égale à date_recente pour un relevé unique)."""
    reference: str | None
    """Prix manuel : d'où vient la valeur (obligatoire) ; Open Prices : None."""
    nb_prix: int | None
    perimetre: str | None
    """Open Prices : médiane Leclerc ou France."""
    a_controler: bool


@dataclass(frozen=True)
class UniteVente:
    """Format vendu en magasin (paquet de 500 g, pièce, au poids...)."""

    quantite: float | None
    unite: str
    source: str
    nb_produits: int | None


@dataclass(frozen=True)
class MasseUtile:
    """Grammes de l'ingrédient (tel que compté dans les recettes) par unité de prix."""

    grammes: float
    source: str


@dataclass(frozen=True)
class EntreePrix:
    prix: Prix | None
    unite_vente: UniteVente | None
    masse_utile: MasseUtile | None


@dataclass(frozen=True)
class CoutLigne:
    cout_eur: float | None
    avertissements: tuple[str, ...]
    manque: str | None = None
    """prix_absent, masse_utile ou poids_piece quand le coût est incalculable."""


@dataclass(frozen=True)
class CoutRecette:
    cout_portion_eur: float
    """Somme des coûts calculés ; partielle si `complet` est faux."""
    complet: bool
    par_ingredient: dict[str, float | None]
    avertissements: tuple[str, ...]


# --- Lecture stricte ---


def _choix(valeur: object, permis: tuple[str, ...], champ: str, erreurs: list[str]) -> str:
    if valeur not in permis:
        erreurs.append(f"{champ} : valeur {valeur!r} non permise ({', '.join(permis)})")
        return ""
    return str(valeur)


def _positif(valeur: object, champ: str, erreurs: list[str]) -> float:
    if isinstance(valeur, bool) or not isinstance(valeur, int | float) or valeur <= 0:
        erreurs.append(f"{champ} : nombre > 0 attendu, reçu {valeur!r}")
        return 0.0
    return float(valeur)


def _date(valeur: object, champ: str, erreurs: list[str]) -> date | None:
    try:
        return date.fromisoformat(str(valeur))
    except ValueError:
        erreurs.append(f"{champ} : AAAA-MM-JJ attendu, reçu {valeur!r}")
        return None


def _entier_ou_null(valeur: object, champ: str, erreurs: list[str]) -> int | None:
    if valeur is None:
        return None
    if not _est_entier(valeur) or not isinstance(valeur, int) or valeur < 1:
        erreurs.append(f"{champ} : entier >= 1 ou null attendu, reçu {valeur!r}")
        return None
    return valeur


def _analyser_prix(donnees: Mapping[str, Any], contexte: str, erreurs: list[str]) -> Prix | None:
    if not _verifier_cles(donnees, CLES_PRIX, contexte, erreurs):
        return None
    avant = len(erreurs)
    valeur = _positif(donnees["valeur"], f"{contexte}valeur", erreurs)
    unite = _choix(donnees["unite"], UNITES_PRIX, f"{contexte}unite", erreurs)
    source = _choix(donnees["source"], SOURCES, f"{contexte}source", erreurs)
    recente = _date(donnees["date_recente"], f"{contexte}date_recente", erreurs)
    mediane = _date(donnees["date_mediane"], f"{contexte}date_mediane", erreurs)
    if recente is not None and mediane is not None and mediane > recente:
        erreurs.append(f"{contexte}date_mediane : postérieure à date_recente")
    reference = donnees["reference"]
    if source == "manuel":
        reference = _texte(reference, f"{contexte}reference", erreurs)
    elif reference is not None:
        erreurs.append(f"{contexte}reference : null attendu pour un prix Open Prices")
    nb_prix = _entier_ou_null(donnees["nb_prix"], f"{contexte}nb_prix", erreurs)
    perimetre = donnees["perimetre"]
    if perimetre is not None:
        perimetre = _choix(perimetre, PERIMETRES, f"{contexte}perimetre", erreurs)
    if source == "open_prices":
        if donnees["nb_prix"] is None:
            erreurs.append(f"{contexte}nb_prix : obligatoire pour un prix Open Prices")
        if donnees["perimetre"] is None:
            erreurs.append(f"{contexte}perimetre : obligatoire pour un prix Open Prices")
    a_controler = _booleen(donnees["a_controler"], f"{contexte}a_controler", erreurs)
    if len(erreurs) > avant or recente is None or mediane is None:
        return None
    return Prix(valeur, unite, source, recente, mediane, reference, nb_prix, perimetre, a_controler)


def _analyser_unite_vente(
    donnees: Mapping[str, Any], contexte: str, erreurs: list[str]
) -> UniteVente | None:
    if not _verifier_cles(donnees, CLES_UNITE_VENTE, contexte, erreurs):
        return None
    avant = len(erreurs)
    unite = _choix(donnees["unite"], UNITES_VENTE, f"{contexte}unite", erreurs)
    quantite = donnees["quantite"]
    if quantite is not None or unite != "au_poids":
        quantite = _positif(quantite, f"{contexte}quantite", erreurs)
    source = _choix(donnees["source"], SOURCES, f"{contexte}source", erreurs)
    nb_produits = _entier_ou_null(donnees["nb_produits"], f"{contexte}nb_produits", erreurs)
    if len(erreurs) > avant:
        return None
    return UniteVente(quantite, unite, source, nb_produits)


def _analyser_masse_utile(
    donnees: Mapping[str, Any], contexte: str, erreurs: list[str]
) -> MasseUtile | None:
    if not _verifier_cles(donnees, CLES_MASSE_UTILE, contexte, erreurs):
        return None
    avant = len(erreurs)
    grammes = _positif(donnees["grammes"], f"{contexte}grammes", erreurs)
    source = _texte(donnees["source"], f"{contexte}source", erreurs)
    if len(erreurs) > avant:
        return None
    return MasseUtile(grammes, source)


def _sous_objet(
    donnees: Mapping[str, Any], cle: str, contexte: str, erreurs: list[str]
) -> Mapping[str, Any] | None:
    valeur = donnees[cle]
    if valeur is None:
        return None
    if not isinstance(valeur, Mapping):
        erreurs.append(f"{contexte}{cle} : objet ou null attendu")
        return None
    return valeur


def analyser_prix(donnees: object) -> dict[str, EntreePrix]:
    """Contenu de data/prix.json -> entrées par ingrédient, ou `ErreurAnalyse`."""
    erreurs: list[str] = []
    if not isinstance(donnees, Mapping) or not _verifier_cles(
        donnees, CLES_FICHIER, "prix.json : ", erreurs
    ):
        raise ErreurAnalyse(erreurs or ["prix.json : objet attendu"])
    ingredients = donnees["ingredients"]
    if not isinstance(ingredients, Mapping):
        raise ErreurAnalyse(["prix.json : ingredients : objet attendu"])

    table: dict[str, EntreePrix] = {}
    for identifiant, entree in ingredients.items():
        contexte = f"{identifiant} : "
        if not isinstance(entree, Mapping) or not _verifier_cles(
            entree, CLES_ENTREE, contexte, erreurs
        ):
            if not isinstance(entree, Mapping):
                erreurs.append(f"{contexte}objet attendu")
            continue
        brut_prix = _sous_objet(entree, "prix", contexte, erreurs)
        brut_vente = _sous_objet(entree, "unite_vente", contexte, erreurs)
        brut_masse = _sous_objet(entree, "masse_utile", contexte, erreurs)
        table[identifiant] = EntreePrix(
            prix=None
            if brut_prix is None
            else _analyser_prix(brut_prix, f"{contexte}prix.", erreurs),
            unite_vente=None
            if brut_vente is None
            else _analyser_unite_vente(brut_vente, f"{contexte}unite_vente.", erreurs),
            masse_utile=None
            if brut_masse is None
            else _analyser_masse_utile(brut_masse, f"{contexte}masse_utile.", erreurs),
        )
    if erreurs:
        raise ErreurAnalyse(erreurs)
    return table


# --- Coût ---


def _perime(prix: Prix, aujourd_hui: date) -> bool:
    return aujourd_hui - prix.date_recente > DUREE_VALIDITE


def prix_kg(ingredient: Ingredient, entree: EntreePrix | None) -> float | None:
    """Euros par kg de l'ingrédient tel que compté dans les recettes (égoutté, chair,
    jus...), ou None si le prix ou la conversion manque."""
    if entree is None or entree.prix is None:
        return None
    prix = entree.prix
    grammes = None if entree.masse_utile is None else entree.masse_utile.grammes
    if grammes is None and prix.unite == "kg":
        grammes = GRAMMES_PAR_KG
    if grammes is None and prix.unite == "piece":
        grammes = ingredient.poids_piece_g
    if grammes is None:
        return None
    return prix.valeur / grammes * GRAMMES_PAR_KG


def cout_ligne(
    ligne: LigneIngredient,
    ingredient: Ingredient,
    entree: EntreePrix | None,
    aujourd_hui: date,
) -> CoutLigne:
    """Coût d'une ligne de recette pour 1 portion."""
    if ingredient.rayon is Rayon.AUCUN:
        return CoutLigne(0.0, ())
    nom = ingredient.id
    prix = None if entree is None else entree.prix
    if prix is None:
        return CoutLigne(None, (f"{nom} : prix absent, coût non calculé",), "prix_absent")

    avertissements: list[str] = []
    if _perime(prix, aujourd_hui):
        avertissements.append(
            f"{nom} : prix périmé, relevé le plus récent du "
            f"{prix.date_recente.isoformat()} (plus de 12 mois)"
        )
    if prix.a_controler:
        avertissements.append(f"{nom} : prix Open Prices à contrôler")
    masse_utile = (
        None if entree is None or entree.masse_utile is None else entree.masse_utile.grammes
    )

    if prix.unite == "piece":
        if ligne.unite is Unite.PIECE:
            return CoutLigne(ligne.quantite * prix.valeur, tuple(avertissements))
        grammes_par_piece = masse_utile if masse_utile is not None else ingredient.poids_piece_g
        if grammes_par_piece is None:
            avertissements.append(f"{nom} : masse utile par piece absente, coût non calculé")
            return CoutLigne(None, tuple(avertissements), "masse_utile")
        return CoutLigne(ligne.quantite / grammes_par_piece * prix.valeur, tuple(avertissements))

    grammes = masse_ligne_g(ligne, ingredient)
    if grammes is None:
        avertissements.append(f"{nom} : quantité en pièces sans poids unitaire, coût non calculé")
        return CoutLigne(None, tuple(avertissements), "poids_piece")
    grammes_par_unite = masse_utile
    if grammes_par_unite is None and prix.unite == "kg":
        grammes_par_unite = GRAMMES_PAR_KG
    if grammes_par_unite is None:
        avertissements.append(f"{nom} : masse utile par {prix.unite} absente, coût non calculé")
        return CoutLigne(None, tuple(avertissements), "masse_utile")
    return CoutLigne(grammes / grammes_par_unite * prix.valeur, tuple(avertissements))


def cout_recette(
    recette: Recette,
    referentiel: Mapping[str, Ingredient],
    prix: Mapping[str, EntreePrix],
    aujourd_hui: date,
) -> CoutRecette:
    par_ingredient: dict[str, float | None] = {}
    avertissements: list[str] = []
    for ligne in recette.ingredients:
        resultat = cout_ligne(
            ligne, referentiel[ligne.ingredient], prix.get(ligne.ingredient), aujourd_hui
        )
        par_ingredient[ligne.ingredient] = resultat.cout_eur
        avertissements.extend(resultat.avertissements)
    return CoutRecette(
        cout_portion_eur=sum(c for c in par_ingredient.values() if c is not None),
        complet=all(c is not None for c in par_ingredient.values()),
        par_ingredient=par_ingredient,
        avertissements=tuple(avertissements),
    )


def problemes_prix(
    recettes: Iterable[Recette],
    referentiel: Mapping[str, Ingredient],
    prix: Mapping[str, EntreePrix],
    aujourd_hui: date,
) -> dict[str, list[dict[str, Any]]]:
    """Ingrédients à traiter pour les prix, avec les recettes concernées
    (les plus fréquents d'abord)."""
    categories = (
        "prix_absents",
        "prix_perimes",
        "prix_a_controler",
        "conversions_manquantes",
        "unites_vente_manquantes",
        "prix_hors_fourchette",
    )
    trouves: dict[str, dict[str, set[str]]] = {c: {} for c in categories}

    def noter(categorie: str, ingredient: str, recette: str) -> None:
        trouves[categorie].setdefault(ingredient, set()).add(recette)

    for recette in recettes:
        for ligne in recette.ingredients:
            ingredient = referentiel.get(ligne.ingredient)
            if ingredient is None or ingredient.rayon is Rayon.AUCUN:
                continue
            entree = prix.get(ingredient.id)
            resultat = cout_ligne(ligne, ingredient, entree, aujourd_hui)
            if resultat.manque == "prix_absent":
                noter("prix_absents", ingredient.id, recette.id)
            elif resultat.manque is not None:
                noter("conversions_manquantes", ingredient.id, recette.id)
            if entree is not None and entree.prix is not None:
                if _perime(entree.prix, aujourd_hui):
                    noter("prix_perimes", ingredient.id, recette.id)
                if entree.prix.a_controler:
                    noter("prix_a_controler", ingredient.id, recette.id)
            if entree is None or entree.unite_vente is None:
                noter("unites_vente_manquantes", ingredient.id, recette.id)
            if _hors_fourchette(ingredient, entree):
                noter("prix_hors_fourchette", ingredient.id, recette.id)

    synthese: dict[str, list[dict[str, Any]]] = {
        categorie: [
            {"ingredient": nom, "recettes": sorted(par_nom[nom])}
            for nom in sorted(par_nom, key=lambda n: (-len(par_nom[n]), n))
        ]
        for categorie, par_nom in trouves.items()
    }
    for alerte in synthese["prix_hors_fourchette"]:
        ingredient = referentiel[alerte["ingredient"]]
        valeur = prix_kg(ingredient, prix.get(ingredient.id))
        assert valeur is not None and ingredient.prix_kg_plausible is not None
        alerte["prix_kg"] = round(valeur, 2)
        alerte["fourchette"] = list(ingredient.prix_kg_plausible)
        alerte["recettes"] = alerte.pop("recettes")
    return synthese


def _hors_fourchette(ingredient: Ingredient, entree: EntreePrix | None) -> bool:
    if ingredient.prix_kg_plausible is None:
        return False
    valeur = prix_kg(ingredient, entree)
    if valeur is None:
        return False
    minimum, maximum = ingredient.prix_kg_plausible
    return not minimum <= valeur <= maximum
