"""Modèles de données du pipeline : recettes, ingrédients du référentiel, nutriments."""

from collections.abc import Mapping
from dataclasses import dataclass, fields
from enum import StrEnum


class Cuisine(StrEnum):
    FRANCAISE = "francaise"
    ITALIENNE = "italienne"
    MEDITERRANEENNE = "mediterraneenne"
    MOYEN_ORIENTALE = "moyen_orientale"
    ASIATIQUE = "asiatique"
    INDIENNE = "indienne"
    MEXICAINE = "mexicaine"
    AFRICAINE = "africaine"
    AMERICAINE = "americaine"


class TypePlat(StrEnum):
    BOWL = "bowl"
    PATES = "pates"
    RIZ = "riz"
    SOUPE = "soupe"
    SALADE = "salade"
    POELEE = "poelee"
    CURRY = "curry"
    GRATIN = "gratin"
    WRAP = "wrap"
    OMELETTE = "omelette"
    MIJOTE = "mijote"
    PLAT_AU_FOUR = "plat_au_four"


class Equipement(StrEnum):
    PLAQUES = "plaques"
    FOUR = "four"
    MICRO_ONDES = "micro_ondes"
    AIRFRYER = "airfryer"
    MIXEUR = "mixeur"


class Rayon(StrEnum):
    FRUITS_LEGUMES = "fruits_legumes"
    BOUCHERIE = "boucherie"
    POISSONNERIE = "poissonnerie"
    CREMERIE = "cremerie"
    EPICERIE = "epicerie"
    CONSERVES = "conserves"
    SURGELES = "surgeles"
    BOULANGERIE = "boulangerie"
    AUCUN = "aucun"
    """Ne s'achète pas (eau du robinet) : absent de la liste de courses."""


class Regime(StrEnum):
    """Étiquettes de régime d'un ingrédient (exclusions "Je ne mange pas" de l'appli)."""

    VIANDE = "viande"
    VOLAILLE = "volaille"
    PORC = "porc"
    POISSON = "poisson"
    FRUITS_DE_MER = "fruits_de_mer"
    OEUF = "oeuf"
    PRODUIT_LAITIER = "produit_laitier"


class Allergene(StrEnum):
    """Les 14 allergènes de l'annexe II du règlement (UE) 1169/2011."""

    GLUTEN = "gluten"
    CRUSTACES = "crustaces"
    OEUFS = "oeufs"
    POISSONS = "poissons"
    ARACHIDES = "arachides"
    SOJA = "soja"
    LAIT = "lait"
    FRUITS_A_COQUE = "fruits_a_coque"
    CELERI = "celeri"
    MOUTARDE = "moutarde"
    SESAME = "sesame"
    SULFITES = "sulfites"
    LUPIN = "lupin"
    MOLLUSQUES = "mollusques"


class Unite(StrEnum):
    GRAMME = "g"
    PIECE = "piece"


@dataclass(frozen=True)
class Ingredient:
    """Entrée du référentiel : relie un ingrédient de recette à un aliment Ciqual."""

    id: str
    nom: str
    code_ciqual: int | None
    """None tant que l'ingrédient n'est pas relié à Ciqual : ses recettes sont rejetées."""
    nova: int
    exception_nova4: str | None
    rayon: Rayon
    fruit_legume_legumineuse: bool
    viande_rouge: bool
    quantite_min_g: float
    quantite_max_g: float
    poids_piece_g: float | None
    """Masse utile d'une pièce, dans l'état du code Ciqual (contenu d'un oeuf, jus d'un
    citron, chair d'un avocat), pour les quantités en pièces."""
    code_ciqual_cuit: int | None
    """Aliment Ciqual cuit correspondant : le rendement de cuisson (masse cuite / masse
    à l'achat) en est calculé, à matière sèche constante. None : rendement 1."""
    approximation: str | None
    """Renseigné quand l'aliment Ciqual n'est qu'un équivalent proche de l'ingrédient."""
    absences_a_zero: Mapping[str, str]
    """Nutriment négatif absent de Ciqual compté 0 pour cet aliment -> justification."""
    prix_kg_plausible: tuple[float, float] | None = None
    """Fourchette (min, max) en euros par kg tel que compté dans les recettes, saisie à
    la main : un prix qui en sort est signalé dans le rapport."""
    nom_piece: tuple[str, str] | None = None
    """(singulier, pluriel) d'une pièce, unité naturelle comprise ("gousse d'ail") :
    affichage des quantités en pièces dans l'appli. Obligatoire avec `poids_piece_g`."""
    source_poids_piece: str | None = None
    """D'où vient `poids_piece_g` ; obligatoire avec lui, interdit sans."""
    regimes: tuple[Regime, ...] = ()
    """Étiquettes de régime, triées ; vide : aucune (produit végétal)."""
    allergenes: tuple[Allergene, ...] = ()
    """Allergènes du règlement 1169/2011 présents comme ingrédient (traces non comptées)."""
    justification_etiquettes: str | None = None
    """D'où viennent les étiquettes ; obligatoire hors produit frais brut."""
    placard: bool = False
    """Fond de placard (sel, huile, épices, sauce soja, bouillon) : listé à part dans
    les courses, "à vérifier", sans quantité ; son coût reste compté."""
    g_par_cuillere_a_cafe: float | None = None
    """Masse d'une cuillère à café rase (5 ml), pour afficher les petites quantités en
    mesures ménagères ; None : densité de l'eau, approximation signalée."""
    source_cuillere: str | None = None
    """D'où vient `g_par_cuillere_a_cafe` ; obligatoire avec lui, interdit sans."""


