"""`python -m pipeline` : valide les recettes et écrit les sorties de l'appli.

Codes de retour : 0 toutes les recettes sont validées, 1 au moins un rejet
(la CI échoue), 2 fichier de référence inutilisable (référentiel, table Ciqual,
prix). Un problème de prix ne rejette pas de recette : il est listé dans le rapport.
"""

import argparse
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from pipeline.budget import sources_proteines, synthese_budget
from pipeline.controle import comparer_a_reference
from pipeline.export import (
    construire_rapport,
    construire_recettes,
    ingredients_a_ajouter,
    ingredients_a_relier,
)
from pipeline.fichiers import (
    ErreurDonnees,
    charger_prix,
    charger_recettes,
    charger_referentiel,
    charger_table_ciqual,
    ecrire_json,
    lire_json,
)
from pipeline.modeles import RecetteValidee, Rejet
from pipeline.prix import cout_recette, problemes_prix
from pipeline.validation import valider_recette
from pipeline.variete import FicheVariete, est_vegetarienne, synthese_variete


def main(arguments: Sequence[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(prog="pipeline", description=__doc__)
    analyseur.add_argument("--racine", type=Path, default=Path("."), help="racine du dépôt")
    analyseur.add_argument(
        "--date",
        type=date.fromisoformat,
        default=date.today(),
        help="date de référence pour la péremption des prix (AAAA-MM-JJ), aujourd'hui par défaut",
    )
    options = analyseur.parse_args(arguments)
    aujourd_hui: date = options.date
    donnees = options.racine / "data"

    try:
        referentiel = charger_referentiel(donnees / "ingredients.json")
        table = charger_table_ciqual(donnees / "generees" / "ciqual.json")
        prix = charger_prix(donnees / "prix.json", referentiel)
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
    couts = {
        validee.recette.id: cout_recette(validee.recette, referentiel, prix, aujourd_hui)
        for validee in validees
    }
    synthese_prix = problemes_prix(
        [validee.recette for validee in validees], referentiel, prix, aujourd_hui
    )
    sources = {
        validee.recette.id: sources_proteines(validee.recette, referentiel, table)
        for validee in validees
    }
    budget = synthese_budget(couts, sources)
    variete = synthese_variete(
        [
            FicheVariete(
                id=validee.recette.id,
                source_principale=(
                    sources[validee.recette.id][0].ingredient
                    if sources[validee.recette.id]
                    else None
                ),
                vegetarienne=est_vegetarienne(
                    regime
                    for ligne in validee.recette.ingredients
                    for regime in referentiel[ligne.ingredient].regimes
                ),
                temps_total_min=validee.recette.temps_total_min,
            )
            for validee in validees
        ],
        budget_tenu=all(objectif["atteint"] for objectif in budget["objectifs"].values()),
    )
    recettes_appli = construire_recettes(validees, referentiel, couts, sources)
    chemin_reference = donnees / "reference" / "avant_etapes.json"
    controle_etapes = (
        comparer_a_reference(recettes_appli, lire_json(chemin_reference))
        if chemin_reference.is_file()
        else None
    )
    ecrire_json(donnees / "generees" / "recettes.json", recettes_appli)
    # Copie lue par la PWA (app/ est servi seul) : jamais modifiée à la main.
    ecrire_json(options.racine / "app" / "data" / "recettes.json", recettes_appli)
    ecrire_json(
        donnees / "generees" / "rapport.json",
        construire_rapport(
            validees, rejets, manquants, a_relier, synthese_prix, budget, variete, controle_etapes
        ),
    )

    print(f"{len(validees)} recette(s) validée(s), {len(rejets)} rejetée(s).")
    for manquant in manquants:
        print(f"  ingrédient à ajouter : {manquant['ingredient']} ({len(manquant['recettes'])})")
    if a_relier:
        print(f"  {len(a_relier)} ingrédient(s) à relier à Ciqual (voir rapport.json)")
    incomplets = sum(not cout.complet for cout in couts.values())
    if incomplets:
        print(f"  {incomplets} recette(s) au coût incomplet (voir rapport.json, section prix)")
    mediane = budget["mediane_eur"]
    manques = [nom for nom, objectif in budget["objectifs"].items() if not objectif["atteint"]]
    print(
        f"  budget : médiane {mediane} EUR par portion ; objectifs non atteints : "
        + (", ".join(manques) if manques else "aucun")
    )
    for tranche in budget["tranches_filtre"]:
        print(
            f"  tranche <= {tranche['borne_eur']:g} EUR : {tranche['nombre']} recette(s), "
            f"moyenne {tranche['moyenne_eur']} EUR (cible <= {tranche['cible_eur']} EUR)"
        )
    manques_variete = [
        nom for nom, objectif in variete["objectifs"].items() if not objectif["atteint"]
    ]
    print(
        f"  variété : {variete['vegetariennes']['nombre']} végétarienne(s), "
        f"{len(variete['recettes_15_min'])} en 15 min ou moins ; objectifs non atteints : "
        + (", ".join(manques_variete) if manques_variete else "aucun")
    )
    print(
        "  sources principales : "
        + ", ".join(f"{source} {nombre}" for source, nombre in variete["par_source"].items())
    )
    if controle_etapes is not None:
        print(
            f"  contrôle des étapes ({controle_etapes['source']}) : "
            f"{controle_etapes['recettes_comparees']} recette(s) comparée(s), "
            + (
                "ingrédients et nutriments identiques"
                if controle_etapes["identiques"]
                else "DIFFÉRENCES (voir rapport.json, section controle_etapes)"
            )
        )
    for categorie, ingredients in synthese_prix.items():
        if ingredients:
            noms = ", ".join(i["ingredient"] for i in ingredients)
            print(f"  {categorie} : {noms}")
    return 1 if rejets else 0


if __name__ == "__main__":
    sys.exit(main())
