"""Sondage jetable : couverture d'Open Prices pour les ingrédients du référentiel.

Mesure, pour chaque ingrédient de data/ingredients.json, les prix trouvés en France
sur les 12 derniers mois (dont Leclerc et Lidl), le prix médian au kg (ou au litre,
ou à la pièce) et sa dispersion. Ne modifie pas le pipeline principal.

Source : exports quotidiens d'Open Prices (Open Food Facts), licence ODbL.
Usage :
    python scripts/sondage_prix.py --telecharger   # exports dans data/brutes/open_prices/
    python scripts/sondage_prix.py                 # écrit data/generees/sondage_prix.json

Liaison d'un ingrédient générique à des prix, deux voies :
- prix "vrac" (sans code-barres) : catégorie Open Food Facts du prix (fruits, légumes) ;
- prix de produits à code-barres : catégories du produit + motif sur le nom + exclusions
  (plats préparés, produits cuits, panés, fumés...). Prix au kg = prix / quantité du produit.
"""

import argparse
import gzip
import json
import re
import statistics
import sys
import unicodedata
import urllib.request
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

URL_EXPORTS = "https://prices.openfoodfacts.org/data/{nom}.jsonl.gz"
EXPORTS = ("prices", "products", "locations")
AGENT = "panier-proteine-sondage/0.1"
PAYS = "FR"
ENSEIGNES = ("leclerc", "lidl")

# Caractères typographiques interdits dans les fichiers générés -> équivalent simple.
REMPLACEMENTS = {
    0x2019: "'",
    0x2018: "'",
    0x201C: '"',
    0x201D: '"',
    0x00AB: '"',
    0x00BB: '"',
    0x2014: "-",
    0x2013: "-",
    0x00A0: " ",
    0x202F: " ",
    0x200B: "",
    0xFEFF: "",
}


@dataclass(frozen=True)
class Regle:
    """Comment relier un ingrédient à des prix Open Prices."""

    categories: tuple[str, ...] = ()
    """Produits à code-barres : au moins une de ces catégories."""
    nom: str | None = None
    """Motif (regex, texte normalisé) que le nom du produit doit contenir."""
    exclure: str | None = None
    """Motif qui écarte le produit."""
    exclure_categories: tuple[str, ...] = ()
    vrac: tuple[str, ...] = ()
    """Prix sans code-barres : catégories acceptées."""
    unite: str = "kg"
    """Unité de prix attendue : kg, l ou piece."""
    note: str | None = None


PLATS = r"plat|cuisine|salade|sandwich|wrap|sauce|soupe|veloute|gratin|tarte|quiche|surgel"

