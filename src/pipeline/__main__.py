"""`python -m pipeline` : valide les recettes et écrit les sorties de l'appli.

Codes de retour : 0 toutes les recettes sont validées, 1 au moins un rejet
(la CI échoue), 2 fichier de référence inutilisable (référentiel, table Ciqual).
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from pipeline.export import (
    construire_rapport,
    construire_recettes,
    ingredients_a_ajouter,
    ingredients_a_relier,
)
from pipeline.fichiers import (
    ErreurDonnees,
    charger_recettes,
    charger_referentiel,
    charger_table_ciqual,
    ecrire_json,
)
from pipeline.modeles import RecetteValidee, Rejet
from pipeline.validation import valider_recette


def main(arguments: Sequence[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(prog="pipeline", description=__doc__)
    analyseur.add_argument("--racine", type=Path, default=Path("."), help="racine du dépôt")
    options = analyseur.parse_args(arguments)
    donnees = options.racine / "data"

    try:
        referentiel = charger_referentiel(donnees / "ingredients.json")
        table = charger_table_ciqual(donnees / "generees" / "ciqual.json")
    except ErreurDonnees as erreur:
        print(f"Erreur bloquante :\n{erreur}", file=sys.stderr)
        return 2

    recettes, rejets = charger_recettes(donnees / "recettes")
    validees: list[RecetteValidee] = []
    for recette in recettes:
        resultat = valider_recette(recette, referentiel, table)
        if isinstance(resultat, Rejet):
            rejets.append(resultat)
        else:
            validees.append(resultat)

    manquants = ingredients_a_ajouter(recettes, referentiel)
    a_relier = ingredients_a_relier(recettes, referentiel)
    ecrire_json(donnees / "generees" / "recettes.json", construire_recettes(validees, referentiel))
    ecrire_json(
        donnees / "generees" / "rapport.json",
        construire_rapport(validees, rejets, manquants, a_relier),
    )

    print(f"{len(validees)} recette(s) validée(s), {len(rejets)} rejetée(s).")
    for manquant in manquants:
        print(f"  ingrédient à ajouter : {manquant['ingredient']} ({len(manquant['recettes'])})")
    if a_relier:
        print(f"  {len(a_relier)} ingrédient(s) à relier à Ciqual (voir rapport.json)")
    return 1 if rejets else 0


if __name__ == "__main__":
    sys.exit(main())
