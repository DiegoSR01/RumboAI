"""Vocabulario controlado del dominio.

Fuente única de verdad para categorías, etiquetas y niveles de presupuesto. La usan:
- el ETL (para derivar etiquetas a partir de tags OSM),
- el motor de scoring (afinidad por grupos de etiquetas),
- la API (catálogo de opciones para el onboarding del frontend).

Las etiquetas viven en *namespaces* ``grupo:valor`` (``cuisine:mexican``, ``diet:vegan``)
para que la afinidad pueda razonar por grupo con semánticas distintas.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final


class Category(StrEnum):
    RESTAURANT = "restaurant"
    CAFE = "cafe"
    BAR = "bar"
    MUSEUM = "museum"
    GALLERY = "gallery"
    ATTRACTION = "attraction"
    PARK = "park"
    ENTERTAINMENT = "entertainment"
    MARKET = "market"


class Budget(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


BUDGET_LEVEL: Final[dict[Budget, int]] = {Budget.LOW: 1, Budget.MEDIUM: 2, Budget.HIGH: 3}

# Etiquetas en español para UI y para textos sintéticos / explicaciones de respaldo.
CATEGORY_LABELS_ES: Final[dict[str, str]] = {
    Category.RESTAURANT: "restaurante",
    Category.CAFE: "cafetería",
    Category.BAR: "bar",
    Category.MUSEUM: "museo",
    Category.GALLERY: "galería",
    Category.ATTRACTION: "atracción",
    Category.PARK: "parque o naturaleza",
    Category.ENTERTAINMENT: "teatro, cine o espectáculo",
    Category.MARKET: "mercado",
}

CUISINE_LABELS_ES: Final[dict[str, str]] = {
    "mexican": "mexicana",
    "regional": "regional",
    "tacos": "tacos",
    "italian": "italiana",
    "pizza": "pizza",
    "japanese": "japonesa",
    "sushi": "sushi",
    "chinese": "china",
    "american": "americana",
    "burger": "hamburguesas",
    "seafood": "mariscos",
    "vegetarian": "vegetariana",
    "vegan": "vegana",
    "coffee_shop": "café de especialidad",
    "cake": "pasteles",
    "ice_cream": "helados",
    "international": "internacional",
    "spanish": "española",
    "argentinian": "argentina",
    "steak_house": "cortes",
    "chicken": "pollo",
    "sandwich": "sándwiches",
    "breakfast": "desayunos",
    "french": "francesa",
    "indian": "india",
    "thai": "tailandesa",
    "korean": "coreana",
    "greek": "griega",
    "peruvian": "peruana",
    "asian": "asiática",
    "ramen": "ramen",
    "noodle": "fideos",
    "kebab": "kebab",
    "bakery": "panadería",
}

DIET_LABELS_ES: Final[dict[str, str]] = {
    "vegan": "opciones veganas",
    "vegetarian": "opciones vegetarianas",
    "gluten_free": "opciones sin gluten",
    "halal": "comida halal",
    "kosher": "comida kosher",
}

AMENITY_LABELS_ES: Final[dict[str, str]] = {
    "wifi": "wifi",
    "outdoor_seating": "terraza",
    "wheelchair": "accesible en silla de ruedas",
    "takeaway": "para llevar",
    "delivery": "entrega a domicilio",
    "air_conditioning": "aire acondicionado",
    "dog_friendly": "pet friendly",
}

INTEREST_LABELS_ES: Final[dict[str, str]] = {
    "history": "historia",
    "art": "arte",
    "science": "ciencia",
    "architecture": "arquitectura",
    "nature": "naturaleza",
    "coffee": "café",
    "nightlife": "vida nocturna",
    "family": "plan familiar",
    "work_friendly": "lugares para trabajar",
    "local_food": "comida local",
}

AMBIENCE_LABELS_ES: Final[dict[str, str]] = {
    "quiet": "ambiente tranquilo",
    "social": "ambiente social y animado",
}

# Semántica de agregación por grupo de etiquetas para S_afinidad:
#  - ANY_OF: basta con que coincida una (quiero "café o museo").
#  - ALL_OF: se mide la fracción cubierta (necesito "vegano Y wifi").
ANY_OF_GROUPS: Final[frozenset[str]] = frozenset({"category", "cuisine", "interest"})
ALL_OF_GROUPS: Final[frozenset[str]] = frozenset({"diet", "amenity"})

_GROUP_LABELS: Final[dict[str, dict[str, str]]] = {
    "category": {str(k): v for k, v in CATEGORY_LABELS_ES.items()},
    "cuisine": CUISINE_LABELS_ES,
    "diet": DIET_LABELS_ES,
    "amenity": AMENITY_LABELS_ES,
    "interest": INTEREST_LABELS_ES,
}


def tag(group: str, value: str) -> str:
    return f"{group}:{value}"


def split_tag(value: str) -> tuple[str, str]:
    group, _, rest = value.partition(":")
    return (group, rest) if rest else ("misc", group)


def tag_label_es(value: str) -> str:
    """Etiqueta legible en español (``diet:vegan`` → ``opciones veganas``)."""
    group, raw = split_tag(value)
    return _GROUP_LABELS.get(group, {}).get(raw, raw.replace("_", " "))
