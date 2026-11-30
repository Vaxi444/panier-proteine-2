"""Lecture et écriture des fichiers du pipeline (bordure I/O)."""

import json
from pathlib import Path
from typing import Any

from pipeline.analyse import ErreurAnalyse, analyser_ingredient, analyser_recette
from pipeline.modeles import CHAMPS_NUTRIMENTS, AlimentCiqual, Ingredient, Recette, Rejet


class ErreurDonnees(Exception):
    """Fichier de référence inutilisable : bloque tout le pipeline."""

    def __init__(self, erreurs: list[str]) -> None:
        super().__init__("\n".join(erreurs))
        self.erreurs = erreurs


def lire_json(chemin: Path) -> Any:
    return json.loads(chemin.read_text(encoding="utf-8"))


def ecrire_json(chemin: Path, donnees: Any) -> None:
    """UTF-8, accents écrits tels quels, fins de ligne LF, retour final."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    texte = json.dumps(donnees, ensure_ascii=False, indent=2) + "\n"
    chemin.write_bytes(texte.encode("utf-8"))


def _lire_reference(chemin: Path) -> Any:
    if not chemin.is_file():
        raise ErreurDonnees([f"{chemin} : fichier introuvable"])
    try:
        return lire_json(chemin)
    except json.JSONDecodeError as erreur:
        raise ErreurDonnees([f"{chemin} : JSON invalide ({erreur})"]) from erreur


def charger_referentiel(chemin: Path) -> dict[str, Ingredient]:
    donnees = _lire_reference(chemin)
    if not isinstance(donnees, list):
        raise ErreurDonnees([f"{chemin} : liste d'ingrédients attendue"])
    erreurs: list[str] = []
    referentiel: dict[str, Ingredient] = {}
    for rang, element in enumerate(donnees):
        try:
            ingredient = analyser_ingredient(element)
        except ErreurAnalyse as erreur:
            nom = element.get("id", f"#{rang}") if isinstance(element, dict) else f"#{rang}"
            erreurs.extend(f"{chemin.name} [{nom}] {message}" for message in erreur.erreurs)
            continue
        if ingredient.id in referentiel:
            erreurs.append(f"{chemin.name} : id en double : {ingredient.id}")
        referentiel[ingredient.id] = ingredient
    if erreurs:
        raise ErreurDonnees(erreurs)
    return referentiel


def charger_table_ciqual(chemin: Path) -> dict[int, AlimentCiqual]:
    """Lit la table produite par le pipeline depuis Ciqual :
    {"version": ..., "aliments": {"<code>": {"nom": ..., "pour_100g": {...}}}}."""
    donnees = _lire_reference(chemin)
    aliments = donnees.get("aliments") if isinstance(donnees, dict) else None
    if not isinstance(aliments, dict):
        raise ErreurDonnees([f"{chemin} : objet {{'aliments': {{...}}}} attendu"])
    table: dict[int, AlimentCiqual] = {}
    erreurs: list[str] = []
    for code, aliment in aliments.items():
        valeurs = aliment.get("pour_100g") if isinstance(aliment, dict) else None
        if (
            not code.isdigit()
            or not isinstance(valeurs, dict)
            or set(valeurs) != set(CHAMPS_NUTRIMENTS)
            or not all(v is None or isinstance(v, int | float) for v in valeurs.values())
        ):
            erreurs.append(f"{chemin.name} : aliment {code} mal formé")
            continue
        table[int(code)] = AlimentCiqual(nom=str(aliment.get("nom", "")), pour_100g=valeurs)
    if erreurs:
        raise ErreurDonnees(erreurs)
    return table


def charger_recettes(dossier: Path) -> tuple[list[Recette], list[Rejet]]:
    """Analyse chaque `<id>.json` ; un fichier illisible devient un rejet, pas une panne."""
    recettes: list[Recette] = []
    rejets: list[Rejet] = []
    for chemin in sorted(dossier.glob("*.json")):
        identifiant = chemin.stem
        try:
            recette = analyser_recette(lire_json(chemin))
        except json.JSONDecodeError as erreur:
            rejets.append(Rejet(identifiant, [f"JSON invalide : {erreur}"], []))
            continue
        except ErreurAnalyse as erreur:
            rejets.append(Rejet(identifiant, erreur.erreurs, []))
            continue
        if recette.id != identifiant:
            rejets.append(Rejet(identifiant, [f"id {recette.id} différent du nom de fichier"], []))
            continue
        recettes.append(recette)
    return recettes, rejets
