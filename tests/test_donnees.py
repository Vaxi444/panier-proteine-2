"""Contrôles sur les vraies données du dépôt (sans la table Ciqual)."""

from pathlib import Path

import pytest

from pipeline.fichiers import charger_recettes, charger_referentiel
from pipeline.modeles import Unite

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


@pytest.mark.parametrize(
    "chemin",
    [DONNEES / "ingredients.json", *sorted((DONNEES / "recettes").glob("*.json"))],
    ids=lambda chemin: chemin.name,
)
def test_typographie(chemin: Path) -> None:
    texte = chemin.read_text(encoding="utf-8")
    trouves = {nom for caractere, nom in CARACTERES_INTERDITS.items() if caractere in texte}
    assert trouves == set()
