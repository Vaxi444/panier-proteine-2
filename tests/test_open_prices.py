"""Tests de l'outil de mise à jour des prix depuis Open Prices (sans téléchargement).

Prix FICTIFS, choisis pour des calculs de tête.
"""

from datetime import date
from typing import Any

import pytest

import pipeline.open_prices as sp
from pipeline.open_prices import Observation, Regle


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
        assert resultat is not None
        assert resultat[0] == pytest.approx(attendu[0])
        assert resultat[1] == attendu[1]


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


# --- Choix du prix d'un ingrédient ---

REGLE_KG = Regle(categories=("en:rices",))


def obs(
    valeur: float,
    enseigne: str | None = None,
    *,
    unite: str = "kg",
    promo: bool = False,
    format_vente: tuple[float, str] | None = (500, "g"),
    produit: str | None = "1",
    jour: date = date(2026, 11, 1),
) -> Observation:
    return Observation(valeur, unite, enseigne, promo, format_vente, produit, jour)


def test_mediane_france_sans_assez_de_prix_leclerc() -> None:
    observations = [obs(float(v)) for v in range(1, 40)] + [obs(100.0, "leclerc")] * 9
    entree = sp.choisir_prix(observations, REGLE_KG)
    assert entree is not None
    assert entree["perimetre"] == "france"
    assert entree["nb_prix"] == 48
    assert entree["source"] == "open_prices"
    assert entree["date_recente"] == "2026-11-01"
    assert entree["date_mediane"] == "2026-11-01"
    assert entree["reference"] is None
    assert entree["unite"] == "kg"


def test_mediane_leclerc_avec_au_moins_10_prix() -> None:
    observations = [obs(2.0)] * 40 + [obs(3.0, "leclerc")] * 10
    entree = sp.choisir_prix(observations, REGLE_KG)
    assert entree is not None
    assert entree["perimetre"] == "leclerc"
    assert entree["valeur"] == 3.0
    assert entree["nb_prix"] == 10


def test_promotions_exclues() -> None:
    observations = [obs(2.0)] * 30 + [obs(0.5, promo=True)] * 40
    entree = sp.choisir_prix(observations, REGLE_KG)
    assert entree is not None
    assert entree["valeur"] == 2.0
    assert entree["nb_prix"] == 30


def test_unite_la_plus_representee() -> None:
    observations = [obs(1.2, unite="piece")] * 20 + [obs(9.0)] * 12
    entree = sp.choisir_prix(observations, REGLE_KG)
    assert entree is not None
    assert entree["unite"] == "piece"


def test_moins_de_10_prix_pas_de_prix() -> None:
    assert sp.choisir_prix([obs(14.0)] * 9, REGLE_KG) is None


@pytest.mark.parametrize(
    ("observations", "regle", "attendu"),
    [
        ([obs(2.0)] * 30, REGLE_KG, False),
        ([obs(2.0)] * 29, REGLE_KG, True),  # moins de 30 prix
        ([obs(1.0)] * 15 + [obs(5.0)] * 15, REGLE_KG, True),  # p90 / p10 > 4
        ([obs(2.0)] * 30, Regle(categories=("x",), a_controler=True), True),  # conserve
    ],
)
def test_a_controler(observations: list[Observation], regle: Regle, attendu: bool) -> None:
    entree = sp.choisir_prix(observations, regle)
    assert entree is not None
    assert entree["a_controler"] is attendu


def test_unite_de_vente_la_plus_frequente() -> None:
    observations = [obs(2.0, format_vente=(500, "g"), produit=p) for p in "abc"] + [
        obs(2.0, format_vente=(1000, "g"), produit="d")
    ] * 9
    assert sp.choisir_unite_vente(observations, "kg") == {
        "quantite": 500,
        "unite": "g",
        "source": "open_prices",
        "nb_produits": 3,
    }


def test_format_sur_trop_peu_de_produits_repli_sur_le_vrac() -> None:
    observations = [obs(2.0, format_vente=(19, "g"), produit="a")] + [
        obs(3.0, format_vente=None, produit=None)
    ] * 5
    assert sp.choisir_unite_vente(observations, "kg") == {
        "quantite": None,
        "unite": "au_poids",
        "source": "open_prices",
        "nb_produits": None,
    }


def test_format_sur_trop_peu_de_produits_sans_vrac() -> None:
    observations = [obs(2.0, format_vente=(19, "g"), produit="a")] * 4
    assert sp.choisir_unite_vente(observations, "kg") is None


def test_unite_de_vente_dans_l_unite_du_prix() -> None:
    # Avocat : prix à la pièce en vrac ; un filet de 400 g au kg ne compte pas.
    observations = [obs(1.5, unite="piece", format_vente=None, produit=None)] * 5 + [
        obs(5.0, format_vente=(400, "g"), produit=p) for p in "abc"
    ]
    assert sp.choisir_unite_vente(observations, "piece") == {
        "quantite": 1,
        "unite": "piece",
        "source": "open_prices",
        "nb_produits": None,
    }


