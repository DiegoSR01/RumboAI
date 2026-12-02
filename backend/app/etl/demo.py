"""Generador determinista de POIs de demostración en formato Overpass JSON.

Permite levantar el sistema completo (y correr pruebas de integración) sin red.
Los lugares son **ficticios**: nombres y atributos inventados, ubicados alrededor del
centro de Toluca. Incluye a propósito una cadena repetida (para ver MMR en acción) y un
duplicado nodo/way (para ver la deduplicación RN-07).
"""

from __future__ import annotations

import math
import random
from typing import Any

CENTER = (19.2925, -99.6569)

_TEMPLATES: tuple[tuple[str, dict[str, str]], ...] = (
    (
        "Café Nevado",
        {
            "amenity": "cafe",
            "cuisine": "coffee_shop",
            "internet_access": "wlan",
            "outdoor_seating": "yes",
            "opening_hours": "Mo-Su 08:00-21:00",
            "description": "Cafetería tranquila con espresso de grano local y mesas amplias para trabajar.",
        },
    ),
    (
        "La Taza Silenciosa",
        {
            "amenity": "cafe",
            "cuisine": "coffee_shop",
            "internet_access": "wlan",
            "opening_hours": "Mo-Fr 07:00-20:00; Sa 09:00-14:00",
            "description": "Espacio silencioso, enchufes en cada mesa y café de especialidad.",
        },
    ),
    (
        "Pan y Grano",
        {
            "amenity": "cafe",
            "cuisine": "cake;coffee_shop",
            "diet:vegan": "yes",
            "description": "Panadería artesanal con opciones veganas y café filtrado.",
        },
    ),
    (
        "Café Portales",
        {
            "amenity": "cafe",
            "cuisine": "coffee_shop",
            "brand": "Café Portales",
            "outdoor_seating": "yes",
            "opening_hours": "Mo-Su 08:00-22:00",
        },
    ),
    (
        "Taquería El Fogón",
        {
            "amenity": "restaurant",
            "cuisine": "tacos;mexican",
            "takeaway": "yes",
            "opening_hours": "Mo-Su 18:00-02:00",
            "description": "Tacos al pastor y de suadero hasta la madrugada.",
        },
    ),
    (
        "Cocina de la Abuela",
        {
            "amenity": "restaurant",
            "cuisine": "mexican;regional",
            "wheelchair": "yes",
            "opening_hours": "Tu-Su 09:00-18:00",
            "description": "Comida corrida mexiquense, chorizo verde y sopa de médula.",
        },
    ),
    (
        "Verde Raíz",
        {
            "amenity": "restaurant",
            "cuisine": "vegan",
            "diet:vegan": "only",
            "diet:gluten_free": "yes",
            "internet_access": "wlan",
            "description": "Restaurante 100 % vegetal con bowls y menú sin gluten.",
        },
    ),
    (
        "Trattoria Volcán",
        {
            "amenity": "restaurant",
            "cuisine": "italian;pizza",
            "outdoor_seating": "yes",
            "opening_hours": "Mo-Su 13:00-23:00",
            "description": "Pasta fresca y pizza al horno de leña con terraza.",
        },
    ),
    (
        "Sushi Matlatzinca",
        {"amenity": "restaurant", "cuisine": "japanese;sushi", "delivery": "yes"},
    ),
    (
        "Burger Patio",
        {"amenity": "fast_food", "cuisine": "burger", "takeaway": "yes", "delivery": "yes"},
    ),
    ("Mariscos Lerma", {"amenity": "restaurant", "cuisine": "seafood", "wheelchair": "no"}),
    (
        "Cantina La Ronda",
        {
            "amenity": "bar",
            "opening_hours": "Mo-Sa 17:00-01:00",
            "description": "Cantina tradicional con botanas y música en vivo los viernes.",
        },
    ),
    (
        "Mezcalería Bruma",
        {
            "amenity": "bar",
            "outdoor_seating": "yes",
            "description": "Barra de mezcales artesanales en ambiente animado.",
        },
    ),
    (
        "Museo de Arte Contemporáneo del Valle",
        {
            "tourism": "museum",
            "museum": "art",
            "wheelchair": "yes",
            "opening_hours": "Tu-Su 10:00-18:00",
            "description": "Colección de arte contemporáneo y exposiciones temporales de artistas mexiquenses.",
        },
    ),
    (
        "Museo de Historia Regional",
        {
            "tourism": "museum",
            "museum": "history",
            "opening_hours": "Tu-Su 10:00-17:00",
            "description": "Recorrido por la historia del valle desde la época matlatzinca hasta la Independencia.",
        },
    ),
    (
        "Museo de Ciencia Interactiva",
        {
            "tourism": "museum",
            "museum": "science",
            "wheelchair": "yes",
            "description": "Museo interactivo de ciencia para toda la familia.",
        },
    ),
    (
        "Galería Luz Norte",
        {"tourism": "gallery", "description": "Galería independiente de fotografía."},
    ),
    (
        "Jardín Botánico Demo",
        {
            "leisure": "garden",
            "wheelchair": "yes",
            "description": "Jardín con vitrales y especies endémicas, ideal para pasear.",
        },
    ),
    ("Parque Alameda Demo", {"leisure": "park", "dog": "yes"}),
    (
        "Mirador del Cerro",
        {"tourism": "viewpoint", "description": "Vista panorámica del valle y del volcán."},
    ),
    (
        "Templo del Carmen Demo",
        {"historic": "church", "description": "Templo del siglo XVIII con fachada barroca."},
    ),
)

_CHAIN = ("Café Portales", 4)  # 4 sucursales extra de la misma marca → MMR


def _point(rng: random.Random, max_m: float) -> tuple[float, float]:
    dist = rng.uniform(80, max_m)
    angle = rng.uniform(0, 2 * math.pi)
    dlat = dist * math.cos(angle) / 111_320
    dlon = dist * math.sin(angle) / (111_320 * math.cos(math.radians(CENTER[0])))
    return round(CENTER[0] + dlat, 6), round(CENTER[1] + dlon, 6)


def demo_elements(seed: int = 7, max_m: float = 3500) -> list[dict[str, Any]]:
    rng = random.Random(seed)  # noqa: S311 — datos de demo, no criptografía
    elements: list[dict[str, Any]] = []
    next_id = 9_000_000_000

    def add(
        name: str,
        tags: dict[str, str],
        el_type: str = "node",
        at: tuple[float, float] | None = None,
    ) -> tuple[float, float]:
        nonlocal next_id
        next_id += 1
        lat, lon = at or _point(rng, max_m)
        el: dict[str, Any] = {"type": el_type, "id": next_id, "tags": {"name": name, **tags}}
        if el_type == "node":
            el.update(lat=lat, lon=lon)
        else:
            el["center"] = {"lat": lat, "lon": lon}
        elements.append(el)
        return lat, lon

    for name, tags in _TEMPLATES:
        add(name, tags)

    chain_name, branches = _CHAIN
    chain_tags = dict(next(t for n, t in _TEMPLATES if n == chain_name))
    for i in range(branches):
        add(f"{chain_name} Sucursal {i + 1}", chain_tags)

    # Duplicado: el mismo museo mapeado como way a ~10 m con nombre ligeramente distinto.
    museum = next(e for e in elements if e["tags"]["name"] == "Museo de Historia Regional")
    add(
        "Museo de Historia Regional.",
        {"tourism": "museum"},
        "way",
        (museum["lat"] + 0.00009, museum["lon"]),
    )
    return elements
