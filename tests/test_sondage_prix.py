"""Tests des calculs du script jetable scripts/sondage_prix.py (sans téléchargement)."""

import importlib.util
from datetime import date
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest


def _charger() -> ModuleType:
    chemin = Path(__file__).resolve().parent.parent / "scripts" / "sondage_prix.py"
    spec = importlib.util.spec_from_file_location("sondage_prix", chemin)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sp: Any = _charger()


def produit(
    nom: str, categories: list[str], quantite: float | None = 500, unite: str | None = "g"
) -> dict[str, Any]:
    return {
        "product_name": nom,
        "categories_tags": categories,
        "product_quantity": quantite,
        "product_quantity_unit": unite,
    }


# --- Texte ---


def test_normaliser() -> None:
    assert sp.normaliser("Œufs Frais, Élevés AU sol") == "oeufs frais, eleves au sol"


# --- Prix unitaire ---


@pytest.mark.parametrize(
    ("prix", "quantite", "unite", "attendu"),
    [
        (2.5, 500, "g", (5.0, "kg")),
        (6.0, 750, "ml", (8.0, "l")),
        (1.0, None, None, None),
        (1.0, 40, "%", None),
        (1.0, 0, "g", None),
    ],
)
def test_prix_par_kg_ou_litre(
    prix: float, quantite: float | None, unite: str | None, attendu: tuple[float, str] | None
) -> None:
    resultat = sp.prix_par_quantite(prix, quantite, unite)
    if attendu is None:
        assert resultat is None
    else:
        assert resultat == (pytest.approx(attendu[0]), attendu[1])


@pytest.mark.parametrize(
    ("nom", "attendu"),
    [
        ("6 Gros Oeufs", 6),
        ("Oeufs plein air Label Rouge x6", 6),
        ("10 oeufs frais", 10),
        ("Boite de 12 oeufs", 12),
        ("L'Oeuf de nos villages", None),
    ],
)
def test_nombre_d_oeufs(nom: str, attendu: int | None) -> None:
    assert sp.nombre_de_pieces(nom) == attendu


# --- Liaison ingrédient -> produits ---


REGLE = sp.Regle(
    categories=("en:salmons",),
    nom=r"pave|filet",
    exclure=r"fume|sauce",
    exclure_categories=("en:smoked-salmons",),
)


def test_produit_retenu() -> None:
    assert sp.correspond(
        REGLE, produit("2 pavés de saumon atlantique", ["en:fishes", "en:salmons"])
    )


@pytest.mark.parametrize(
    ("nom", "categories"),
    [
        ("Pavés de saumon", ["en:fishes"]),  # catégorie absente
        ("Saumon entier", ["en:salmons"]),  # nom sans motif
        ("Filets de saumon sauce oseille", ["en:salmons"]),  # nom exclu
        ("Pavé de saumon", ["en:salmons", "en:smoked-salmons"]),  # catégorie exclue
    ],
)
def test_produit_ecarte(nom: str, categories: list[str]) -> None:
    assert not sp.correspond(REGLE, produit(nom, categories))


# --- Période, enseigne, statistiques ---


def test_periode_de_12_mois() -> None:
    debut = sp.debut_periode(date(2026, 11, 29))
    assert debut == date(2025, 11, 30)
    assert sp.dans_la_periode("2025-11-30", debut)
    assert not sp.dans_la_periode("2025-11-29", debut)
    assert not sp.dans_la_periode(None, debut)


@pytest.mark.parametrize(
    ("marque", "nom", "attendu"),
    [
        ("Centre Commercial E.Leclerc", None, "leclerc"),
        (None, "E. Leclerc Drive", "leclerc"),
        ("Lidl", None, "lidl"),
        ("Carrefour", "Carrefour Market", None),
    ],
)
def test_enseigne(marque: str | None, nom: str | None, attendu: str | None) -> None:
    assert sp.enseigne({"osm_brand": marque, "osm_name": nom}) == attendu


def test_statistiques() -> None:
    stats = sp.statistiques([1.0, 2.0, 3.0, 4.0, 100.0])
    assert stats["mediane"] == 3.0
    assert stats["p10"] < stats["mediane"] < stats["p90"]
    assert stats["n"] == 5


def test_statistiques_vides() -> None:
    assert sp.statistiques([]) == {"n": 0}


def test_texte_sans_caracteres_typographiques() -> None:
    assert sp.texte_propre(f"L{chr(0x2019)}Oeuf{chr(0xA0)}frais") == "L'Oeuf frais"