REGLES: dict[str, Regle] = {
    "blanc_poulet": Regle(
        categories=("en:chickens", "en:chicken-and-its-products", "en:poultries"),
        nom=r"\b(filet|blanc|escalope|aiguillette)s?\b.*poulet|poulet.*\b(filet|blanc)s?\b",
        exclure=r"roti|cuit|pane|nugget|cordon|fume|tranche|knack|saucisse|marine|curry|kebab|"
        r"taboule|yakitori|tandoori|jambon|" + PLATS,
        exclure_categories=(
            "en:cooked-poultries",
            "en:cooked-chicken",
            "en:prepared-chicken-meats",
            "en:meals-with-chicken",
            "en:breaded-chicken",
            "en:cooked-chicken-breast-slices",
        ),
    ),
    "escalope_dinde": Regle(
        categories=("en:turkeys", "en:turkey-and-its-products"),
        nom=r"\b(escalope|filet|aiguillette)s?\b.*dinde",
        exclure=r"roti|cuit|pane|nugget|cordon|fume|tranche|delice|jambon|bacon|lardon|" + PLATS,
        exclure_categories=(
            "en:cooked-poultries",
            "en:prepared-turkey-meats",
            "en:cooked-turkey-breast-slices",
            "en:breaded-turkey",
            "en:poultry-hams",
        ),
    ),
    "oeuf": Regle(
        categories=("en:chicken-eggs",),
        exclure=r"chocolat|paques|caille|\bdurs?\b|mayonnaise|blanc d'oeuf|liquide",
        unite="piece",
        note="prix par boîte ramené à la pièce (nombre lu dans le nom)",
    ),
    "saumon": Regle(
        categories=("en:salmons",),
        nom=r"pave|filet|\bdos\b",
        exclure=r"fume|oseille|naturel|gravlax|marine|rillette|tartare|riz|torsade|bearnaise|"
        + PLATS,
        exclure_categories=("en:smoked-salmons", "en:canned-salmons", "en:meals-with-salmon"),
        note="frais et surgelés confondus",
    ),
    "cabillaud": Regle(
        categories=("en:cods", "en:cod-fillets"),
        exclure=r"pane|croustibat|batonnet|brandade|acra|foie|fume|meuniere|plat|cuisine|sauce|gratin",
        exclure_categories=("en:breaded-cod-fish", "en:cod-livers", "en:meals-with-cod"),
        note="frais et surgelés confondus",
    ),
    "crevettes": Regle(
        categories=("en:shrimps", "en:prawns"),
        exclure=r"chips|beignet|nem|gyoza|ravioli|cocktail|surimi|pane|tempura|samoussa|croustill|"
        r"sauce|plat|cuisine|salade",
        exclure_categories=(
            "en:meals-with-shrimps",
            "en:shrimp-preparations",
            "en:prawn-crackers",
            "en:shrimp-fritters",
        ),
        note="crues et cuites confondues : peu de produits précisent l'état",
    ),
    "thon_naturel": Regle(
        categories=("en:tunas-in-brine",),
        exclure=r"huile|tomate|sauce|salade|rillette|cuisine|citron|epice",
    ),
    "lentilles_corail": Regle(
        categories=("en:lentils",),
        nom=r"corail",
        exclure=r"pate|chips|soupe|cuisine|cuite|salade|dal|dahl|veloute|galette|farine",
        exclure_categories=("en:prepared-lentils", "en:canned-lentils", "en:lentil-dishes"),
    ),
    "lentilles_vertes": Regle(
        categories=("en:lentils",),
        nom=r"vert|\bpuy\b|berry",
        exclure=r"pate|chips|soupe|cuisine|cuite|salade|dal|dahl|veloute|galette|farine|"
        r"saucisse|petit sale",
        exclure_categories=("en:prepared-lentils", "en:canned-lentils", "en:lentil-dishes"),
    ),
    "pois_chiches": Regle(
        categories=("en:canned-chickpeas",),
        exclure=r"cuisine|epice|houmous|hummus|curry|salade",
        note="poids total du bocal ou de la boîte (souvent le poids net, pas l'égoutté)",
    ),
    "haricots_rouges": Regle(
        categories=("en:canned-red-kidney-beans", "en:cooked-red-kidney-beans"),
        exclure=r"chili|sauce|cuisine|salade",
        note="poids total du bocal ou de la boîte (souvent le poids net, pas l'égoutté)",
    ),
    "tofu": Regle(
        categories=("en:plain-tofu", "xx:tofu"),
        nom=r"tofu",
        exclure=r"fume|soyeux|marine|galette|saucisse|ravioli|soupe|pane|nugget|epice|basilic|"
        r"olive|curry|tomate|herbe",
        exclure_categories=(
            "en:smoked-tofu",
            "en:silken-tofu",
            "en:tofu-patties",
            "en:marinated-tofu",
        ),
    ),
    "fromage_blanc": Regle(
        categories=("fr:fromages-blancs-natures", "fr:fromages-blancs"),
        exclure=r"fruit|aromatise|vanille|brebis|\bail\b|herbe|ciboulette|concombre|"
        r"fraise|framboise|citron|sucre|miel|saveur|stracciatella",
        exclure_categories=("fr:fromages-blancs-aromatises", "en:fromages-blancs-with-fruits"),
    ),
    "feta": Regle(
        categories=("en:feta", "en:feta-blocs", "en:feta-cubes"),
        exclure=r"vegan|vegetal|huile|marine|olive|epice|herbe",
        exclure_categories=("en:feta-style-cheese-substitutes",),
    ),
    "parmesan": Regle(categories=("en:parmigiano-reggiano",), exclure=r"sauce|biscuit"),
    "pates_completes": Regle(
        categories=(
            "en:whole-durum-wheat-pasta",
            "en:dried-wholemeal-pasta",
            "en:whole-or-semi-whole-durum-wheat-pasta",
        ),
        exclure=r"semi|fraiche|farcie|ravioli",
        exclure_categories=("en:semi-whole-durum-wheat-pasta",),
    ),
    "riz_basmati": Regle(
        categories=("en:basmati-rices",),
        exclure=r"express|micro|pret|cuisine|poelee|cuit|salade",
        exclure_categories=("en:prepared-rices",),
    ),
    "quinoa": Regle(
        categories=("en:quinoa",),
        exclure=r"salade|cuisine|pret|express|souffle|chocolat|snack|cuit|galette|pate",
        exclure_categories=("en:quinoa-dishes",),
    ),
    "semoule": Regle(
        categories=("en:durum-wheat-semolinas-for-couscous",),
        exclure=r"cuisine|pret|epice|taboule|legume|poulet|salade|parfum|marocaine",
    ),
    "pomme_de_terre": Regle(
        vrac=("en:potatoes",),
        categories=("en:potatoes",),
        exclure=r"frite|chips|puree|gratin|dauphine|rissol|noisette|potatoes|sautee|vapeur|express|pops|crousti|"
        r"cuite|salade|four|" + PLATS,
    ),
    "patate_douce": Regle(
        vrac=("en:sweet-potatoes",),
        categories=("en:sweet-potatoes",),
        exclure=r"frite|chips|puree|" + PLATS,
    ),
    "tomate": Regle(
        vrac=("en:tomatoes",),
        categories=("en:tomatoes",),
        exclure=r"pelee|concentre|coulis|seche|pulpe|puree|cerise|ketchup|gazpacho|concass|"
        r"jus|confit|" + PLATS,
        exclure_categories=("en:canned-tomatoes", "en:cherry-tomatoes", "en:tomato-sauces"),
    ),
    "tomates_concassees": Regle(
        categories=("en:tomato-pulps", "en:canned-tomato-pulp", "en:canned-tomatoes"),
        nom=r"pulpe|concass|morceau",
        exclure=r"basilic|\bail\b|oignon|herbe|piment|epice|cuisine|olive",
    ),
    "courgette": Regle(
        vrac=("en:zucchini",),
        categories=("en:zucchini",),
        exclure=r"grill|poelee|farcie|spaghetti|tagliatelle|provencale|conserve|" + PLATS,
    ),
    "poivron_rouge": Regle(
        vrac=("en:red-bell-peppers",),
        categories=("en:red-bell-peppers", "en:bell-peppers", "en:peppers"),
        nom=r"rouge",
        exclure=r"grill|marine|confit|conserve|bocal|farci|creme|houmous|tapenade|piment|" + PLATS,
    ),
    "oignon": Regle(
        vrac=("en:yellow-onions", "en:onions"),
        categories=("en:onions", "en:yellow-onions"),
        exclure=r"frit|confit|rouge|blanc|nouveau|grelot|vinaigre|deshydrat|cebette|echalote|"
        + PLATS,
    ),
    "ail": Regle(
        vrac=("en:garlic",),
        categories=("en:garlic",),
        exclure=r"semoule|poudre|deshydrat|confit|noir|puree|ours|hache|moulin|creme|pate|lamelle|"
        + PLATS,
    ),
    "carotte": Regle(
        vrac=("en:carrots",),
        categories=("en:carrots",),
        exclure=r"rape|conserve|jus|puree|petits pois|" + PLATS,
    ),
    "brocoli": Regle(
        vrac=("en:broccoli",),
        categories=("en:broccoli",),
        exclure=r"puree|poelee|" + PLATS,
    ),
    "epinards": Regle(
        vrac=("en:spinachs",),
        categories=("en:fresh-spinachs", "en:spinach-young-leaves", "en:spinachs"),
        exclure=r"creme|hache|conserve|lasagne|ravioli|tortellini|galette|" + PLATS,
        exclure_categories=(
            "en:frozen-spinachs",
            "en:canned-spinachs",
            "en:prepared-spinachs",
            "en:frozen-chopped-spinachs",
        ),
    ),
    "champignons": Regle(
        vrac=("en:mushrooms",),
        categories=("en:champignon-mushrooms",),
        exclure=r"conserve|bocal|boite|appertis|risotto|seche|poelee|persillade|creme|" + PLATS,
        exclure_categories=(
            "en:canned-champignon-mushrooms",
            "en:canned-mushrooms",
            "en:canned-sliced-champignon-mushrooms",
            "en:canned-whole-champignon-mushrooms",
        ),
    ),
    "concombre": Regle(
        vrac=("en:cucumbers",),
        categories=("en:cucumbers",),
        exclure=r"fromage|creme|tzatziki|cornichon|vinaigre|aigre|" + PLATS,
    ),
    "laitue": Regle(
        vrac=("en:lettuces", "fr:batavia"),
        categories=("en:lettuces",),
        exclure=r"melange|" + PLATS,
    ),
    "avocat": Regle(
        vrac=("en:avocados",),
        categories=("en:avocados",),
        exclure=r"guacamole|creme|tartinable|huile|toast|bol|" + PLATS,
    ),
    "mais_doux": Regle(
        categories=("en:canned-sweet-corn",),
        exclure=r"cuisine|epice|salade|grille|\bepis?\b|pop",
    ),
    "petits_pois": Regle(
        categories=("en:frozen-green-peas",),
        exclure=r"carotte|cuisine|lardon|jardiniere",
    ),
    "gingembre": Regle(
        vrac=("en:ginger",),
        categories=("en:ginger",),
        exclure=r"poudre|moulu|confit|sirop|biscuit|pain|\bthe\b|infusion|boisson|shot|jus|"
        r"bonbon|pate|puree|marine|sushi|kombucha|limonade|chocolat|biere|curry|epice|lamelle",
    ),
    "coriandre": Regle(
        vrac=("en:coriander-leaves",),
        categories=("en:coriander-leaves", "en:potted-coriander"),
        exclure=r"surgel|seche|graine|moulu|lyophil",
        exclure_categories=("en:ground-coriander-leaves", "en:coriander-seeds"),
    ),
    "citron": Regle(
        vrac=("en:lemons",),
        categories=("en:lemons",),
        exclure=r"\bjus\b|confit|sirop|tarte|zeste|ecorce|moulu|limonade|bonbon|\bthe\b|\bvert|lime",
        note="l'ingrédient est du jus de citron pressé : on mesure le prix des citrons",
    ),
    "huile_olive": Regle(
        categories=("en:extra-virgin-olive-oils",),
        exclure=r"aromatis|basilic|\bail\b|piment|citron|truffe|spray|vaporis",
        unite="l",
    ),
    "sauce_soja": Regle(
        categories=("en:soy-sauces",),
        exclure=r"sucr|teriyaki|kecap|epais|marinade|wok|yakitori",
        unite="l",
    ),
    "curry_poudre": Regle(categories=("en:curry-powders",), exclure=r"pate|sauce|vert|rouge|thai"),
    "cumin": Regle(
        categories=("en:ground-cumin-seeds", "en:cumin"),
        exclure=r"graine|entier|gouda|fromage",
        exclure_categories=("en:whole-cumin-seeds", "en:goudas-with-cumin"),
    ),
    "paprika": Regle(categories=("en:paprika",), exclure=r"chips|biscuit|crisps"),
    "sel": Regle(
        categories=("en:fine-grained-salts", "en:table-salts", "en:salts"),
        exclure=r"aromatis|herbe|celeri|\bail\b|piment|truffe|fleur de sel|\bgros\b|himalaya|"
        r"\brose\b|fume|epice|chips|sans sel",
        exclure_categories=(
            "en:flavoured-salts",
            "en:himalaya-salts",
            "en:celery-salts",
            "en:coarse-grained-salts",
        ),
    ),
    "bouillon_legumes": Regle(
        categories=(
            "en:dehydrated-vegetable-bouillons",
            "en:dehydrated-vegetables-bouillon",
            "en:vegetable-broths",
        ),
        exclure=r"volaille|boeuf|poule|pot.au.feu|liquide|bouteille|brique|pret|veloute",
        note="prix au kg de cubes ou de poudre, pas de bouillon reconstitué",
    ),
}
# L'eau du robinet ne s'achète pas (rayon "aucun").
SANS_PRIX = {"eau"}