def test_boite_d_oeufs_en_pieces() -> None:
    observations = [obs(0.3, unite="piece", format_vente=(6, "piece"), produit=p) for p in "abc"]
    assert sp.choisir_unite_vente(observations, "piece") == {
        "quantite": 6,
        "unite": "piece",
        "source": "open_prices",
        "nb_produits": 3,
    }


def test_format_vente_d_un_produit_aux_oeufs() -> None:
    regle = Regle(categories=("en:eggs",), unite="piece")
    produit_oeufs = {
        "product_name": "6 gros oeufs",
        "product_quantity": 408,
        "product_quantity_unit": "g",
    }
    assert sp.format_vente(produit_oeufs, regle) == (6, "piece")
    assert sp.format_vente(produit_oeufs, REGLE_KG) == (408, "g")
    assert sp.format_vente(None, REGLE_KG) is None


def test_unite_de_vente_inconnue() -> None:
    assert sp.choisir_unite_vente([], "kg") is None


# --- Fusion avec le fichier existant ---


def entree_prix(valeur: float, source: str) -> dict[str, Any]:
    return {
        "valeur": valeur,
        "unite": "kg",
        "source": source,
        "date_recente": "2026-01-01",
        "date_mediane": "2026-01-01",
        "reference": None if source == "open_prices" else "relevé",
        "nb_prix": 40 if source == "open_prices" else None,
        "perimetre": "france" if source == "open_prices" else None,
        "a_controler": False,
    }


def test_fusion_preserve_le_manuel_et_les_masses_utiles() -> None:
    masse = {"grammes": 915, "source": "Codex"}
    vente_manuelle = {"quantite": 1, "unite": "piece", "source": "manuel", "nb_produits": None}
    ancien: dict[str, dict[str, Any]] = {
        "dinde": {"prix": entree_prix(13.9, "manuel"), "unite_vente": None, "masse_utile": None},
        "huile": {
            "prix": entree_prix(9.0, "open_prices"),
            "unite_vente": vente_manuelle,
            "masse_utile": masse,
        },
        "riz": {"prix": entree_prix(4.0, "open_prices"), "unite_vente": None, "masse_utile": None},
    }
    nouveau: dict[str, dict[str, Any]] = {
        "dinde": {"prix": entree_prix(15.0, "open_prices"), "unite_vente": None},
        "huile": {"prix": entree_prix(10.0, "open_prices"), "unite_vente": None},
        "riz": {"prix": None, "unite_vente": None},
        "tofu": {"prix": entree_prix(11.0, "open_prices"), "unite_vente": None},
    }
    fusion = sp.fusionner(ancien, nouveau)
    assert fusion["dinde"]["prix"]["valeur"] == 13.9  # manuel préservé
    assert fusion["huile"]["prix"]["valeur"] == 10.0  # Open Prices mis à jour
    assert fusion["huile"]["masse_utile"] == masse
    assert fusion["huile"]["unite_vente"] == vente_manuelle
    assert fusion["riz"]["prix"] is None  # plus assez de prix : pas de prix inventé
    assert fusion["tofu"]["masse_utile"] is None
    assert list(fusion) == ["dinde", "huile", "riz", "tofu"]


def test_dates_du_releve() -> None:
    jours = [date(2026, 1, 10), date(2026, 3, 1), date(2026, 5, 20), date(2026, 9, 2)] * 3
    observations = [obs(2.0, jour=j) for j in jours]
    entree = sp.choisir_prix(observations, REGLE_KG)
    assert entree is not None
    assert entree["date_recente"] == "2026-09-02"
    assert entree["date_mediane"] == "2026-03-01"  # médiane basse : une date observée


@pytest.mark.parametrize(
    ("quantite", "attendu"), [(220, False), (500, True), (1000, True), (2500, False), (None, False)]
)
def test_taille_de_produit(quantite: float | None, attendu: bool) -> None:
    regle = Regle(categories=("en:rices",), quantite_min=400, quantite_max=2000)
    assert sp.correspond(regle, produit("Riz basmati", ["en:rices"], quantite)) is attendu


def test_produits_principaux() -> None:
    observations = (
        [obs(2.0, produit="a", format_vente=(500, "g"))] * 3
        + [obs(4.0, produit="a", format_vente=(500, "g"))]
        + [obs(9.0, produit="b", format_vente=(220, "g"))]
        + [obs(1.5, produit=None, format_vente=None)] * 2
    )
    noms = {"a": "Riz basmati", "b": "Riz basmati doypack"}
    assert sp.produits_principaux(observations, noms, n=2) == [
        {"produit": "Riz basmati", "format": "500 g", "nb_prix": 4, "mediane": 2.0, "unite": "kg"},
        {"produit": "vrac", "format": None, "nb_prix": 2, "mediane": 1.5, "unite": "kg"},
    ]
