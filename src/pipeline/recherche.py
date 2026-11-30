"""Recherche d'aliments dans la table Ciqual, pour relier les ingrédients.

Usage : python -m pipeline.recherche blanc poulet
Affiche "code  nom officiel" pour chaque aliment dont le nom contient tous les
mots (sans tenir compte des accents ni de la casse), ou dont le code est cherché.
"""

import argparse
import sys
import unicodedata
from collections.abc import Mapping, Sequence
from pathlib import Path

from pipeline.fichiers import ErreurDonnees, charger_table_ciqual
from pipeline.modeles import AlimentCiqual


def _normaliser(texte: str) -> str:
    decompose = unicodedata.normalize("NFKD", texte.casefold())
    return "".join(c for c in decompose if not unicodedata.combining(c))


def chercher(table: Mapping[int, AlimentCiqual], requete: str) -> list[tuple[int, str]]:
    mots = _normaliser(requete).split()
    if not mots:
        return []
    resultats = [
        (code, aliment.nom)
        for code, aliment in table.items()
        if mots == [str(code)] or all(mot in _normaliser(aliment.nom) for mot in mots)
    ]
    return sorted(resultats)


def main(arguments: Sequence[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(prog="pipeline.recherche", description=__doc__)
    analyseur.add_argument("mots", nargs="+", help="mots du nom, ou code Ciqual")
    analyseur.add_argument("--racine", type=Path, default=Path("."), help="racine du dépôt")
    options = analyseur.parse_args(arguments)

    try:
        table = charger_table_ciqual(options.racine / "data" / "generees" / "ciqual.json")
    except ErreurDonnees as erreur:
        print(f"Erreur bloquante :\n{erreur}", file=sys.stderr)
        return 2

    resultats = chercher(table, " ".join(options.mots))
    for code, nom in resultats:
        print(f"{code}  {nom}")
    return 0 if resultats else 1


if __name__ == "__main__":
    sys.exit(main())