# --- Fonctions pures ---


def normaliser(texte: str) -> str:
    """Minuscules, sans accents, oe et ae décomposés : pour comparer des noms."""
    texte = texte.lower().replace("œ", "oe").replace("æ", "ae")
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c))


def texte_propre(texte: str) -> str:
    """Retire les caractères typographiques interdits dans les fichiers générés."""
    return " ".join(texte.translate(REMPLACEMENTS).split())


def prix_par_quantite(
    prix: float, quantite: float | None, unite: str | None
) -> tuple[float, str] | None:
    """Prix d'un produit -> (prix au kg, "kg") ou (prix au litre, "l") ; None si incalculable."""
    if quantite is None or quantite <= 0:
        return None
    if unite == "g":
        return prix * 1000 / quantite, "kg"
    if unite == "ml":
        return prix * 1000 / quantite, "l"
    return None


MOTIFS_PIECES = (
    re.compile(r"\b(\d{1,2})\s+(?:\w+\s+){0,3}?oeufs?\b"),
    re.compile(r"\bx\s?(\d{1,2})\b"),
)


def nombre_de_pieces(nom: str) -> int | None:
    """Nombre d'oeufs lu dans le nom du produit ("6 gros oeufs", "x6")."""
    texte = normaliser(nom)
    for motif in MOTIFS_PIECES:
        trouve = motif.search(texte)
        if trouve and 1 <= int(trouve.group(1)) <= 60:
            return int(trouve.group(1))
    return None


