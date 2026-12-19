"""Normalización de elementos OSM (Overpass JSON) al modelo de lugar de RumboAI."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from app.domain.models import PlaceRecord
from app.domain.taxonomy import Category, tag

log = logging.getLogger(__name__)

_OSM_TYPE_CODE = {"node": 1, "way": 2, "relation": 3}
_YES = {"yes", "only", "limited", "designated"}

# (clave OSM, valor OSM) → categoría
_CATEGORY_RULES: tuple[tuple[str, frozenset[str], Category], ...] = (
    ("amenity", frozenset({"restaurant", "fast_food", "food_court"}), Category.RESTAURANT),
    ("amenity", frozenset({"cafe", "ice_cream"}), Category.CAFE),
    ("amenity", frozenset({"bar", "pub", "biergarten", "nightclub"}), Category.BAR),
    ("tourism", frozenset({"museum"}), Category.MUSEUM),
    ("tourism", frozenset({"gallery"}), Category.GALLERY),
    ("amenity", frozenset({"arts_centre"}), Category.GALLERY),
    ("amenity", frozenset({"theatre", "cinema"}), Category.ENTERTAINMENT),
    ("amenity", frozenset({"marketplace"}), Category.MARKET),
    (
        "tourism",
        frozenset({"attraction", "viewpoint", "zoo", "aquarium", "theme_park"}),
        Category.ATTRACTION,
    ),
    (
        "historic",
        frozenset({"monument", "castle", "church", "archaeological_site", "ruins"}),
        Category.ATTRACTION,
    ),
    ("leisure", frozenset({"park", "garden", "nature_reserve"}), Category.PARK),
    ("natural", frozenset({"beach"}), Category.PARK),
)

# Selectores Overpass derivados de las mismas reglas (una sola fuente de verdad).
OSM_SELECTORS: tuple[str, ...] = tuple(
    f'["{key}"~"^({"|".join(sorted(values))})$"]'
    for key in dict.fromkeys(k for k, _, _ in _CATEGORY_RULES)
    for values in [frozenset().union(*(v for k2, v, _ in _CATEGORY_RULES if k2 == key))]
)

# Señales OSM booleanas → etiqueta de amenidad
_AMENITY_TAGS: dict[str, str] = {
    "outdoor_seating": "outdoor_seating",
    "wheelchair": "wheelchair",
    "takeaway": "takeaway",
    "delivery": "delivery",
    "air_conditioning": "air_conditioning",
    "dog": "dog_friendly",
}
_WIFI_VALUES = {"wlan", "yes", "wifi", "public"}
_DIETS = ("vegan", "vegetarian", "gluten_free", "halal", "kosher")

_MUSEUM_INTEREST = {
    "history": "history", "art": "art", "archaeological": "history", "science": "science",
    "technology": "science", "local": "history", "military": "history", "nature": "nature",
}  # fmt: skip
_LOCAL_CUISINES = {"mexican", "regional", "tacos"}

# Claves OSM que conservamos en metadata (todo lo demás se descarta).
_KEPT_KEYS = ("opening_hours", "wheelchair", "outdoor_seating", "takeaway", "delivery")


def encode_osm_id(osm_type: str, osm_id: int) -> int:
    """Codificación reversible ``id·10 + tipo`` para que nodos y ways no colisionen."""
    return osm_id * 10 + _OSM_TYPE_CODE[osm_type]


def classify(tags: Mapping[str, str]) -> Category | None:
    for key, values, category in _CATEGORY_RULES:
        if tags.get(key) in values:
            return category
    return None


def normalize_element(el: Mapping[str, Any]) -> PlaceRecord | None:
    tags: Mapping[str, str] = el.get("tags") or {}
    name = (tags.get("name") or "").strip()
    category = classify(tags)
    coords = _coords(el)
    if not name or category is None or coords is None or el.get("type") not in _OSM_TYPE_CODE:
        return None

    cuisines = _split_multi(tags.get("cuisine"))
    return PlaceRecord(
        osm_id=encode_osm_id(el["type"], int(el["id"])),
        name=name[:255],
        category=category.value,
        lat=coords[0],
        lon=coords[1],
        subcategory=_subcategory(category, tags, cuisines),
        brand=tags.get("brand") or None,
        address=_address(tags),
        description=(tags.get("description") or "").strip() or None,
        tags=tuple(sorted(_derive_tags(category, tags, cuisines))),
        metadata=_metadata(tags, cuisines),
    )


def normalize_elements(elements: Iterable[Mapping[str, Any]]) -> list[PlaceRecord]:
    out = [p for el in elements if (p := normalize_element(el)) is not None]
    log.info("normalized elements", extra={"kept": len(out)})
    return out


# ---------------------------------------------------------------------------


def _coords(el: Mapping[str, Any]) -> tuple[float, float] | None:
    if "lat" in el and "lon" in el:
        return float(el["lat"]), float(el["lon"])
    center = el.get("center")
    if center:
        return float(center["lat"]), float(center["lon"])
    return None


def _split_multi(value: str | None) -> list[str]:
    if not value:
        return []
    return [v.strip().lower().replace(" ", "_") for v in value.split(";") if v.strip()]


def _subcategory(category: Category, tags: Mapping[str, str], cuisines: list[str]) -> str | None:
    if category in (Category.RESTAURANT, Category.CAFE, Category.BAR):
        if cuisines:
            return cuisines[0]
        return tags.get("amenity") if tags.get("amenity") != category.value else None
    if category is Category.MUSEUM:
        return tags.get("museum")
    if category is Category.ATTRACTION:
        return tags.get("historic") or tags.get("tourism")
    if category in (Category.ENTERTAINMENT, Category.MARKET):
        return tags.get("amenity")
    if category is Category.PARK:
        return tags.get("leisure") or tags.get("natural")
    return None


def _derive_tags(category: Category, tags: Mapping[str, str], cuisines: list[str]) -> set[str]:
    out = {tag("category", category.value)}
    out.update(tag("cuisine", c) for c in cuisines)
    out.update(tag("diet", d) for d in _DIETS if tags.get(f"diet:{d}") in _YES)
    out.update(tag("amenity", a) for k, a in _AMENITY_TAGS.items() if tags.get(k) in _YES)
    if tags.get("internet_access") in _WIFI_VALUES:
        out.add(tag("amenity", "wifi"))
    out.update(tag("interest", i) for i in _interests(category, tags, cuisines))
    return out


def _interests(category: Category, tags: Mapping[str, str], cuisines: list[str]) -> set[str]:
    match category:
        case Category.MUSEUM:
            interest = _MUSEUM_INTEREST.get(tags.get("museum", ""), "history")
            return {interest}
        case Category.GALLERY:
            return {"art"}
        case Category.PARK:
            return {"nature", "family"}
        case Category.ENTERTAINMENT:
            return {"art"}
        case Category.MARKET:
            return {"local_food"}
        case Category.CAFE:
            return {"coffee"}
        case Category.BAR:
            return {"nightlife"}
        case Category.ATTRACTION:
            if tags.get("historic"):
                return {"history", "architecture"}
            if tags.get("tourism") in {"zoo", "aquarium", "theme_park"}:
                return {"family"}
            return {"nature"} if tags.get("tourism") == "viewpoint" else set()
        case Category.RESTAURANT:
            return {"local_food"} if _LOCAL_CUISINES & set(cuisines) else set()
    return set()


def _address(tags: Mapping[str, str]) -> str | None:
    street = " ".join(filter(None, (tags.get("addr:street"), tags.get("addr:housenumber"))))
    parts = [street, tags.get("addr:suburb"), tags.get("addr:city")]
    joined = ", ".join(p for p in parts if p)
    return joined or None


def _metadata(tags: Mapping[str, str], cuisines: list[str]) -> dict[str, Any]:
    md: dict[str, Any] = {k: tags[k] for k in _KEPT_KEYS if tags.get(k)}
    website = tags.get("website") or tags.get("contact:website")
    phone = tags.get("phone") or tags.get("contact:phone")
    if website:
        md["website"] = website
    if phone:
        md["phone"] = phone
    if cuisines:
        md["cuisine"] = cuisines
    if tags.get("internet_access"):
        md["wifi"] = tags["internet_access"] in _WIFI_VALUES
    diets = {d: tags[f"diet:{d}"] for d in _DIETS if tags.get(f"diet:{d}")}
    if diets:
        md["diet"] = diets
    for key in ("wikidata", "wikipedia"):
        if tags.get(key):
            md[key] = tags[key]
    return md
