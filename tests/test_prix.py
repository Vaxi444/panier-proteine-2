"""Tests des prix et du coût par portion.

Les prix et masses ci-dessous sont FICTIFS, choisis pour des calculs de tête.
"""

import copy
from datetime import date
from typing import Any

import pytest

from pipeline.analyse import ErreurAnalyse
from pipeline.modeles import (
    Cuisine,
    Etape,
    Ingredient,
    LigneIngredient,
    Rayon,
    Recette,
    TypePlat,
    Unite,
)
from pipeline.prix import (
    EntreePrix,
    MasseUtile,
    Prix,
    analyser_prix,
    cout_ligne,
    cout_recette,
    prix_kg,
    problemes_prix,
)

AUJOURD_HUI = date(2026, 11, 30)


def ingredient(
    identifiant: str,
    *,
    poids_piece_g: float | None = None,
    rayon: Rayon = Rayon.EPICERIE,
    fourchette: tuple[float, float] | None = None,
) -> Ingredient:
    return Ingredient(
        id=identifiant,
        nom=identifiant,
        code_ciqual=1,
        code_ciqual_cuit=None,
        nova=1,
        exception_nova4=None,
        rayon=rayon,
        fruit_legume_legumineuse=False,
        viande_rouge=False,
        quantite_min_g=1,
        quantite_max_g=1000,
        poids_piece_g=poids_piece_g,
        approximation=None,
        absences_a_zero={},
        prix_kg_plausible=fourchette,
    )


def ligne(identifiant: str, quantite: float, unite: Unite = Unite.GRAMME) -> LigneIngredient:
    return LigneIngredient(ingredient=identifiant, quantite=quantite, unite=unite, preparation=None)


def prix(
    valeur: float,
    unite: str = "kg",
    *,
    jour: date = date(2026, 11, 29),
    a_controler: bool = False,
    source: str = "open_prices",
) -> Prix:
    return Prix(
        valeur=valeur,
        unite=unite,
        source=source,
        date_recente=jour,
        date_mediane=jour,
        reference=None if source == "open_prices" else "relevé test",
        nb_prix=40 if source == "open_prices" else None,
        perimetre="france" if source == "open_prices" else None,
        a_controler=a_controler,
    )


def entree(p: Prix | None, masse_utile_g: float | None = None) -> EntreePrix:
    masse = None if masse_utile_g is None else MasseUtile(grammes=masse_utile_g, source="test")
    return EntreePrix(prix=p, unite_vente=None, masse_utile=masse)


# --- Lecture de prix.json ---


def prix_json_valide() -> dict[str, Any]:
    return {
        "open_prices": {"periode": {"debut": "2025-11-30", "fin": "2026-11-29"}},
        "ingredients": {
            "riz": {
                "prix": {
                    "valeur": 5.2,
                    "unite": "kg",
                    "source": "open_prices",
                    "date_recente": "2026-11-29",
                    "date_mediane": "2026-06-10",
                    "reference": None,
                    "nb_prix": 133,
                    "perimetre": "france",
                    "a_controler": False,
                },
                "unite_vente": {
                    "quantite": 500,
                    "unite": "g",
                    "source": "open_prices",
                    "nb_produits": 12,
                },
                "masse_utile": None,
            },
            "dinde": {
                "prix": {
                    "valeur": 13.9,
                    "unite": "kg",
                    "source": "manuel",
                    "date_recente": "2026-11-28",
                    "date_mediane": "2026-11-28",
                    "reference": "Relevé en magasin",
                    "nb_prix": None,
                    "perimetre": None,
                    "a_controler": False,
                },
                "unite_vente": None,
                "masse_utile": {"grammes": 1000, "source": "test"},
            },
        },
    }


def erreurs_prix(donnees: dict[str, Any]) -> list[str]:
    with pytest.raises(ErreurAnalyse) as info:
        analyser_prix(donnees)
    return info.value.erreurs


def test_prix_json_valide() -> None:
    table = analyser_prix(prix_json_valide())
    riz = table["riz"]
    assert riz.prix is not None
    assert riz.prix.valeur == 5.2
    assert riz.prix.date_recente == date(2026, 11, 29)
    assert riz.prix.date_mediane == date(2026, 6, 10)
    assert table["dinde"].prix is not None
    assert table["dinde"].prix.reference == "Relevé en magasin"
    assert riz.unite_vente is not None and riz.unite_vente.quantite == 500
    assert table["dinde"].prix is not None and table["dinde"].prix.source == "manuel"
    assert table["dinde"].masse_utile == MasseUtile(grammes=1000, source="test")