def correspond(regle: Regle, produit: Mapping[str, Any]) -> bool:
    """Le produit (export products d'Open Prices) correspond-il à l'ingrédient ?"""
    categories = set(produit.get("categories_tags") or ())
    if not categories.intersection(regle.categories):
        return False
    if categories.intersection(regle.exclure_categories):
        return False
    nom = normaliser(produit.get("product_name") or "")
    if regle.nom is not None and not re.search(regle.nom, nom):
        return False
    return not (regle.exclure is not None and re.search(regle.exclure, nom))


def debut_periode(fin: date) -> date:
    """Premier jour de la fenêtre de 12 mois qui se termine à `fin` (incluse)."""
    return fin - timedelta(days=364)


def dans_la_periode(jour: str | None, debut: date) -> bool:
    return jour is not None and jour >= debut.isoformat()


def enseigne(lieu: Mapping[str, Any]) -> str | None:
    """'leclerc', 'lidl' ou None, d'après la marque ou le nom OpenStreetMap du magasin."""
    texte = normaliser(f"{lieu.get('osm_brand') or ''} {lieu.get('osm_name') or ''}")
    return next((nom for nom in ENSEIGNES if nom in texte), None)


def statistiques(valeurs: Sequence[float]) -> dict[str, float]:
    """Effectif, médiane, 10e et 90e centiles, rapport p90 / p10."""
    if not valeurs:
        return {"n": 0}
    triees = sorted(valeurs)
    if len(triees) == 1:
        p10 = p90 = triees[0]
    else:
        deciles = statistics.quantiles(triees, n=10, method="inclusive")
        p10, p90 = deciles[0], deciles[8]
    resultat = {
        "n": len(triees),
        "mediane": round(statistics.median(triees), 2),
        "p10": round(p10, 2),
        "p90": round(p90, 2),
    }
    if p10 > 0:
        resultat["p90_sur_p10"] = round(p90 / p10, 2)
    return resultat