@dataclass(frozen=True)
class LigneIngredient:
    """Ingrédient d'une recette pour 1 portion, dans l'état d'achat (cru, sec...),
    le même que celui de l'aliment Ciqual associé."""

    ingredient: str
    quantite: float
    unite: Unite
    preparation: str | None
    dans_le_liquide: bool = False
    """Cuit dans un liquide listé dans la recette (eau, bouillon) : l'eau absorbée ou
    perdue reste dans le plat, le rendement de cuisson ne s'applique pas."""


@dataclass(frozen=True)
class Etape:
    texte: str
    duree_min: int | None = None
    """Durée de l'étape quand elle n'est pas faite pendant une autre ("pendant ce
    temps...") : la somme des durées se compare au temps total de la recette."""


@dataclass(frozen=True)
class Recette:
    id: str
    nom: str
    resume: str
    cuisine: Cuisine
    type_plat: TypePlat
    temps_preparation_min: int
    temps_cuisson_min: int
    equipement: tuple[Equipement, ...]
    ingredients: tuple[LigneIngredient, ...]
    etapes: tuple[Etape, ...]
    astuce: str | None = None

    @property
    def temps_total_min(self) -> int:
        return self.temps_preparation_min + self.temps_cuisson_min


@dataclass(frozen=True)
class Nutriments:
    """Valeurs nutritionnelles pour une masse donnée (100 g d'aliment ou une portion).
    `None` pour un nutriment facultatif absent de Ciqual (affiché "n.d.")."""

    energie_kj: float
    energie_kcal: float | None
    proteines_g: float
    glucides_g: float | None
    sucres_g: float
    lipides_g: float | None
    ag_satures_g: float
    fibres_g: float
    sel_g: float

    def en_dict(self) -> dict[str, float | None]:
        return {champ.name: getattr(self, champ.name) for champ in fields(self)}


CHAMPS_NUTRIMENTS: tuple[str, ...] = tuple(champ.name for champ in fields(Nutriments))
# Composantes négatives du Nutri-Score : absentes de Ciqual -> rejet, sauf
# déclaration `absences_a_zero` justifiée dans le référentiel.
NUTRIMENTS_NEGATIFS: tuple[str, ...] = ("energie_kj", "sucres_g", "ag_satures_g", "sel_g")
# Composantes positives : absentes -> comptées 0 (prudent : le score ne peut que baisser).
NUTRIMENTS_POSITIFS: tuple[str, ...] = ("fibres_g", "proteines_g")
# Affichage seulement : absents -> None.
NUTRIMENTS_FACULTATIFS: tuple[str, ...] = ("energie_kcal", "glucides_g", "lipides_g")


@dataclass(frozen=True)
class AlimentCiqual:
    """Aliment de la table Ciqual. Clés de `pour_100g` : `CHAMPS_NUTRIMENTS`.
    `None` signifie que la valeur est absente de Ciqual."""

    nom: str
    pour_100g: Mapping[str, float | None]
    energie_calculee: bool = False
    """Énergie absente de Ciqual, calculée depuis les macronutriments (règlement UE)."""
    eau_g: float | None = None
    """Teneur en eau (g/100 g) : sert au rendement de cuisson, pas au Nutri-Score."""


class LettreNutriscore(StrEnum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"


@dataclass(frozen=True)
class ResultatNutriscore:
    """`points` : points par composante ; `points_positifs` les compte tous,
    même quand les protéines sont exclues du score (>= 11 points négatifs)."""

    points: Mapping[str, int]
    points_negatifs: int
    points_positifs: int
    score: int
    lettre: LettreNutriscore


@dataclass(frozen=True)
class ProfilNutritionnel:
    """Nutriments d'une recette calculés depuis Ciqual."""

    masse_crue_g: float
    """Somme des ingrédients à l'achat."""
    masse_plat_g: float
    """Masse estimée du plat cuit (rendements de cuisson), base du "pour 100 g"."""
    par_portion: Nutriments
    pour_100g: Nutriments
    part_flv_pct: float
    avertissements: list[str]


@dataclass(frozen=True)
class RecetteValidee:
    """`avertissements` : points à relire qui ne justifient pas un rejet."""

    recette: Recette
    profil: ProfilNutritionnel
    nutriscore: ResultatNutriscore
    avertissements: list[str]


@dataclass(frozen=True)
class Rejet:
    """Recette rejetée : `motifs` liste toutes les raisons, jamais corrigées en silence."""

    recette_id: str
    motifs: list[str]
    avertissements: list[str]
