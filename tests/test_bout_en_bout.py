"""Test de bout en bout de `python -m pipeline` sur un répertoire temporaire.

Valeurs nutritionnelles FICTIVES (pas issues de Ciqual).
"""

import json
from pathlib import Path
from typing import Any

import pytest

from pipeline.__main__ import main
from pipeline.ciqual import table_en_json
from pipeline.controle import reference_depuis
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
        "nom_piece": None,
        "source_poids_piece": None,
        "code_ciqual_cuit": None,
        "approximation": None,
        "absences_a_zero": {},
        "prix_kg_plausible": None,
        "regimes": [],
        "allergenes": [],
        "justification_etiquettes": None,
        "placard": False,
        **autres,
    }


def recette(identifiant: str, *lignes: tuple[str, float, str]) -> dict[str, Any]:
    return {
        "version_schema": 2,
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
        "etapes": [{"texte": f"Étape {rang}.", "duree_min": 1} for rang in range(6)],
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


def prix(valeur: float, unite: str) -> dict[str, Any]:
    return {
        "valeur": valeur,
        "unite": unite,
        "source": "manuel",
        "date_recente": "2026-11-01",
        "date_mediane": "2026-11-01",
        "reference": "Relevé fictif",
        "nb_prix": None,
        "perimetre": None,
        "a_controler": False,
    }


# Prix FICTIFS ; la courgette n'a pas de prix.
PRIX: dict[str, Any] = {
    "open_prices": None,
    "ingredients": {
        "poulet": {"prix": prix(12.0, "kg"), "unite_vente": None, "masse_utile": None},
        "oeuf": {"prix": prix(0.3, "piece"), "unite_vente": None, "masse_utile": None},
    },
}


@pytest.fixture
def racine(tmp_path: Path) -> Path:
    ecrire(
        tmp_path / "data" / "ingredients.json",
        [
            ingredient("poulet", 1, regimes=["volaille"]),
            ingredient("courgette", 2, rayon="fruits_legumes", fruit_legume_legumineuse=True),
            ingredient(
                "oeuf",
                1,
                rayon="cremerie",
                poids_piece_g=50,
                nom_piece={"singulier": "oeuf", "pluriel": "oeufs"},
                source_poids_piece="USDA 171287, 1 large",
                regimes=["oeuf"],
                allergenes=["oeufs"],
                justification_etiquettes="oeuf seul",
            ),
            ingredient("quinoa", None, rayon="epicerie", justification_etiquettes="quinoa seul"),
        ],
    )
    ecrire(
        tmp_path / "data" / "generees" / "ciqual.json",
        table_en_json(
            {1: aliment("Volaille fictive", 500, 23, 0), 2: aliment("Légume fictif", 80, 1, 2)},
            source="fictive",
        ),
    )
    ecrire(tmp_path / "data" / "prix.json", PRIX)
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
    code_retour = main(["--racine", str(racine), "--date", "2026-11-30"])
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

    # Coût : poulet 150 g a 12 euros/kg + 1 oeuf a 0,30 ; courgette sans prix.
    assert plat["cout_portion"] == {
        "eur": 2.1,
        "complet": False,
        "ingredients_sans_cout": ["courgette"],
    }
    assert rapport["prix"]["prix_absents"] == [
        {"ingredient": "courgette", "recettes": ["poulet_courgette"]}
    ]

    # Budget : coût incomplet (courgette sans prix), hors statistiques ; le poulet
    # apporte 34,5 g des 48 g de protéines, l'oeuf 11,5 g (24 %, sous le seuil).
    budget = rapport["budget"]
    assert budget["recettes_comptees"] == 0
    assert budget["couts_incomplets"] == ["poulet_courgette"]
    assert budget["recettes"] == [
        {
            "id": "poulet_courgette",
            "cout_eur": 2.1,
            "sources_proteines": [
                {"ingredient": "poulet", "part_proteines": 0.72, "cout_eur": 1.8}
            ],
            "part_cout_sources": 0.86,
        }
    ]

    # Variété : la recette validée a le poulet (étiqueté volaille) pour source principale.
    variete = rapport["variete"]
    assert variete["recettes_comptees"] == 1
    assert variete["par_source"]["poulet"] == 1
    assert variete["sources_hors_liste"] == ["poulet"]
    assert variete["vegetariennes"]["nombre"] == 0
    assert variete["recettes_15_min"] == []


def test_recettes_copiees_pour_l_appli(racine: Path) -> None:
    main(["--racine", str(racine)])
    generees = racine / "data" / "generees" / "recettes.json"
    assert (racine / "app" / "data" / "recettes.json").read_bytes() == generees.read_bytes()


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


def test_prix_perime_signale_selon_la_date(racine: Path) -> None:
    main(["--racine", str(racine), "--date", "2027-12-01"])
    rapport = lire(racine / "data" / "generees" / "rapport.json")
    assert {p["ingredient"] for p in rapport["prix"]["prix_perimes"]} == {"poulet", "oeuf"}


def test_prix_absent_ne_rejette_pas(racine: Path) -> None:
    ecrire(racine / "data" / "prix.json", {"open_prices": None, "ingredients": {}})
    main(["--racine", str(racine), "--date", "2026-11-30"])
    recettes = lire(racine / "data" / "generees" / "recettes.json")
    assert [r["id"] for r in recettes] == ["poulet_courgette"]
    assert recettes[0]["cout_portion"]["complet"] is False


def test_fichier_prix_absent_bloque(racine: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (racine / "data" / "prix.json").unlink()
    assert main(["--racine", str(racine)]) == 2
    assert "prix.json" in capsys.readouterr().err


def test_prix_d_un_ingredient_inconnu(racine: Path, capsys: pytest.CaptureFixture[str]) -> None:
    contenu = {"open_prices": None, "ingredients": {"tofu": PRIX["ingredients"]["poulet"]}}
    ecrire(racine / "data" / "prix.json", contenu)
    assert main(["--racine", str(racine)]) == 2
    assert "tofu" in capsys.readouterr().err


def test_controle_etapes_absent_sans_reference(racine: Path) -> None:
    main(["--racine", str(racine)])
    assert lire(racine / "data" / "generees" / "rapport.json")["controle_etapes"] is None


def test_controle_etapes_contre_la_reference(racine: Path) -> None:
    main(["--racine", str(racine)])
    recettes = lire(racine / "data" / "generees" / "recettes.json")
    ecrire(
        racine / "data" / "reference" / "avant_etapes.json",
        reference_depuis(recettes, "génération précédente"),
    )
    # Seules les étapes changent : ingrédients et nutriments identiques.
    chemin = racine / "data" / "recettes" / "poulet_courgette.json"
    plat = lire(chemin)
    plat["etapes"][0]["texte"] = "Couper le poulet en dés."
    plat["astuce"] = "Saisir à feu vif."
    ecrire(chemin, plat)
    main(["--racine", str(racine)])
    controle = lire(racine / "data" / "generees" / "rapport.json")["controle_etapes"]
    assert controle["source"] == "génération précédente"
    assert controle["recettes_comparees"] == 1
    assert controle["identiques"] is True

    # Une quantité modifiée est signalée.
    plat["ingredients"][0]["quantite"] = 160
    ecrire(chemin, plat)
    main(["--racine", str(racine)])
    controle = lire(racine / "data" / "generees" / "rapport.json")["controle_etapes"]
    assert controle["ingredients_modifies"] == ["poulet_courgette"]
    assert controle["nutriments_modifies"] == ["poulet_courgette"]
    assert controle["identiques"] is False
