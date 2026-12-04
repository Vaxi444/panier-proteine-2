"""Lecture de la table Ciqual (xlsx, en-têtes français) et conversion en
data/generees/ciqual.json.

Usage : python -m pipeline.ciqual "data/brutes/Table Ciqual 2025_FR_2025_11_03.xlsx"

Règles (journal des décisions, SPEC section 12) :
- "traces" vaut 0, "< x" vaut x, "-" ou cellule vide : valeur absente (None) ;
- énergie absente : calculée depuis les macronutriments avec les coefficients de
  l'annexe XIV du règlement (UE) 1169/2011, et signalée (`energie_calculee`) ;
- un même code sur plusieurs lignes est fusionné si les valeurs ne se contredisent pas.
"""

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from pipeline.modeles import CHAMPS_NUTRIMENTS, AlimentCiqual

COLONNE_CODE = "alim_code"
COLONNE_NOM = "alim_nom_fr"
COLONNES: dict[str, str] = {
    "energie_kj": "Energie, Règlement UE N° 1169/2011 (kJ/100 g)",
    "energie_kcal": "Energie, Règlement UE N° 1169/2011 (kcal/100 g)",
    "proteines_g": "Protéines, N x facteur de Jones (g/100 g)",
    "glucides_g": "Glucides (g/100 g)",
    "sucres_g": "Sucres (g/100 g)",
    "lipides_g": "Lipides (g/100 g)",
    "ag_satures_g": "AG saturés (g/100 g)",
    "fibres_g": "Fibres alimentaires (g/100 g)",
    "sel_g": "Sel chlorure de sodium (g/100 g)",
}
# Teneur en eau : pas un nutriment, sert au rendement de cuisson (matière sèche cru/cuit).
COLONNE_EAU = "Eau (g/100 g)"
# Colonnes facultatives, utilisées seulement pour recalculer l'énergie.
COLONNES_ENERGIE = {
    "polyols": "Polyols totaux (g/100 g)",
    "alcool": "Alcool (g/100 g)",
    "acides_organiques": "Acides organiques (g/100 g)",
}
COLONNES_UTILES = (
    COLONNE_NOM,
    *COLONNES.values(),
    COLONNE_EAU,
    *COLONNES_ENERGIE.values(),
)
# Signature d'un fichier .xls (format binaire OLE2), illisible ici.
SIGNATURE_XLS = bytes.fromhex("d0cf11e0a1b11ae1")

# Annexe XIV du règlement (UE) 1169/2011 : (kJ/g, kcal/g).
COEFFICIENTS_ENERGIE = {
    "proteines": (17, 4),
    "glucides": (17, 4),
    "lipides": (37, 9),
    "fibres": (8, 2),
    "polyols": (10, 2.4),
    "alcool": (29, 7),
    "acides_organiques": (13, 3),
}

MOTIF_NOMBRE = re.compile(r"\d+(?:[.,]\d+)?")
NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "p": "http://schemas.openxmlformats.org/package/2006/relationships",
}


class ErreurCiqual(Exception):
    def __init__(self, erreurs: list[str]) -> None:
        super().__init__("\n".join(erreurs))
        self.erreurs = erreurs


# --- Valeurs ---


def analyser_valeur(texte: str | None) -> float | None:
    """'12,5' -> 12.5 ; 'traces' -> 0 ; '< 0,5' -> 0.5 ; '-' ou vide -> None."""
    if texte is None:
        return None
    propre = texte.strip()
    if propre in ("", "-"):
        return None
    if propre == "traces":
        return 0.0
    if propre.startswith("<"):
        propre = propre[1:].strip()
    if not MOTIF_NOMBRE.fullmatch(propre):
        raise ValueError(f"valeur Ciqual illisible : {texte!r}")
    return float(propre.replace(",", "."))


def energie_reglement_ue(
    proteines: float,
    glucides: float,
    lipides: float,
    fibres: float,
    *,
    polyols: float = 0.0,
    alcool: float = 0.0,
    acides_organiques: float = 0.0,
) -> tuple[float, float]:
    """Énergie (kJ, kcal) pour 100 g selon l'annexe XIV du règlement (UE) 1169/2011."""
    quantites = {
        "proteines": proteines,
        "glucides": glucides,
        "lipides": lipides,
        "fibres": fibres,
        "polyols": polyols,
        "alcool": alcool,
        "acides_organiques": acides_organiques,
    }
    kj = sum(COEFFICIENTS_ENERGIE[nom][0] * q for nom, q in quantites.items())
    kcal = sum(COEFFICIENTS_ENERGIE[nom][1] * q for nom, q in quantites.items())
    return kj, kcal


# --- Construction de la table ---


