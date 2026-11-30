"""Modèles de données du pipeline : recettes, ingrédients du référentiel, nutriments."""

from dataclasses import dataclass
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


@dataclass(frozen=True)
class Ingredient:
    """Entrée du référentiel : relie un ingrédient de recette à un aliment Ciqual."""

    id: str
    nom: str
    code_ciqual: int
    nova: int
    exception_nova4: str | None
    rayon: Rayon
    fruit_legume_legumineuse: bool
    viande_rouge: bool
    quantite_min_g: float
    quantite_max_g: float


@dataclass(frozen=True)
class LigneIngredient:
    """Ingrédient d'une recette, en grammes de partie comestible pour 1 portion,
    dans l'état (cru ou cuit) de l'aliment Ciqual associé."""

    ingredient: str
    quantite_g: float
    preparation: str | None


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
    etapes: tuple[str, ...]

    @property
    def temps_total_min(self) -> int:
        return self.temps_preparation_min + self.temps_cuisson_min


@dataclass(frozen=True)
class Nutriments:
    """Valeurs nutritionnelles pour une masse donnée (100 g d'aliment ou une portion)."""

    energie_kj: float
    energie_kcal: float
    proteines_g: float
    glucides_g: float
    sucres_g: float
    lipides_g: float
    ag_satures_g: float
    fibres_g: float
    sel_g: float