@pytest.mark.parametrize(
    ("champ", "valeur"),
    [
        ("valeur", 0),
        ("valeur", "5"),
        ("unite", "botte"),
        ("source", "ia"),
        ("date_recente", "29/11/2026"),
        ("date_mediane", None),
        ("reference", "Open Prices"),
        ("nb_prix", 0),
        ("perimetre", "lidl"),
        ("a_controler", "non"),
    ],
)
def test_prix_invalide(champ: str, valeur: object) -> None:
    donnees = prix_json_valide()
    donnees["ingredients"]["riz"]["prix"][champ] = valeur
    assert any(champ in e and "riz" in e for e in erreurs_prix(donnees))


def test_prix_open_prices_exige_nombre_et_perimetre() -> None:
    donnees = prix_json_valide()
    donnees["ingredients"]["riz"]["prix"]["nb_prix"] = None
    donnees["ingredients"]["riz"]["prix"]["perimetre"] = None
    messages = erreurs_prix(donnees)
    assert any("nb_prix" in e for e in messages)
    assert any("perimetre" in e for e in messages)


def test_cle_inconnue() -> None:
    donnees = prix_json_valide()
    donnees["ingredients"]["riz"]["prix"]["promo"] = True
    assert any("promo" in e for e in erreurs_prix(donnees))


def test_unite_de_vente_invalide() -> None:
    donnees = prix_json_valide()
    donnees["ingredients"]["riz"]["unite_vente"]["unite"] = "carton"
    assert any("unite_vente" in e for e in erreurs_prix(donnees))


def test_unite_de_vente_au_poids_sans_quantite() -> None:
    donnees = prix_json_valide()
    donnees["ingredients"]["riz"]["unite_vente"] = {
        "quantite": None,
        "unite": "au_poids",
        "source": "open_prices",
        "nb_produits": None,
    }
    assert analyser_prix(donnees)["riz"].unite_vente is not None


def test_masse_utile_sans_source() -> None:
    donnees = prix_json_valide()
    donnees["ingredients"]["dinde"]["masse_utile"] = {"grammes": 900, "source": ""}
    assert any("masse_utile" in e for e in erreurs_prix(donnees))


def test_plusieurs_erreurs_collectees() -> None:
    donnees = copy.deepcopy(prix_json_valide())
    donnees["ingredients"]["riz"]["prix"]["valeur"] = -1
    donnees["ingredients"]["dinde"]["prix"]["unite"] = "sac"
    assert len(erreurs_prix(donnees)) >= 2


# --- Coût d'une ligne ---


def test_grammes_et_prix_au_kg() -> None:
    resultat = cout_ligne(ligne("riz", 50), ingredient("riz"), entree(prix(5.0)), AUJOURD_HUI)
    assert resultat.cout_eur == pytest.approx(0.25)
    assert resultat.avertissements == ()


def test_pieces_et_prix_a_la_piece() -> None:
    oeuf = ingredient("oeuf", poids_piece_g=50)
    resultat = cout_ligne(
        ligne("oeuf", 3, Unite.PIECE), oeuf, entree(prix(0.3, "piece")), AUJOURD_HUI
    )
    assert resultat.cout_eur == pytest.approx(0.9)


def test_pieces_et_prix_au_kg() -> None:
    tomate = ingredient("tomate", poids_piece_g=120)
    resultat = cout_ligne(ligne("tomate", 1, Unite.PIECE), tomate, entree(prix(5.0)), AUJOURD_HUI)
    assert resultat.cout_eur == pytest.approx(0.6)


def test_grammes_et_prix_a_la_piece_avec_masse_utile() -> None:
    # Avocat à 1,50 la pièce, 100 g de chair par pièce : 50 g coûtent 0,75.
    resultat = cout_ligne(
        ligne("avocat", 50), ingredient("avocat"), entree(prix(1.5, "piece"), 100), AUJOURD_HUI
    )
    assert resultat.cout_eur == pytest.approx(0.75)


def test_grammes_et_prix_a_la_piece_avec_poids_unitaire() -> None:
    courgette = ingredient("courgette", poids_piece_g=200)
    resultat = cout_ligne(
        ligne("courgette", 100), courgette, entree(prix(1.0, "piece")), AUJOURD_HUI
    )
    assert resultat.cout_eur == pytest.approx(0.5)


