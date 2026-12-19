"""Comprensión de intención: texto libre (es/en) → señales estructuradas.

"cita romántica con terraza", "cheap tacos open now" o "café para trabajar" se traducen a
etiquetas de la taxonomía (categoría, cocina, dieta, amenidad, interés), presupuesto y la
pista "abierto ahora". Las etiquetas entran a S_afinidad como deseos **suaves** (nunca
filtros duros), de modo que la relevancia no depende sólo del modelo de embeddings.

Las reglas son prefijos de palabra sobre texto sin acentos: "cafeter" cubre cafetería y
cafeterías; "museum" cubre museums. Ampliar el vocabulario = añadir una fila.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Final

from app.domain.taxonomy import tag, tag_label_es


@dataclass(frozen=True, slots=True)
class Intent:
    tags: frozenset[str] = frozenset()
    budget_level: int | None = None
    open_now: bool = False

    @property
    def labels(self) -> list[str]:
        """Etiquetas legibles para mostrar al usuario qué se entendió."""
        return sorted({tag_label_es(t) for t in self.tags})


# (prefijos de palabra, etiquetas) — sin acentos y en minúsculas.
_RULES: Final[tuple[tuple[tuple[str, ...], tuple[str, ...]], ...]] = (
    # Categorías
    (
        ("cafe", "cafeter", "coffee", "espresso", "capuch", "cappucc", "latte"),
        (tag("category", "cafe"), tag("interest", "coffee")),
    ),
    (
        (
            "comer ",
            "comida",
            "food",
            "eat",
            "cenar",
            "cena",
            "dinner",
            "almorz",
            "lunch",
            "restaurant",
            "restoran",
        ),
        (tag("category", "restaurant"),),
    ),
    (
        ("desayun", "breakfast", "brunch"),
        (tag("category", "cafe"), tag("category", "restaurant"), tag("cuisine", "breakfast")),
    ),
    (
        (
            "bar ",
            "bares",
            "cervez",
            "beer",
            "chela",
            "coctel",
            "cocktail",
            "mezcal",
            "vino",
            "wine",
            "pub ",
            "pubs",
            "copas",
            "drinks",
        ),
        (tag("category", "bar"), tag("interest", "nightlife")),
    ),
    (
        ("antro", "club", "fiesta", "party", "bailar", "dance", "noche", "night"),
        (tag("category", "bar"), tag("interest", "nightlife")),
    ),
    (("muse", "museum", "exposic", "exhibit"), (tag("category", "museum"),)),
    (
        ("arte ", "art ", "galer", "gallery", "pintur", "painting"),
        (tag("category", "gallery"), tag("interest", "art")),
    ),
    (
        (
            "histor",
            "colonial",
            "ruina",
            "ruins",
            "monument",
            "castill",
            "castle",
            "iglesia",
            "church",
            "templo",
            "temple",
            "catedral",
            "cathedral",
        ),
        (tag("interest", "history"), tag("category", "attraction")),
    ),
    (("arquitect", "architecture"), (tag("interest", "architecture"),)),
    (
        (
            "parque",
            "park ",
            "parks",
            "naturalez",
            "nature",
            "jardin",
            "garden",
            "bosque",
            "forest",
            "playa",
            "beach",
            "caminar",
            "walk",
            "pasear",
            "senderismo",
            "hiking",
        ),
        (tag("category", "park"), tag("interest", "nature")),
    ),
    (
        ("mirador", "viewpoint", "vista", "view", "atardecer", "sunset"),
        (tag("category", "attraction"), tag("interest", "nature")),
    ),
    (
        (
            "teatro",
            "theatre",
            "theater",
            "cine",
            "cinema",
            "pelicul",
            "movie",
            "concierto",
            "concert",
            "show",
            "espectacul",
            "musical",
        ),
        (tag("category", "entertainment"),),
    ),
    (
        ("mercado", "market", "tianguis", "bazar", "bazaar"),
        (tag("category", "market"), tag("interest", "local_food")),
    ),
    (
        ("zoo", "zoologic", "acuario", "aquarium", "diversiones", "amusement"),
        (tag("category", "attraction"), tag("interest", "family")),
    ),
    (
        ("turist", "tourist", "sightseeing", "visitar", "conocer", "imperdible", "must"),
        (tag("category", "attraction"),),
    ),
    # Situaciones
    (
        ("trabaj", "laptop", "estudi", "work", "study", "cowork", "remote"),
        (tag("amenity", "wifi"), tag("interest", "work_friendly")),
    ),
    (("wifi", "internet", "enchuf"), (tag("amenity", "wifi"),)),
    (
        ("famil", "nino", "ninos", "kids", "children", "child", "infantil"),
        (tag("interest", "family"),),
    ),
    (
        ("romant", "cita", "date", "aniversar", "pareja", "couple"),
        (tag("category", "restaurant"), tag("category", "bar")),
    ),
    (
        ("tipic", "local", "tradicion", "autentic", "authentic", "regional", "casera", "homemade"),
        (tag("interest", "local_food"),),
    ),
    (("terraza", "terrace", "patio", "outdoor", "airelibre"), (tag("amenity", "outdoor_seating"),)),
    (("accesib", "wheelchair", "silla de ruedas"), (tag("amenity", "wheelchair"),)),
    (("perro", "mascota", "pet ", "pets", "dog"), (tag("amenity", "dog_friendly"),)),
    (("para llevar", "takeaway", "take away", "to go"), (tag("amenity", "takeaway"),)),
    # Cocinas y dietas
    (
        ("taco", "taquer"),
        (tag("cuisine", "tacos"), tag("cuisine", "mexican"), tag("category", "restaurant")),
    ),
    (("mexican",), (tag("cuisine", "mexican"), tag("category", "restaurant"))),
    (("pizza",), (tag("cuisine", "pizza"), tag("category", "restaurant"))),
    (("italian", "pasta"), (tag("cuisine", "italian"), tag("category", "restaurant"))),
    (
        ("sushi",),
        (tag("cuisine", "sushi"), tag("cuisine", "japanese"), tag("category", "restaurant")),
    ),
    (
        ("japon", "japanese", "ramen"),
        (tag("cuisine", "japanese"), tag("cuisine", "ramen"), tag("category", "restaurant")),
    ),
    (("china", "chino", "chinese"), (tag("cuisine", "chinese"), tag("category", "restaurant"))),
    (("hamburg", "burger"), (tag("cuisine", "burger"), tag("category", "restaurant"))),
    (
        ("marisc", "seafood", "pescad", "fish", "ceviche"),
        (tag("cuisine", "seafood"), tag("category", "restaurant")),
    ),
    (("vegan",), (tag("diet", "vegan"), tag("cuisine", "vegan"))),
    (("vegetarian",), (tag("diet", "vegetarian"), tag("cuisine", "vegetarian"))),
    (("sin gluten", "gluten free", "gluten-free", "celiac"), (tag("diet", "gluten_free"),)),
    (
        ("helad", "ice cream", "gelato", "nieve"),
        (tag("cuisine", "ice_cream"), tag("category", "cafe")),
    ),
    (
        ("postre", "pastel", "cake", "dessert", "reposter", "panader", "bakery", "pan dulce"),
        (tag("cuisine", "cake"), tag("category", "cafe")),
    ),
    (
        ("indian", "india ", "hindu", "curry"),
        (tag("cuisine", "indian"), tag("category", "restaurant")),
    ),
    (("thai", "tailandes"), (tag("cuisine", "thai"), tag("category", "restaurant"))),
    (("corean", "korean"), (tag("cuisine", "korean"), tag("category", "restaurant"))),
    (("peruan", "peruvian"), (tag("cuisine", "peruvian"), tag("category", "restaurant"))),
    (("frances", "french"), (tag("cuisine", "french"), tag("category", "restaurant"))),
    (("griega", "greek"), (tag("cuisine", "greek"), tag("category", "restaurant"))),
    (("pollo", "chicken"), (tag("cuisine", "chicken"), tag("category", "restaurant"))),
    (
        ("corte", "steak", "carne asada", "parrilla", "grill"),
        (tag("cuisine", "steak_house"), tag("category", "restaurant")),
    ),
)

_CHEAP: Final = ("barat", "economic", "cheap", "budget", "low cost", "accesible de precio")
_FANCY: Final = ("lujo", "luxury", "elegant", "fancy", "gourmet", "fine dining", "exclusiv")
_OPEN_NOW: Final = (
    "abierto ahora",
    "abiertos ahora",
    "abierta ahora",
    "abierto ya",
    "ahorita",
    "open now",
    "right now",
    "now open",
)
_ACCENTS = re.compile(r"[^a-z0-9ñ ]+")


def _fold(text: str) -> str:
    ascii_ = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return " " + " ".join(_ACCENTS.sub(" ", ascii_).split()) + " "


def _has(folded: str, prefixes: tuple[str, ...]) -> bool:
    # Prefijo de palabra: " cafe" coincide con "cafeteria" pero no con "descafeinado".
    # Un patrón que termina en espacio ("bar ") exige la palabra completa (no "barato").
    return any(f" {p}" in folded for p in prefixes)


def parse_intent(text: str | None) -> Intent:
    if not text:
        return Intent()
    folded = _fold(text)
    tags: set[str] = set()
    for prefixes, rule_tags in _RULES:
        if _has(folded, prefixes):
            tags.update(rule_tags)
    budget = 1 if _has(folded, _CHEAP) else 3 if _has(folded, _FANCY) else None
    return Intent(tags=frozenset(tags), budget_level=budget, open_now=_has(folded, _OPEN_NOW))