# --- Entrées / sorties ---


def telecharger(dossier: Path) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    for nom in EXPORTS:
        requete = urllib.request.Request(URL_EXPORTS.format(nom=nom), headers={"User-Agent": AGENT})
        with urllib.request.urlopen(requete, timeout=120) as reponse:
            (dossier / f"{nom}.jsonl.gz").write_bytes(reponse.read())
        print(f"{nom}.jsonl.gz téléchargé")


def lire_export(dossier: Path, nom: str) -> Iterator[dict[str, Any]]:
    with gzip.open(dossier / f"{nom}.jsonl.gz", "rt", encoding="utf-8") as fichier:
        for ligne in fichier:
            yield json.loads(ligne)


def _prix_unitaire(
    prix: Mapping[str, Any], produit: Mapping[str, Any] | None, regle: Regle
) -> tuple[float, str] | None:
    """Prix ramené à l'unité attendue par la règle, ou None (exclu des statistiques)."""
    montant = float(prix["price"])
    if prix["type"] == "CATEGORY":
        par = {"KILOGRAM": "kg", "UNIT": "piece"}.get(prix["price_per"] or "")
        return None if par is None else (montant, par)
    if produit is None:
        return None
    if regle.unite == "piece":
        pieces = nombre_de_pieces(produit.get("product_name") or "")
        return None if pieces is None else (montant / pieces, "piece")
    return prix_par_quantite(
        montant, produit.get("product_quantity"), produit.get("product_quantity_unit")
    )