def test_grammes_et_prix_a_la_piece_sans_masse() -> None:
    resultat = cout_ligne(
        ligne("laitue", 100), ingredient("laitue"), entree(prix(1.2, "piece")), AUJOURD_HUI
    )
    assert resultat.cout_eur is None
    assert resultat.manque == "masse_utile"
    assert resultat.avertissements == ("laitue : masse utile par piece absente, coût non calculé",)


def test_grammes_et_prix_au_litre() -> None:
    # Huile à 9,15 le litre, 915 g par litre : 10 g coûtent 0,10.
    resultat = cout_ligne(
        ligne("huile", 10), ingredient("huile"), entree(prix(9.15, "l"), 915), AUJOURD_HUI
    )
    assert resultat.cout_eur == pytest.approx(0.1)


def test_prix_au_litre_sans_masse_utile() -> None:
    resultat = cout_ligne(
        ligne("huile", 10), ingredient("huile"), entree(prix(9.15, "l")), AUJOURD_HUI
    )
    assert resultat.cout_eur is None
    assert resultat.manque == "masse_utile"


def test_conserve_masse_egouttee() -> None:
    # 4 euros le kg net, 625 g égouttés par kg net : 125 g égouttés coûtent 0,80.
    resultat = cout_ligne(
        ligne("haricots", 125), ingredient("haricots"), entree(prix(4.0), 625), AUJOURD_HUI
    )
    assert resultat.cout_eur == pytest.approx(0.8)


def test_pieces_sans_poids_unitaire_et_prix_au_kg() -> None:
    resultat = cout_ligne(
        ligne("citron", 1, Unite.PIECE), ingredient("citron"), entree(prix(4.0)), AUJOURD_HUI
    )
    assert resultat.cout_eur is None
    assert resultat.manque == "poids_piece"


def test_prix_absent() -> None:
    for e in (None, entree(None)):
        resultat = cout_ligne(ligne("dinde", 100), ingredient("dinde"), e, AUJOURD_HUI)
        assert resultat.cout_eur is None
        assert resultat.manque == "prix_absent"
        assert resultat.avertissements == ("dinde : prix absent, coût non calculé",)


def test_prix_perime_utilise_avec_avertissement() -> None:
    vieux = prix(5.0, jour=date(2025, 11, 29))
    resultat = cout_ligne(ligne("riz", 100), ingredient("riz"), entree(vieux), AUJOURD_HUI)
    assert resultat.cout_eur == pytest.approx(0.5)
    assert resultat.avertissements == (
        "riz : prix périmé, relevé le plus récent du 2025-11-29 (plus de 12 mois)",
    )


def test_prix_de_moins_de_12_mois_non_perime() -> None:
    recent = prix(5.0, jour=date(2025, 11, 30))
    resultat = cout_ligne(ligne("riz", 100), ingredient("riz"), entree(recent), AUJOURD_HUI)
    assert resultat.avertissements == ()


def test_prix_a_controler() -> None:
    resultat = cout_ligne(
        ligne("riz", 100), ingredient("riz"), entree(prix(5.0, a_controler=True)), AUJOURD_HUI
    )
    assert resultat.cout_eur == pytest.approx(0.5)
    assert resultat.avertissements == ("riz : prix Open Prices à contrôler",)


def test_ingredient_qui_ne_s_achete_pas() -> None:
    eau = ingredient("eau", rayon=Rayon.AUCUN)
    resultat = cout_ligne(ligne("eau", 250), eau, None, AUJOURD_HUI)
    assert resultat.cout_eur == 0
    assert resultat.avertissements == ()


# --- Coût d'une recette ---


REFERENTIEL = {
    "riz": ingredient("riz"),
    "oeuf": ingredient("oeuf", poids_piece_g=50),
    "dinde": ingredient("dinde"),
    "eau": ingredient("eau", rayon=Rayon.AUCUN),
}
PRIX = {"riz": entree(prix(5.0)), "oeuf": entree(prix(0.3, "piece")), "dinde": entree(None)}


def recette(*lignes: LigneIngredient, identifiant: str = "test") -> Recette:
    return Recette(
        id=identifiant,
        nom="Test",
        resume="Test.",
        cuisine=Cuisine.FRANCAISE,
        type_plat=TypePlat.BOWL,
        temps_preparation_min=5,
        temps_cuisson_min=0,
        equipement=(),
        ingredients=lignes,
        etapes=(Etape("Cuire."),),
    )


