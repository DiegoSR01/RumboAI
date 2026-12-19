from __future__ import annotations

from datetime import datetime

import pytest

from app.domain.opening_hours import closes_at, is_open

# 2026-12-07 es lunes
MON_10 = datetime(2026, 12, 7, 10, 0)
MON_22 = datetime(2026, 12, 7, 22, 0)
SAT_15 = datetime(2026, 12, 12, 15, 0)
SUN_10 = datetime(2026, 12, 13, 10, 0)
TUE_01 = datetime(2026, 12, 8, 1, 0)


@pytest.mark.parametrize(
    ("spec", "at", "expected"),
    [
        ("24/7", MON_22, True),
        ("Mo-Fr 08:00-20:00", MON_10, True),
        ("Mo-Fr 08:00-20:00", MON_22, False),
        ("Mo-Fr 08:00-20:00; Sa 09:00-14:00", SAT_15, False),
        ("Mo-Su 09:00-14:00; Su off", SUN_10, False),
        ("Mo,We,Fr 10:00-14:00,16:00-20:00", MON_10, True),
        ("Mo-Su 20:00-02:00", TUE_01, True),  # horario del lunes que cruza medianoche
        ("Tu-Su 20:00-02:00", TUE_01, False),  # el lunes no abrió
        ("Sa-Mo 10:00-12:00", MON_10, True),  # rango de días que envuelve la semana
        ("08:00-18:00", SUN_10, True),
    ],
)
def test_supported_syntax(spec: str, at: datetime, expected: bool) -> None:
    assert is_open(spec, at) is expected


@pytest.mark.parametrize("spec", ["Mo-Fr 08:00-20:00; PH off", "sunrise-sunset", "Mo-Fr", "", None])
def test_unknown_returns_none(spec: str | None) -> None:
    assert is_open(spec, MON_10) is None


@pytest.mark.parametrize(
    ("spec", "at", "expected"),
    [
        ("Mo-Fr 08:00-20:00", MON_10, "20:00"),
        ("Mo-Su 20:00-02:00", TUE_01, "02:00"),
        ("Mo-Su 20:00-02:00", MON_22, "02:00"),
        ("24/7", MON_10, None),
        ("Mo-Fr 08:00-20:00", MON_22, None),
        ("sunrise-sunset", MON_10, None),
    ],
)
def test_closes_at(spec: str, at: datetime, expected: str | None) -> None:
    assert closes_at(spec, at) == expected