def sonder(dossier: Path, referentiel: Sequence[Mapping[str, Any]], fin: date) -> dict[str, Any]:
    debut = debut_periode(fin)
    lieux = {lieu["id"]: lieu for lieu in lire_export(dossier, "locations")}
    produits = {p["code"]: p for p in lire_export(dossier, "products")}
    regles = {i["id"]: REGLES[i["id"]] for i in referentiel if i["id"] not in SANS_PRIX}

    retenus: dict[str, list[dict[str, Any]]] = {ident: [] for ident in regles}
    vrac_vers_ingredients: dict[str, list[str]] = {}
    for ident, regle in regles.items():
        for categorie in regle.vrac:
            vrac_vers_ingredients.setdefault(categorie, []).append(ident)
    codes_par_ingredient = {
        ident: {code for code, p in produits.items() if correspond(regle, p)}
        for ident, regle in regles.items()
    }
    ingredients_par_code: dict[str, list[str]] = {}
    for ident, codes in codes_par_ingredient.items():
        for code in codes:
            ingredients_par_code.setdefault(code, []).append(ident)

    total_france = 0
    for prix in lire_export(dossier, "prices"):
        lieu = lieux.get(prix["location_id"])
        if (
            lieu is None
            or lieu.get("osm_address_country_code") != PAYS
            or prix["currency"] != "EUR"
            or prix["duplicate_of"]
            or not dans_la_periode(prix["date"], debut)
        ):
            continue
        total_france += 1
        if prix["type"] == "CATEGORY":
            cibles = vrac_vers_ingredients.get(prix["category_tag"] or "", [])
        else:
            cibles = ingredients_par_code.get(prix["product_code"] or "", [])
        for ident in cibles:
            retenus[ident].append({**prix, "_enseigne": enseigne(lieu)})

    resultats = {}
    for ingredient in referentiel:
        ident = ingredient["id"]
        if ident in SANS_PRIX:
            continue
        resultats[ident] = _resume(ingredient, regles[ident], retenus[ident], produits)
    return {
        "source": "Open Prices (Open Food Facts), exports quotidiens",
        "licence": "ODbL ; attribution : contributeurs d'Open Prices et d'Open Food Facts",
        "pays": PAYS,
        "periode": {"debut": debut.isoformat(), "fin": fin.isoformat()},
        "prix_france_periode": total_france,
        "ingredients_sans_prix": sorted(SANS_PRIX),
        "ingredients": resultats,
    }


