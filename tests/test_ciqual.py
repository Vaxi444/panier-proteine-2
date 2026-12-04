"""Tests du lecteur de la table Ciqual (format xlsx, en-têtes français).

Les aliments et valeurs ci-dessous sont FICTIFS, seuls les en-têtes de
colonnes reprennent ceux de la table Ciqual 2020 en français.
"""

import json
import zipfile
from collections.abc import Sequence
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

from pipeline.ciqual import (
    COLONNE_EAU,
    COLONNES,
    ErreurCiqual,
    analyser_valeur,
    compter_absences,
    construire_table,
    energie_reglement_ue,
    lire_premiere_feuille,
    main,
)
from pipeline.fichiers import charger_table_ciqual

ENTETES = [
    "alim_code",
    "alim_nom_fr",
    *COLONNES.values(),
    "Polyols totaux (g/100 g)",
    "Alcool (g/100 g)",
    "Acides organiques (g/100 g)",
    COLONNE_EAU,
]


def ligne(code: str, nom: str, **valeurs: str | None) -> dict[str, str | None]:
    """Ligne complète par défaut ; `valeurs` remplace des colonnes par nom de champ."""
    base: dict[str, str | None] = {
        "energie_kj": "500",
        "energie_kcal": "120",
        "proteines_g": "20",
        "glucides_g": "1,5",
        "sucres_g": "0,5",
        "lipides_g": "3",
        "ag_satures_g": "1",
        "fibres_g": "0",
        "sel_g": "0,2",
        "eau_g": "70",
    }
    base.update(valeurs)
    resultat: dict[str, str | None] = {"alim_code": code, "alim_nom_fr": nom}
    colonnes = {**COLONNES, "eau_g": COLONNE_EAU}
    resultat.update({colonnes[champ]: valeur for champ, valeur in base.items()})
    return resultat


# --- Valeurs ---


@pytest.mark.parametrize(
    ("texte", "attendu"),
    [
        ("12,5", 12.5),
        ("0", 0.0),
        ("45.4", 45.4),
        (" 3 ", 3.0),
        ("traces", 0.0),
        ("< 0,5", 0.5),
        ("<0,5", 0.5),
        ("-", None),
        ("", None),
        (None, None),
    ],
)
def test_analyser_valeur(texte: str | None, attendu: float | None) -> None:
    assert analyser_valeur(texte) == attendu


@pytest.mark.parametrize("texte", ["abc", "1,2,3", "> 5"])
def test_valeur_illisible(texte: str) -> None:
    with pytest.raises(ValueError, match="illisible"):
        analyser_valeur(texte)


# --- Énergie (annexe XIV du règlement UE 1169/2011) ---


def test_energie_reglement_ue() -> None:
    # 10 g protéines, 20 g glucides, 5 g lipides, 3 g fibres
    kj, kcal = energie_reglement_ue(10, 20, 5, 3)
    assert kj == pytest.approx(17 * 10 + 17 * 20 + 37 * 5 + 8 * 3)
    assert kcal == pytest.approx(4 * 10 + 4 * 20 + 9 * 5 + 2 * 3)


def test_energie_avec_polyols_alcool_acides_organiques() -> None:
    kj, kcal = energie_reglement_ue(0, 0, 0, 0, polyols=10, alcool=1, acides_organiques=2)
    assert kj == pytest.approx(10 * 10 + 29 * 1 + 13 * 2)
    assert kcal == pytest.approx(2.4 * 10 + 7 * 1 + 3 * 2)


# --- Construction de la table ---


def test_aliment_complet() -> None:
    table = construire_table([ligne("36018", "Chicken, fillet, raw")])
    aliment = table[36018]
    assert aliment.nom == "Chicken, fillet, raw"
    assert aliment.pour_100g["energie_kj"] == 500
    assert aliment.pour_100g["glucides_g"] == 1.5
    assert aliment.pour_100g["sel_g"] == 0.2
    assert aliment.energie_calculee is False


def test_energie_absente_calculee_depuis_les_macronutriments() -> None:
    table = construire_table(
        [ligne("20585", "Lentil, dried", energie_kj="-", energie_kcal="-", fibres_g="16")]
    )
    aliment = table[20585]
    assert aliment.energie_calculee is True
    assert aliment.pour_100g["energie_kj"] == pytest.approx(17 * 20 + 17 * 1.5 + 37 * 3 + 8 * 16)
    assert aliment.pour_100g["energie_kcal"] == pytest.approx(4 * 20 + 4 * 1.5 + 9 * 3 + 2 * 16)


def test_energie_calculee_arrondie_au_dixieme() -> None:
    table = construire_table(
        [ligne("3", "Food", energie_kj="-", energie_kcal="-", proteines_g="0,1", lipides_g="0,03")]
    )
    kj = table[3].pour_100g["energie_kj"]
    assert kj is not None
    assert kj == round(kj, 1)