def test_cout_recette_complet() -> None:
    cout = cout_recette(
        recette(ligne("riz", 60), ligne("oeuf", 2, Unite.PIECE), ligne("eau", 200)),
        REFERENTIEL,
        PRIX,
        AUJOURD_HUI,
    )
    assert cout.cout_portion_eur == pytest.approx(0.9)
    assert cout.complet is True
    assert cout.par_ingredient == {
        "riz": pytest.approx(0.3),
        "oeuf": pytest.approx(0.6),
        "eau": 0,
    }


def test_cout_recette_incomplet() -> None:
    cout = cout_recette(
        recette(ligne("riz", 60), ligne("dinde", 120)), REFERENTIEL, PRIX, AUJOURD_HUI
    )
    assert cout.complet is False
    assert cout.cout_portion_eur == pytest.approx(0.3)
    assert cout.par_ingredient["dinde"] is None
    assert cout.avertissements == ("dinde : prix absent, coût non calculé",)


# --- Synthèse pour le rapport ---


def test_problemes_prix_par_ingredient() -> None:
    recettes = [
        recette(ligne("riz", 60), ligne("dinde", 120), identifiant="b"),
        recette(ligne("dinde", 100), identifiant="a"),
    ]
    prix_ = {
        "riz": EntreePrix(
            prix=prix(5.0, jour=date(2025, 1, 1), a_controler=True),
            unite_vente=None,
            masse_utile=None,
        ),
        "dinde": entree(None),
    }
    synthese = problemes_prix(recettes, REFERENTIEL, prix_, AUJOURD_HUI)
    assert synthese["prix_absents"] == [{"ingredient": "dinde", "recettes": ["a", "b"]}]
    assert synthese["prix_perimes"] == [{"ingredient": "riz", "recettes": ["b"]}]
    assert synthese["prix_a_controler"] == [{"ingredient": "riz", "recettes": ["b"]}]
    assert synthese["unites_vente_manquantes"] == [
        {"ingredient": "dinde", "recettes": ["a", "b"]},
        {"ingredient": "riz", "recettes": ["b"]},
    ]
    assert synthese["conversions_manquantes"] == []
    assert synthese["prix_hors_fourchette"] == []


def test_prix_manuel_exige_une_reference() -> None:
    donnees = prix_json_valide()
    donnees["ingredients"]["dinde"]["prix"]["reference"] = None
    assert any("reference" in e and "dinde" in e for e in erreurs_prix(donnees))


def test_date_mediane_apres_la_plus_recente() -> None:
    donnees = prix_json_valide()
    donnees["ingredients"]["riz"]["prix"]["date_mediane"] = "2026-12-01"
    assert any("date_mediane" in e for e in erreurs_prix(donnees))


# --- Prix au kg et fourchette plausible ---


@pytest.mark.parametrize(
    ("ing", "e", "attendu"),
    [
        (ingredient("riz"), entree(prix(5.0)), 5.0),
        (ingredient("haricots"), entree(prix(4.0), 625), 6.4),  # par kg égoutté
        (ingredient("huile"), entree(prix(9.15, "l"), 915), 10.0),
        (ingredient("huile"), entree(prix(9.15, "l")), None),
        (ingredient("avocat"), entree(prix(1.5, "piece"), 100), 15.0),
        (ingredient("oeuf", poids_piece_g=50), entree(prix(0.3, "piece")), 6.0),
        (ingredient("laitue"), entree(prix(1.2, "piece")), None),
        (ingredient("riz"), entree(None), None),
    ],
)
def test_prix_au_kg(ing: Ingredient, e: EntreePrix, attendu: float | None) -> None:
    resultat = prix_kg(ing, e)
    if attendu is None:
        assert resultat is None
    else:
        assert resultat == pytest.approx(attendu)


def test_prix_hors_fourchette_signale() -> None:
    referentiel = {
        "riz": ingredient("riz", fourchette=(1.5, 6.0)),
        "dinde": ingredient("dinde", fourchette=(8.0, 20.0)),
        "sel": ingredient("sel"),
    }
    prix_ = {
        "riz": entree(prix(6.45)),
        "dinde": entree(prix(13.0)),
        "sel": entree(prix(500.0)),
    }
    recettes = [recette(ligne("riz", 60), ligne("dinde", 100), ligne("sel", 1), identifiant="r")]
    synthese = problemes_prix(recettes, referentiel, prix_, AUJOURD_HUI)
    assert synthese["prix_hors_fourchette"] == [
        {"ingredient": "riz", "prix_kg": 6.45, "fourchette": [1.5, 6.0], "recettes": ["r"]}
    ]