def _resume(
    ingredient: Mapping[str, Any],
    regle: Regle,
    prix_retenus: Sequence[Mapping[str, Any]],
    produits: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    par_unite: dict[str, list[float]] = {}
    par_unite_leclerc: dict[str, list[float]] = {}
    sans_quantite = 0
    promos = 0
    bio = 0
    vus: dict[str, int] = {}
    for prix in prix_retenus:
        produit = produits.get(prix["product_code"] or "")
        unitaire = _prix_unitaire(prix, produit, regle)
        promos += bool(prix["price_is_discounted"])
        bio += produit is not None and "en:organic" in (produit.get("labels_tags") or ())
        if prix["type"] == "PRODUCT" and produit is not None:
            vus[prix["product_code"]] = vus.get(prix["product_code"], 0) + 1
        if unitaire is None:
            sans_quantite += 1
            continue
        valeur, unite = unitaire
        par_unite.setdefault(unite, []).append(valeur)
        if prix["_enseigne"] == "leclerc":
            par_unite_leclerc.setdefault(unite, []).append(valeur)

    vrac = sum(prix["type"] == "CATEGORY" for prix in prix_retenus)
    exemples = sorted(vus, key=lambda code: -vus[code])[:3]
    return {
        "nom": ingredient["nom"],
        "unite_attendue": regle.unite,
        "liaison": {
            "categories_vrac": list(regle.vrac),
            "categories_produits": list(regle.categories),
            "motif_nom": regle.nom,
            "exclusions": regle.exclure,
            "produits_relies": len(vus),
            "exemples": [texte_propre(produits[c].get("product_name") or c) for c in exemples],
        },
        "prix": {
            "total": len(prix_retenus),
            "vrac": vrac,
            "produits": len(prix_retenus) - vrac,
            "leclerc": sum(p["_enseigne"] == "leclerc" for p in prix_retenus),
            "lidl": sum(p["_enseigne"] == "lidl" for p in prix_retenus),
            "en_promotion": promos,
            "produits_bio": bio,
            "sans_prix_unitaire": sans_quantite,
        },
        "prix_unitaire": {u: statistiques(v) for u, v in sorted(par_unite.items())},
        "prix_unitaire_leclerc": {u: statistiques(v) for u, v in sorted(par_unite_leclerc.items())},
        "note": regle.note,
    }


def ecrire_rapport(chemin: Path, rapport: Mapping[str, Any]) -> None:
    texte = json.dumps(rapport, ensure_ascii=False, indent=2) + "\n"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(texte.encode("utf-8"))


def main(arguments: Sequence[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    analyseur.add_argument("--racine", type=Path, default=Path("."))
    analyseur.add_argument("--telecharger", action="store_true", help="télécharger les exports")
    analyseur.add_argument(
        "--fin", type=date.fromisoformat, default=date.today(), help="fin de période (AAAA-MM-JJ)"
    )
    options = analyseur.parse_args(arguments)

    dossier = options.racine / "data" / "brutes" / "open_prices"
    if options.telecharger:
        telecharger(dossier)
        return 0
    if not (dossier / "prices.jsonl.gz").is_file():
        print(f"Exports absents de {dossier} : lancer avec --telecharger", file=sys.stderr)
        return 2
    fin: date = options.fin
    referentiel = json.loads((options.racine / "data" / "ingredients.json").read_text("utf-8"))
    manquantes = sorted({i["id"] for i in referentiel} - set(REGLES) - SANS_PRIX)
    if manquantes:
        print(f"Ingrédients sans règle de liaison : {manquantes}", file=sys.stderr)
        return 2
    rapport = sonder(dossier, referentiel, fin)
    sortie = options.racine / "data" / "generees" / "sondage_prix.json"
    ecrire_rapport(sortie, rapport)
    print(f"{len(rapport['ingredients'])} ingrédients sondés -> {sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
