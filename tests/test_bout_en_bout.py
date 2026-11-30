"""Test de bout en bout de `python -m pipeline` sur un répertoire temporaire.

Valeurs nutritionnelles FICTIVES (pas issues de Ciqual).
"""

import json
from pathlib import Path
from typing import Any

import pytest

from pipeline.__main__ import main
from pipeline.ciqual import table_en_json
from pipeline.modeles import AlimentCiqual


def ecrire(chemin: Path, contenu: Any) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(contenu, ensure_ascii=False), encoding="utf-8")


def ingredient(identifiant: str, code: int | None, **autres: Any) -> dict[str, Any]:
    return {
        "id": identifiant,
        "nom": identifiant.capitalize(),
        "code_ciqual": code,
        "nova": 1,
        "exception_nova4": None,
        "rayon": "boucherie",
        "fruit_legume_legumineuse": False,
        "viande_rouge": False,
        "quantite_min_g": 5,
        "quantite_max_g": 300,
        "poids_piece_g": None,
        "rendement_cuisson": 1,
        "source_rendement": None,
        "approximation": None,
        "absences_a_zero": {},
        **autres,
    }


def recette(identifiant: str, *lignes: tuple[str, float, str]) -> dict[str, Any]:
    return {
        "version_schema": 1,
        "id": identifiant,
        "nom": "Plat test",
        "resume": "Plat de test.",
        "cuisine": "francaise",
        "type_plat": "poelee",
        "temps_preparation_min": 10,
        "temps_cuisson_min": 15,
        "equipement": ["plaques"],
        "ingredients": [
            {"ingredient": i, "quantite": q, "unite": u, "preparation": None} for i, q, u in lignes
        ],
        "etapes": ["Cuire."],
    }


def aliment(nom: str, energie_kj: float, proteines_g: float, fibres_g: float) -> AlimentCiqual:
    return AlimentCiqual(
        nom=nom,
        pour_100g={
            "energie_kj": energie_kj,
            "energie_kcal": None,
            "proteines_g": proteines_g,
            "glucides_g": None,
            "sucres_g": 1.0,
            "lipides_g": None,
            "ag_satures_g": 0.5,
            "fibres_g": fibres_g,
            "sel_g": 0.1,
        },
    )


@pytest.fixture
def racine(tmp_path: Path) -> Path:
    ecrire(
        tmp_path / "data" / "ingredients.json",
        [
            ingredient("poulet", 1),
            ingredient("courgette", 2, rayon="fruits_legumes", fruit_legume_legumineuse=True),
            ingredient("oeuf", 1, rayon="cremerie", poids_piece_g=50),
            ingredient("quinoa", None, rayon="epicerie"),
        ],
    )
    ecrire(
        tmp_path / "data" / "generees" / "ciqual.json",
        table_en_json(
            {1: aliment("Volaille fictive", 500, 23, 0), 2: aliment("Légume fictif", 80, 1, 2)},
            source="fictive",
        ),
    )
    recettes = tmp_path / "data" / "recettes"
    ecrire(
        recettes / "poulet_courgette.json",
        recette(
            "poulet_courgette", ("poulet", 150, "g"), ("courgette", 200, "g"), ("oeuf", 1, "piece")
        ),
    )
    ecrire(recettes / "courgette_seule.json", recette("courgette_seule", ("courgette", 250, "g")))
    ecrire(recettes / "tempeh_saute.json", recette("tempeh_saute", ("tempeh", 120, "g")))
    ecrire(recettes / "mauvais_nom.json", recette("autre_id", ("poulet", 150, "g")))
    (recettes / "casse.json").write_text("{ pas du json", encoding="utf-8")
    return tmp_path


def lire(chemin: Path) -> Any:
    return json.loads(chemin.read_text(encoding="utf-8"))


def test_pipeline_complet(racine: Path) -> None:
    code_retour = main(["--racine", str(racine)])
    assert code_retour == 1  # des recettes sont rejetées

    recettes = lire(racine / "data" / "generees" / "recettes.json")
    assert [r["id"] for r in recettes] == ["poulet_courgette"]
    [plat] = recettes
    assert plat["nutriscore"]["lettre"] == "A"
    assert plat["nutrition_par_portion"]["proteines_g"] == pytest.approx(
        round(150 * 0.23 + 200 * 0.01 + 50 * 0.23, 1)
    )
    assert plat["ingredients"][2]["unite"] == "piece"

    rapport = lire(racine / "data" / "generees" / "rapport.json")
    assert rapport["resume"] == {"validees": 1, "rejetees": 4}
    assert rapport["ingredients_a_ajouter"] == [
        {"ingredient": "tempeh", "recettes": ["tempeh_saute"]}
    ]
    motifs = {rejet["id"]: rejet["motifs"] for rejet in rapport["rejets"]}
    assert set(motifs) == {"casse", "courgette_seule", "mauvais_nom", "tempeh_saute"}
    assert any("JSON" in m for m in motifs["casse"])
    assert any("autre_id" in m for m in motifs["mauvais_nom"])
    assert any("protéines" in m for m in motifs["courgette_seule"])


def test_sortie_deterministe_et_lisible(racine: Path) -> None:
    main(["--racine", str(racine)])
    premiere = (racine / "data" / "generees" / "recettes.json").read_bytes()
    main(["--racine", str(racine)])
    assert (racine / "data" / "generees" / "recettes.json").read_bytes() == premiere
    texte = premiere.decode("utf-8")
    assert "Légume" not in texte  # le nom Ciqual n'est pas exporté
    assert "\\u" not in texte  # accents écrits tels quels
    assert texte.endswith("\n")


def test_toutes_recettes_valides_code_retour_0(racine: Path) -> None:
    recettes = racine / "data" / "recettes"
    for nom in ["courgette_seule", "tempeh_saute", "mauvais_nom", "casse"]:
        (recettes / f"{nom}.json").unlink()
    assert main(["--racine", str(racine)]) == 0


def test_referentiel_invalide_bloque_tout(racine: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ecrire(racine / "data" / "ingredients.json", [ingredient("poulet", 1, nova=7)])
    assert main(["--racine", str(racine)]) == 2
    assert "nova" in capsys.readouterr().err


def test_referentiel_id_en_double(racine: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ecrire(racine / "data" / "ingredients.json", [ingredient("poulet", 1), ingredient("poulet", 2)])
    assert main(["--racine", str(racine)]) == 2
    assert "poulet" in capsys.readouterr().err


def test_table_ciqual_absente(racine: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (racine / "data" / "generees" / "ciqual.json").unlink()
    assert main(["--racine", str(racine)]) == 2
    assert "ciqual.json" in capsys.readouterr().err


def test_ingredient_non_relie_dans_le_rapport(racine: Path) -> None:
    ecrire(
        racine / "data" / "recettes" / "bowl_quinoa.json",
        recette("bowl_quinoa", ("poulet", 150, "g"), ("quinoa", 60, "g")),
    )
    assert main(["--racine", str(racine)]) == 1
    rapport = lire(racine / "data" / "generees" / "rapport.json")
    assert rapport["ingredients_a_relier"] == [
        {"ingredient": "quinoa", "recettes": ["bowl_quinoa"]}
    ]
