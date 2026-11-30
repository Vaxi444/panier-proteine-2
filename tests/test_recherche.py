"""Tests de la recherche d'aliments dans la table Ciqual (noms fictifs)."""

import json
from pathlib import Path

import pytest

from pipeline.modeles import CHAMPS_NUTRIMENTS, AlimentCiqual
from pipeline.recherche import chercher, main


def aliment(nom: str) -> AlimentCiqual:
    return AlimentCiqual(nom=nom, pour_100g=dict.fromkeys(CHAMPS_NUTRIMENTS, 1.0))


TABLE = {
    36018: aliment("Poulet, filet, sans peau, cru"),
    36005: aliment("Poulet, cuisse, viande et peau, crue"),
    20532: aliment("Pois chiche, appertisé, égoutté"),
    9100: aliment("Pâtes sèches, au blé complet, crues"),
}


def test_recherche_par_mot() -> None:
    assert chercher(TABLE, "poulet") == [
        (36005, "Poulet, cuisse, viande et peau, crue"),
        (36018, "Poulet, filet, sans peau, cru"),
    ]


def test_tous_les_mots_doivent_figurer() -> None:
    assert chercher(TABLE, "poulet filet") == [(36018, "Poulet, filet, sans peau, cru")]


def test_insensible_aux_accents_et_a_la_casse() -> None:
    assert chercher(TABLE, "PATES ble") == [(9100, "Pâtes sèches, au blé complet, crues")]
    assert chercher(TABLE, "appertise") == [(20532, "Pois chiche, appertisé, égoutté")]


def test_recherche_par_code() -> None:
    assert chercher(TABLE, "20532") == [(20532, "Pois chiche, appertisé, égoutté")]


def test_aucun_resultat() -> None:
    assert chercher(TABLE, "licorne") == []


def test_requete_vide() -> None:
    assert chercher(TABLE, "  ") == []


def test_ligne_de_commande(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    chemin = tmp_path / "data" / "generees" / "ciqual.json"
    chemin.parent.mkdir(parents=True)
    aliments = {
        str(code): {"nom": a.nom, "pour_100g": dict(a.pour_100g)} for code, a in TABLE.items()
    }
    chemin.write_text(json.dumps({"version": "fictive", "aliments": aliments}), encoding="utf-8")

    assert main(["poulet", "filet", "--racine", str(tmp_path)]) == 0
    assert capsys.readouterr().out == "36018  Poulet, filet, sans peau, cru\n"

    assert main(["licorne", "--racine", str(tmp_path)]) == 1


def test_ligne_de_commande_sans_table(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["poulet", "--racine", str(tmp_path)]) == 2
    assert "ciqual.json" in capsys.readouterr().err