def _fusionner(
    lignes: Sequence[Mapping[str, str | None]], erreurs: list[str]
) -> dict[int, dict[str, str | None]]:
    """Regroupe les lignes par code, sur les colonnes utiles seulement ; deux valeurs
    différentes pour une même colonne utile = erreur."""
    par_code: dict[int, dict[str, str | None]] = {}
    for ligne in lignes:
        texte_code = (ligne.get(COLONNE_CODE) or "").strip()
        if not texte_code.isdigit():
            erreurs.append(f"code d'aliment non numérique : {texte_code!r}")
            continue
        fusion = par_code.setdefault(int(texte_code), {})
        for colonne in COLONNES_UTILES:
            valeur = ligne.get(colonne)
            if valeur is None or valeur.strip() == "":
                continue
            deja = fusion.get(colonne)
            if deja is not None and deja != valeur:
                erreurs.append(
                    f"aliment {texte_code} en double avec des valeurs différentes ({colonne})"
                )
            fusion[colonne] = valeur
    return par_code


def _aliment(code: int, ligne: Mapping[str, str | None], erreurs: list[str]) -> AlimentCiqual:
    valeurs: dict[str, float | None] = {}
    for champ, colonne in COLONNES.items():
        try:
            valeurs[champ] = analyser_valeur(ligne.get(colonne))
        except ValueError as erreur:
            erreurs.append(f"aliment {code}, {champ} : {erreur}")
            valeurs[champ] = None

    energie_calculee = False
    macros = [valeurs[c] for c in ("proteines_g", "glucides_g", "lipides_g", "fibres_g")]
    if valeurs["energie_kj"] is None and all(m is not None for m in macros):
        facultatives: dict[str, float] = {}
        for nom, colonne in COLONNES_ENERGIE.items():
            try:
                facultatives[nom] = analyser_valeur(ligne.get(colonne)) or 0.0
            except ValueError as erreur:
                erreurs.append(f"aliment {code}, {nom} : {erreur}")
        proteines, glucides, lipides, fibres = (float(m or 0.0) for m in macros)
        kj, kcal = energie_reglement_ue(proteines, glucides, lipides, fibres, **facultatives)
        valeurs["energie_kj"] = round(kj, 1)
        if valeurs["energie_kcal"] is None:
            valeurs["energie_kcal"] = round(kcal, 1)
        energie_calculee = True

    eau: float | None = None
    try:
        eau = analyser_valeur(ligne.get(COLONNE_EAU))
    except ValueError as erreur:
        erreurs.append(f"aliment {code}, eau_g : {erreur}")

    return AlimentCiqual(
        # split() sans argument retire aussi les espaces insécables.
        nom=" ".join((ligne.get(COLONNE_NOM) or "").split()),
        pour_100g=valeurs,
        energie_calculee=energie_calculee,
        eau_g=eau,
    )


def _cle_entete(entete: str) -> str:
    """En-tête sans blancs ni "/" : Ciqual 2025 coupe ses en-têtes par des retours à
    la ligne, qui remplacent aussi les "/" de la version 2020."""
    return re.sub(r"[\s/]", "", entete)


ENTETES_CONNUS = {_cle_entete(colonne): colonne for colonne in (COLONNE_CODE, *COLONNES_UTILES)}


def _entetes_normalises(ligne: Mapping[str, str | None]) -> dict[str, str | None]:
    return {ENTETES_CONNUS.get(_cle_entete(cle), cle): valeur for cle, valeur in ligne.items()}


def construire_table(lignes: Sequence[Mapping[str, str | None]]) -> dict[int, AlimentCiqual]:
    """Lignes de la feuille Ciqual (clés = en-têtes) -> table par code."""
    erreurs: list[str] = []
    lignes = [_entetes_normalises(ligne) for ligne in lignes]
    if lignes:
        presentes = set().union(*(ligne.keys() for ligne in lignes))
        attendues = [COLONNE_CODE, COLONNE_NOM, *COLONNES.values()]
        erreurs.extend(f"colonne absente : {c}" for c in attendues if c not in presentes)
        if erreurs:
            raise ErreurCiqual(erreurs)
    par_code = _fusionner(lignes, erreurs)
    table = {code: _aliment(code, ligne, erreurs) for code, ligne in sorted(par_code.items())}
    if erreurs:
        raise ErreurCiqual(erreurs)
    return table


def compter_absences(table: Mapping[int, AlimentCiqual]) -> dict[str, int]:
    return {
        champ: sum(aliment.pour_100g[champ] is None for aliment in table.values())
        for champ in CHAMPS_NUTRIMENTS
    }


def table_en_json(table: Mapping[int, AlimentCiqual], source: str) -> dict[str, Any]:
    """Format compact de data/generees/ciqual.json : valeurs dans l'ordre de `champs`."""
    return {
        "source": source,
        "champs": list(CHAMPS_NUTRIMENTS),
        "aliments": {
            str(code): {
                "nom": aliment.nom,
                "valeurs": [aliment.pour_100g[champ] for champ in CHAMPS_NUTRIMENTS],
                "eau_g": aliment.eau_g,
                "energie_calculee": aliment.energie_calculee,
            }
            for code, aliment in sorted(table.items())
        },
    }