def test_energie_absente_non_calculable_reste_absente() -> None:
    table = construire_table(
        [ligne("20835", "Tomato, raw", energie_kj="-", energie_kcal="-", fibres_g="-")]
    )
    assert table[20835].pour_100g["energie_kj"] is None
    assert table[20835].energie_calculee is False


def test_energie_presente_jamais_recalculee() -> None:
    table = construire_table([ligne("1", "Food", energie_kj="999")])
    assert table[1].pour_100g["energie_kj"] == 999


def test_polyols_utilises_dans_le_calcul() -> None:
    donnees = ligne("2", "Food", energie_kj="-", energie_kcal="-")
    donnees["Polyols totaux (g/100 g)"] = "10"
    table = construire_table([donnees])
    assert table[2].pour_100g["energie_kj"] == pytest.approx(17 * 20 + 17 * 1.5 + 37 * 3 + 100)


def test_doublon_sans_conflit_fusionne() -> None:
    # Cas réel de Ciqual 2020 : un même aliment réparti sur deux lignes.
    premiere = ligne("9621", "Wheat bran", energie_kj=None, energie_kcal=None)
    seconde: dict[str, str | None] = {
        "alim_code": "9621",
        "alim_nom_fr": "Wheat bran",
        COLONNES["energie_kj"]: "1160",
        COLONNES["energie_kcal"]: "280",
    }
    table = construire_table([premiere, seconde])
    assert table[9621].pour_100g["energie_kj"] == 1160
    assert table[9621].pour_100g["proteines_g"] == 20
    assert table[9621].energie_calculee is False


def test_doublon_divergent_sur_une_colonne_inutilisee_fusionne() -> None:
    # Cas réel (9621) : les deux lignes diffèrent par un nom de sous-groupe.
    premiere = ligne("9621", "Wheat bran")
    premiere["alim_ssgrp_nom_fr"] = "cereal products"
    seconde = ligne("9621", "Wheat bran")
    seconde["alim_ssgrp_nom_fr"] = "-"
    table = construire_table([premiere, seconde])
    assert table[9621].pour_100g["proteines_g"] == 20


def test_doublon_en_conflit_rejete() -> None:
    with pytest.raises(ErreurCiqual, match="9621"):
        construire_table(
            [ligne("9621", "Wheat bran"), ligne("9621", "Wheat bran", proteines_g="15")]
        )


def test_en_tete_manquant() -> None:
    donnees = ligne("1", "Food")
    del donnees[COLONNES["sel_g"]]
    with pytest.raises(ErreurCiqual, match="Sel chlorure"):
        construire_table([donnees])


def test_en_tetes_format_2025_reconnus() -> None:
    """Ciqual 2025 coupe ses en-têtes par des retours à la ligne, qui remplacent
    aussi les "/" ("Sel\\nchlorure\\nde\\nsodium\\n(g\\n100 g)")."""
    donnees = ligne("1", "Food", sel_g="0,7", eau_g="65")
    format_2025 = {
        cle.replace("/", "\n").replace(" ", "\n"): valeur for cle, valeur in donnees.items()
    }
    table = construire_table([format_2025])
    assert table[1].pour_100g["sel_g"] == 0.7
    assert table[1].eau_g == 65.0


def test_en_tete_proche_mais_different_non_reconnu() -> None:
    donnees = ligne("1", "Food")
    donnees["Sel (g/100 g)"] = donnees.pop(COLONNES["sel_g"])
    with pytest.raises(ErreurCiqual, match="Sel chlorure"):
        construire_table([donnees])


def test_code_non_numerique() -> None:
    with pytest.raises(ErreurCiqual, match="abc"):
        construire_table([ligne("abc", "Food")])


def test_valeur_illisible_signalee_avec_code_et_colonne() -> None:
    with pytest.raises(ErreurCiqual, match=r"36018.*sel_g"):
        construire_table([ligne("36018", "Chicken", sel_g="beaucoup")])


def test_teneur_en_eau_lue() -> None:
    table = construire_table([ligne("1", "A", eau_g="12,4"), ligne("2", "B", eau_g="-")])
    assert table[1].eau_g == 12.4
    assert table[2].eau_g is None


def test_espaces_du_nom_normalises() -> None:
    # Deux noms de Ciqual 2020 contiennent une espace insécable.
    table = construire_table([ligne("1", f" Riz,{chr(0xA0)}cru  ")])
    assert table[1].nom == "Riz, cru"


def test_compter_absences() -> None:
    table = construire_table(
        [
            ligne("1", "A", sucres_g="-"),
            ligne("2", "B", sucres_g="-", fibres_g="-"),
            ligne("3", "C"),
        ]
    )
    absences = compter_absences(table)
    assert absences["sucres_g"] == 2
    assert absences["fibres_g"] == 1
    assert absences["sel_g"] == 0


