"""Evaluación de ``opening_hours`` (OSM) para el filtro "abierto ahora" (RF-04).

Soporta el subconjunto que cubre la gran mayoría de POIs urbanos:

    24/7
    Mo-Fr 08:00-20:00; Sa 09:00-14:00; Su off
    Mo,We,Fr 10:00-14:00,16:00-20:00
    Tu-Su 20:00-02:00            (horario que cruza medianoche)
    08:00-18:00                  (sin días = todos los días)

Reglas posteriores sobrescriben a las anteriores para los días que mencionan (semántica OSM).
Cualquier construcción no soportada (PH, meses, sunrise, comentarios…) devuelve ``None``
— "desconocido" — en lugar de adivinar: preferimos no filtrar a filtrar mal.
"""

from __future__ import annotations

import re
from datetime import datetime

DAYS = ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")
_DAY_IDX = {d: i for i, d in enumerate(DAYS)}
_TIME_RANGE = re.compile(r"^(\d{1,2}):(\d{2})-(\d{1,2}):(\d{2})$")
_DAY_TOKEN = re.compile(r"^(Mo|Tu|We|Th|Fr|Sa|Su)(?:-(Mo|Tu|We|Th|Fr|Sa|Su))?$")

Schedule = dict[int, list[tuple[int, int]]]  # día → [(inicio_min, fin_min)] fin puede ser >1440


class UnsupportedSyntax(ValueError):
    pass


def parse(spec: str) -> Schedule:
    spec = spec.strip()
    if spec == "24/7":
        return {d: [(0, 1440)] for d in range(7)}
    schedule: Schedule = {d: [] for d in range(7)}
    for raw_rule in filter(None, (r.strip() for r in spec.split(";"))):
        days, times = _split_rule(raw_rule)
        for d in days:
            schedule[d] = times  # sobrescritura por regla posterior
    return schedule


def is_open(spec: str | None, at: datetime) -> bool | None:
    """``True``/``False`` si se puede determinar; ``None`` si no hay dato o no se entiende."""
    if not spec:
        return None
    try:
        schedule = parse(spec)
    except UnsupportedSyntax:
        return None
    day, minute = at.weekday(), at.hour * 60 + at.minute
    if any(start <= minute < end for start, end in schedule[day]):
        return True
    yesterday = (day - 1) % 7
    return any(end > 1440 and minute < end - 1440 for _, end in schedule[yesterday])


def _split_rule(rule: str) -> tuple[list[int], list[tuple[int, int]]]:
    parts = rule.split(None, 1)
    if len(parts) == 2 and _looks_like_days(parts[0]):
        days, rest = _parse_days(parts[0]), parts[1].strip()
    elif _looks_like_days(parts[0]) and len(parts) == 1:
        raise UnsupportedSyntax(rule)  # días sin horario: ambiguo
    else:
        days, rest = list(range(7)), rule
    if rest.lower() in {"off", "closed"}:
        return days, []
    return days, [_parse_time_range(t.strip()) for t in rest.split(",")]


def _looks_like_days(token: str) -> bool:
    return all(_DAY_TOKEN.match(t) for t in token.split(","))


def _parse_days(token: str) -> list[int]:
    out: list[int] = []
    for piece in token.split(","):
        m = _DAY_TOKEN.match(piece)
        if not m:
            raise UnsupportedSyntax(token)
        start = _DAY_IDX[m.group(1)]
        end = _DAY_IDX[m.group(2)] if m.group(2) else start
        span = (end - start) % 7
        out.extend((start + i) % 7 for i in range(span + 1))
    return out


def _parse_time_range(token: str) -> tuple[int, int]:
    m = _TIME_RANGE.match(token)
    if not m:
        raise UnsupportedSyntax(token)
    h1, m1, h2, m2 = (int(g) for g in m.groups())
    start, end = h1 * 60 + m1, h2 * 60 + m2
    if end <= start:
        end += 1440  # cruza medianoche
    return start, end


def closes_at(spec: str | None, at: datetime) -> str | None:
    """Hora de cierre ("21:00") del tramo abierto en ``at``; ``None`` si no aplica o 24/7."""
    if not spec or spec.strip() == "24/7":
        return None
    try:
        schedule = parse(spec)
    except UnsupportedSyntax:
        return None
    day, minute = at.weekday(), at.hour * 60 + at.minute
    ends = [end for start, end in schedule[day] if start <= minute < end]
    ends += [end - 1440 for _, end in schedule[(day - 1) % 7] if end > 1440 and minute < end - 1440]
    if not ends:
        return None
    end = max(ends) % 1440
    return f"{end // 60:02d}:{end % 60:02d}"