def ecrire_table_json(chemin: Path, contenu: Mapping[str, Any]) -> None:
    """Comme `ecrire_json`, mais un aliment par ligne : fichier compact, diffs lisibles."""
    lignes_aliments = [
        f"    {json.dumps(code)}: {json.dumps(aliment, ensure_ascii=False)}"
        for code, aliment in contenu["aliments"].items()
    ]
    lignes = [
        "{",
        f'  "source": {json.dumps(contenu["source"], ensure_ascii=False)},',
        f'  "champs": {json.dumps(contenu["champs"])},',
        '  "aliments": {',
        ",\n".join(lignes_aliments),
        "  }",
        "}",
    ]
    texte = "\n".join(lignes) + "\n"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(texte.encode("utf-8"))


# --- Lecture xlsx (bordure I/O, bibliothèque standard seulement) ---


def _texte_cellule(cellule: ET.Element, partagees: Sequence[str]) -> str | None:
    type_cellule = cellule.get("t")
    if type_cellule == "inlineStr":
        bloc = cellule.find("m:is", NS)
        return None if bloc is None else "".join(t.text or "" for t in bloc.iter(f"{{{NS['m']}}}t"))
    valeur = cellule.find("m:v", NS)
    if valeur is None or valeur.text is None:
        return None
    if type_cellule == "s":
        return partagees[int(valeur.text)]
    return valeur.text


def lire_premiere_feuille(chemin: Path) -> list[dict[str, str | None]]:
    """Lignes de la première feuille, en dictionnaires indexés par la ligne d'en-tête."""
    with zipfile.ZipFile(chemin) as archive:
        noms = set(archive.namelist())
        partagees: list[str] = []
        if "xl/sharedStrings.xml" in noms:
            racine = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            partagees = [
                "".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t"))
                for si in racine.findall("m:si", NS)
            ]
        classeur = ET.fromstring(archive.read("xl/workbook.xml"))
        premiere = classeur.find("m:sheets/m:sheet", NS)
        if premiere is None:
            raise ErreurCiqual([f"{chemin.name} : aucune feuille"])
        relations = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        cibles = {r.get("Id"): r.get("Target", "") for r in relations.findall("p:Relationship", NS)}
        cible = cibles[premiere.get(f"{{{NS['r']}}}id")].lstrip("/")
        feuille = ET.fromstring(archive.read(cible if cible.startswith("xl/") else f"xl/{cible}"))

    lignes: list[dict[str, str]] = []
    for rangee in feuille.iter(f"{{{NS['m']}}}row"):
        cellules: dict[str, str] = {}
        for cellule in rangee.findall("m:c", NS):
            colonne = re.match(r"[A-Z]+", cellule.get("r", ""))
            texte = _texte_cellule(cellule, partagees)
            if colonne and texte is not None:
                cellules[colonne.group()] = texte
        lignes.append(cellules)
    if not lignes:
        return []
    entetes = lignes[0]
    return [
        {entete: cellules.get(colonne) for colonne, entete in entetes.items()}
        for cellules in lignes[1:]
    ]


# --- Ligne de commande ---


def main(arguments: Sequence[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(prog="pipeline.ciqual", description=__doc__)
    analyseur.add_argument("xlsx", type=Path, help="table Ciqual au format xlsx (en français)")
    analyseur.add_argument("--racine", type=Path, default=Path("."), help="racine du dépôt")
    options = analyseur.parse_args(arguments)

    if not options.xlsx.is_file():
        print(f"Erreur bloquante : {options.xlsx} introuvable", file=sys.stderr)
        return 2
    with options.xlsx.open("rb") as fichier:
        if fichier.read(len(SIGNATURE_XLS)) == SIGNATURE_XLS:
            print(
                f"Erreur bloquante : {options.xlsx} est un ancien fichier .xls ;"
                " l'ouvrir dans Excel et l'enregistrer au format .xlsx",
                file=sys.stderr,
            )
            return 2
    try:
        table = construire_table(lire_premiere_feuille(options.xlsx))
    except (ErreurCiqual, zipfile.BadZipFile, KeyError, ET.ParseError) as erreur:
        print(f"Erreur bloquante :\n{erreur}", file=sys.stderr)
        return 2

    sortie = options.racine / "data" / "generees" / "ciqual.json"
    ecrire_table_json(sortie, table_en_json(table, source=options.xlsx.name))
    calculees = sum(aliment.energie_calculee for aliment in table.values())
    print(f"{len(table)} aliments écrits dans {sortie}")
    print(f"  énergie calculée (règlement UE) pour {calculees} aliments")
    for champ, absents in compter_absences(table).items():
        print(f"  {champ} absent : {absents}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