# --- Lecture xlsx ---


def _colonne(rang: int) -> str:
    lettres = ""
    rang += 1
    while rang:
        rang, reste = divmod(rang - 1, 26)
        lettres = chr(65 + reste) + lettres
    return lettres


def ecrire_xlsx(chemin: Path, lignes: Sequence[Sequence[str | float | None]]) -> None:
    """xlsx minimal : chaînes partagées, une cellule numérique possible, cellules vides omises."""
    partagees: list[str] = []
    xml_lignes = []
    for r, valeurs in enumerate(lignes, start=1):
        cellules = []
        for c, valeur in enumerate(valeurs):
            ref = f"{_colonne(c)}{r}"
            if valeur is None:
                continue
            if isinstance(valeur, float):
                cellules.append(f'<c r="{ref}"><v>{valeur}</v></c>')
            else:
                partagees.append(valeur)
                cellules.append(f'<c r="{ref}" t="s"><v>{len(partagees) - 1}</v></c>')
        xml_lignes.append(f'<row r="{r}">{"".join(cellules)}</row>')
    main_ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with zipfile.ZipFile(chemin, "w") as archive:
        archive.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{main_ns}" xmlns:r="{rel_ns}"><sheets>'
            '<sheet name="compo" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'<Relationship Id="rId1" Type="{rel_ns}/worksheet" '
            'Target="worksheets/sheet1.xml"/></Relationships>',
        )
        archive.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="{main_ns}">'
            + "".join(f"<si><t>{escape(s)}</t></si>" for s in partagees)
            + "</sst>",
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{main_ns}"><sheetData>{"".join(xml_lignes)}</sheetData></worksheet>',
        )


def test_lire_premiere_feuille(tmp_path: Path) -> None:
    chemin = tmp_path / "table.xlsx"
    ecrire_xlsx(
        chemin,
        [
            ["alim_code", "alim_nom_fr", "Protéines, N x facteur de Jones (g/100 g)"],
            ["36018", "Chicken & co", 23.5],
        ],
    )
    assert lire_premiere_feuille(chemin) == [
        {
            "alim_code": "36018",
            "alim_nom_fr": "Chicken & co",
            "Protéines, N x facteur de Jones (g/100 g)": "23.5",
        }
    ]


def test_lire_premiere_feuille_cellule_vide(tmp_path: Path) -> None:
    chemin = tmp_path / "table.xlsx"
    ecrire_xlsx(
        chemin,
        [["alim_code", "alim_nom_fr", "Sel chlorure de sodium (g/100 g)"], ["1", None, "0,2"]],
    )
    [donnees] = lire_premiere_feuille(chemin)
    assert donnees.get("alim_nom_fr") is None
    assert donnees["Sel chlorure de sodium (g/100 g)"] == "0,2"


# --- Ligne de commande : xlsx -> data/generees/ciqual.json ---


def test_conversion_complete(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    xlsx = tmp_path / "ciqual.xlsx"
    lignes = [
        ligne("36018", "Chicken, fillet, raw"),
        ligne("20585", "Lentil, dried", energie_kj="-", energie_kcal="-", fibres_g="16"),
    ]
    ecrire_xlsx(xlsx, [ENTETES, *[[donnees.get(e) for e in ENTETES] for donnees in lignes]])

    assert main([str(xlsx), "--racine", str(tmp_path)]) == 0

    sortie = tmp_path / "data" / "generees" / "ciqual.json"
    table = charger_table_ciqual(sortie)
    assert table[36018].pour_100g["proteines_g"] == 20
    assert table[20585].energie_calculee is True
    assert table[36018].eau_g == 70
    contenu = json.loads(sortie.read_text(encoding="utf-8"))
    assert contenu["source"] == "ciqual.xlsx"
    # Une ligne par aliment : fichier compact et diffs lisibles.
    texte = sortie.read_text(encoding="utf-8")
    lignes_aliments = [texte_ligne for texte_ligne in texte.splitlines() if '"nom"' in texte_ligne]
    assert len(lignes_aliments) == 2
    assert all('"valeurs"' in t and '"eau_g"' in t for t in lignes_aliments)
    assert sortie.read_bytes().endswith(b"}\n")
    assert "2 aliments" in capsys.readouterr().out


def test_conversion_fichier_absent(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(tmp_path / "absent.xlsx"), "--racine", str(tmp_path)]) == 2
    assert "absent.xlsx" in capsys.readouterr().err


def test_conversion_ancien_format_xls(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # Fichier .xls (format binaire OLE2) renommé en .xlsx.
    xls = tmp_path / "ciqual.xlsx"
    xls.write_bytes(bytes.fromhex("d0cf11e0a1b11ae1") + bytes(100))
    assert main([str(xls), "--racine", str(tmp_path)]) == 2
    assert ".xls" in capsys.readouterr().err
