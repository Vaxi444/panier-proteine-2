"""Contrôles sur les vraies données du dépôt (sans la table Ciqual)."""

import json
from pathlib import Path

import pytest

from pipeline.fichiers import charger_recettes, charger_referentiel
from pipeline.modeles import Rayon, Unite
from pipeline.prix import analyser_prix

DONNEES = Path(__file__).resolve().parent.parent / "data"
# Points de code plutôt que caractères littéraux, pour ne pas les introduire ici.
CARACTERES_INTERDITS = {
    chr(0x2019): "apostrophe courbe",
    chr(0x2018): "apostrophe courbe",
    chr(0x201C): "guillemet courbe",
    chr(0x201D): "guillemet courbe",
    chr(0x00AB): "guillemet français",
    chr(0x00BB): "guillemet français",
    chr(0x2014): "tiret long",
    chr(0x2013): "tiret moyen",
    chr(0x00A0): "espace insécable",
    chr(0x202F): "espace fine insécable",
    chr(0x200B): "caractère invisible",
    chr(0xFEFF): "BOM",
}


def test_referentiel_charge() -> None:
    referentiel = charger_referentiel(DONNEES / "ingredients.json")
    assert len(referentiel) >= 30


def test_recettes_analysees_sans_rejet() -> None:
    recettes, rejets = charger_recettes(DONNEES / "recettes")
    assert rejets == []
    assert len(recettes) >= 20


def test_recettes_n_utilisent_que_des_ingredients_du_referentiel() -> None:
    referentiel = charger_referentiel(DONNEES / "ingredients.json")
    recettes, _ = charger_recettes(DONNEES / "recettes")
    inconnus = {
        (recette.id, ligne.ingredient)
        for recette in recettes
        for ligne in recette.ingredients
        if ligne.ingredient not in referentiel
    }
    assert inconnus == set()


def test_pieces_ont_un_poids_unitaire() -> None:
    referentiel = charger_referentiel(DONNEES / "ingredients.json")
    recettes, _ = charger_recettes(DONNEES / "recettes")
    sans_poids = {
        (recette.id, ligne.ingredient)
        for recette in recettes
        for ligne in recette.ingredients
        if ligne.unite is Unite.PIECE and referentiel[ligne.ingredient].poids_piece_g is None
    }
    assert sans_poids == set()


def test_masse_utile_d_une_piece_ecrite_une_seule_fois() -> None:
    """Prix à la pièce et poids par pièce : la masse utile vient du référentiel seul."""
    referentiel = charger_referentiel(DONNEES / "ingredients.json")
    prix = analyser_prix(json.loads((DONNEES / "prix.json").read_text(encoding="utf-8")))
    en_double = {
        identifiant
        for identifiant, entree in prix.items()
        if entree.prix is not None
        and entree.prix.unite == "piece"
        and entree.masse_utile is not None
        and referentiel[identifiant].poids_piece_g is not None
    }
    assert en_double == set()


FRAIS_EN_GRAMMES = {
    "epinards": "feuilles vendues au poids ou en sachet",
    "gingembre": "aromate, quelques grammes",
    "coriandre": "herbe, quelques grammes d'une botte",
}
"""Fruits et légumes frais comptés en grammes (journal, SPEC section 12)."""


def test_fruits_et_legumes_frais_en_pieces() -> None:
    """Rayon fruits et légumes : pièce avec poids moyen, sauf exceptions listées."""
    referentiel = charger_referentiel(DONNEES / "ingredients.json")
    recettes, _ = charger_recettes(DONNEES / "recettes")
    frais = {
        identifiant
        for identifiant, ingredient in referentiel.items()
        if ingredient.rayon is Rayon.FRUITS_LEGUMES and identifiant not in FRAIS_EN_GRAMMES
    }
    assert {i for i in frais if referentiel[i].poids_piece_g is None} == set()
    en_grammes = {
        (recette.id, ligne.ingredient)
        for recette in recettes
        for ligne in recette.ingredients
        if ligne.ingredient in frais and ligne.unite is not Unite.PIECE
    }
    assert en_grammes == set()


@pytest.mark.parametrize(
    "chemin",
    [DONNEES / "ingredients.json", *sorted((DONNEES / "recettes").glob("*.json"))],
    ids=lambda chemin: chemin.name,
)
def test_typographie(chemin: Path) -> None:
    texte = chemin.read_text(encoding="utf-8")
    trouves = {nom for caractere, nom in CARACTERES_INTERDITS.items() if caractere in texte}
    assert trouves == set()
