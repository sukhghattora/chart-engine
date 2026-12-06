"""Vimsottari dasha: mahadasha -> antardasha -> pratyantardasha tree.

Derived from the Moon's nakshatra. The first mahadasha's true start precedes
birth by the elapsed portion of the birth nakshatra; periods chain forward from
there for a full 120-year cycle.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from core import constants as C

DAYS_PER_YEAR = 365.25


@dataclass
class DashaPeriod:
    lord: str
    level: int            # 1 mahadasha, 2 antardasha, 3 pratyantardasha
    start: datetime
    end: datetime
    children: list["DashaPeriod"] = field(default_factory=list)


def _vimsottari_from(start_lord: str):
    order = C.VIMSOTTARI_ORDER
    idx = order.index(start_lord)
    for i in range(len(order)):
        lord = order[(idx + i) % len(order)]
        yield lord, C.VIMSOTTARI_YEARS[lord]


def dasha_balance(moon_longitude: float) -> tuple[str, float, float]:
    """Return (starting mahadasha lord, elapsed years, balance years)."""
    moon_longitude = moon_longitude % 360.0
    nak_index = int(moon_longitude // C.NAKSHATRA_ARC)
    lord = C.NAKSHATRA_LORDS[nak_index]
    offset = moon_longitude - nak_index * C.NAKSHATRA_ARC
    fraction_elapsed = offset / C.NAKSHATRA_ARC
    lord_years = C.VIMSOTTARI_YEARS[lord]
    elapsed = fraction_elapsed * lord_years
    return lord, elapsed, lord_years - elapsed


def _years_to_delta(years: float) -> timedelta:
    return timedelta(days=years * DAYS_PER_YEAR)


def _build_subtree(lord: str, period_years: float, start: datetime, level: int,
                   max_level: int) -> DashaPeriod:
    node = DashaPeriod(lord=lord, level=level, start=start,
                       end=start + _years_to_delta(period_years))
    if level < max_level:
        cursor = start
        for sub_lord, sub_years in _vimsottari_from(lord):
            sub_period_years = period_years * sub_years / C.VIMSOTTARI_TOTAL_YEARS
            child = _build_subtree(sub_lord, sub_period_years, cursor, level + 1, max_level)
            node.children.append(child)
            cursor = child.end
    return node


def vimshottari_tree(moon_longitude: float, birth_dt: datetime,
                     max_level: int = 3) -> list[DashaPeriod]:
    """Full Vimsottari tree to ``max_level`` for one 120-year cycle.

    The first mahadasha's true start = birth - elapsed portion of the nakshatra.

    Periods are fixed lengths of elapsed time, so the chain is built in UTC.
    Python adds a timedelta to a zone-aware datetime in local wall-clock time,
    which would shift every boundary by an hour whenever it lands on the other
    side of a DST change (or a tz rule change) from birth. Boundaries are then
    shown in the birth zone, at whatever UTC offset applies on that date.
    """
    lord, elapsed, _balance = dasha_balance(moon_longitude)
    local_tz = birth_dt.tzinfo
    if local_tz is not None:
        birth_dt = birth_dt.astimezone(timezone.utc)
    md_true_start = birth_dt - _years_to_delta(elapsed)

    tree: list[DashaPeriod] = []
    cursor = md_true_start
    for md_lord, md_years in _vimsottari_from(lord):
        md = _build_subtree(md_lord, md_years, cursor, level=1, max_level=max_level)
        tree.append(md)
        cursor = md.end
    if local_tz is not None:
        for md in tree:
            _to_zone(md, local_tz)
    return tree


def _to_zone(node: DashaPeriod, tz) -> None:
    node.start = node.start.astimezone(tz)
    node.end = node.end.astimezone(tz)
    for child in node.children:
        _to_zone(child, tz)
