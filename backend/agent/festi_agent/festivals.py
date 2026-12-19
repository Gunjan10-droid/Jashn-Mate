from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from .utils import now_in, parse_datetime

# Fixed-date festivals. Lunar festivals use the table below because they move each year.
FESTIVALS: list[dict[str, Any]] = [
    {"name": "New Year", "month": 1, "day": 1, "type": "fixed", "aliases": ["new year's day", "new years"]},
    {"name": "Lohri", "month": 1, "day": 13, "type": "fixed", "aliases": ["lohri"]},
    {"name": "Makar Sankranti", "month": 1, "day": 14, "type": "fixed", "aliases": ["sankranti", "uttarayan", "pongal"]},
    {"name": "Republic Day", "month": 1, "day": 26, "type": "fixed", "aliases": ["republic day"]},
    {"name": "Valentine's Day", "month": 2, "day": 14, "type": "fixed", "aliases": ["valentines day", "valentine day"]},
    {"name": "Holi", "type": "lunar", "aliases": ["holi", "holika dahan"]},
    {"name": "Eid al-Fitr", "type": "lunar", "aliases": ["eid", "eid ul fitr", "eid-ul-fitr"]},
    {"name": "Eid al-Adha", "type": "lunar", "aliases": ["bakrid", "eid ul adha", "eid-ul-adha"]},
    {"name": "Raksha Bandhan", "type": "lunar", "aliases": ["raksha bandhan", "rakhi"]},
    {"name": "Janmashtami", "type": "lunar", "aliases": ["janmashtami", "krishna janmashtami"]},
    {"name": "Ganesh Chaturthi", "type": "lunar", "aliases": ["ganesh chaturthi", "vinayaka chaturthi"]},
    {"name": "Onam", "type": "lunar", "aliases": ["onam", "thiruvonam"]},
    {"name": "Navratri", "type": "lunar", "aliases": ["navratri", "navaratri", "garba"]},
    {"name": "Durga Puja", "type": "lunar", "aliases": ["durga puja", "dussehra", "vijayadashami"]},
    {"name": "Diwali", "type": "lunar", "aliases": ["diwali", "deepavali", "lakshmi puja"]},
    {"name": "Guru Nanak Jayanti", "type": "lunar", "aliases": ["guru nanak jayanti", "gurpurab"]},
    {"name": "Independence Day", "month": 8, "day": 15, "type": "fixed", "aliases": ["independence day"]},
    {"name": "Gandhi Jayanti", "month": 10, "day": 2, "type": "fixed", "aliases": ["gandhi jayanti"]},
    {"name": "Halloween", "month": 10, "day": 31, "type": "fixed", "aliases": ["halloween"]},
    {"name": "Children's Day", "month": 11, "day": 14, "type": "fixed", "aliases": ["childrens day"]},
    {"name": "Christmas", "month": 12, "day": 25, "type": "fixed", "aliases": ["christmas", "xmas"]},
    {"name": "New Year's Eve", "month": 12, "day": 31, "type": "fixed", "aliases": ["new years eve", "new year's eve"]},
]

# Verified to the day where possible. Some regional/lunar dates are approximate and marked.
LUNAR_DATES: dict[str, dict[int, str]] = {
    "Holi": {2025: "2025-03-14", 2026: "2026-03-04", 2027: "2027-03-22", 2028: "2028-03-11"},
    "Eid al-Fitr": {2025: "2025-03-31", 2026: "2026-03-20", 2027: "2027-03-10", 2028: "2028-02-27"},
    "Eid al-Adha": {2025: "2025-06-07", 2026: "2026-05-27", 2027: "2027-05-17", 2028: "2028-05-05"},
    "Raksha Bandhan": {2025: "2025-08-09", 2026: "2026-08-28", 2027: "2027-08-17", 2028: "2028-08-05"},
    "Janmashtami": {2025: "2025-08-16", 2026: "2026-09-04", 2027: "2027-08-25", 2028: "2028-08-13"},
    "Ganesh Chaturthi": {2025: "2025-08-27", 2026: "2026-09-14", 2027: "2027-09-04", 2028: "2028-08-24"},
    "Onam": {2025: "2025-09-05", 2026: "2026-08-26", 2027: "2027-09-15", 2028: "2028-09-03"},
    "Navratri": {2025: "2025-09-22", 2026: "2026-10-11", 2027: "2027-09-30", 2028: "2028-09-19"},
    "Durga Puja": {2025: "2025-09-28", 2026: "2026-10-17", 2027: "2027-10-06", 2028: "2028-09-25"},
    "Diwali": {2025: "2025-10-20", 2026: "2026-11-08", 2027: "2027-10-29", 2028: "2028-10-17"},
    "Guru Nanak Jayanti": {2025: "2025-11-05", 2026: "2026-11-24", 2027: "2027-11-14", 2028: "2028-11-02"},
}

APPROXIMATE = {"Onam", "Durga Puja", "Guru Nanak Jayanti", "Eid al-Fitr", "Eid al-Adha", "Navratri"}


def _find(name: str) -> dict[str, Any] | None:
    needle = (name or "").strip().lower()
    for festival in FESTIVALS:
        if festival["name"].lower() == needle:
            return festival
        if needle in [alias.lower() for alias in festival.get("aliases", [])]:
            return festival
    for festival in FESTIVALS:
        if needle and needle in festival["name"].lower():
            return festival
    return None


def festival_date(name: str, year: int | None = None) -> date | None:
    festival = _find(name)
    if not festival:
        return None
    year = year or now_in().year
    if festival["type"] == "fixed":
        try:
            return date(year, festival["month"], festival["day"])
        except ValueError:
            return None
    dates = LUNAR_DATES.get(festival["name"], {})
    if year in dates:
        return date.fromisoformat(dates[year])
    # Fall back to the nearest known year so the calendar still gets a useful marker.
    if dates:
        nearest = min(dates, key=lambda candidate: abs(candidate - year))
        return date.fromisoformat(dates[nearest])
    return None


def resolve_festival(name: str, year: int | None = None, from_date: date | datetime | None = None) -> dict[str, Any] | None:
    festival = _find(name)
    if not festival:
        return None
    if from_date is None:
        from_date = now_in().date()
    elif isinstance(from_date, datetime):
        from_date = from_date.date()
    target_year = year or from_date.year
    target = festival_date(festival["name"], target_year)
    if target is None:
        return None
    if year is None and target < from_date:
        target = festival_date(festival["name"], target_year + 1) or target
    return {
        "name": festival["name"],
        "date": target.isoformat(),
        "type": festival["type"],
        "verified": festival["name"] not in APPROXIMATE,
        "note": (
            "Date follows the lunar calendar and can shift by a day by region."
            if festival["type"] == "lunar"
            else "Fixed annual date."
        ),
        "aliases": festival.get("aliases", []),
    }


def upcoming_festivals(from_date: date | datetime | None = None, days: int = 365) -> list[dict[str, Any]]:
    if from_date is None:
        from_date = now_in()
    if isinstance(from_date, datetime):
        from_date = from_date.date()
    end = from_date + timedelta(days=max(1, days))
    results: list[dict[str, Any]] = []
    for festival in FESTIVALS:
        for year in {from_date.year, from_date.year + 1}:
            target = festival_date(festival["name"], year)
            if target and from_date <= target <= end:
                results.append(
                    {
                        "name": festival["name"],
                        "date": target.isoformat(),
                        "type": festival["type"],
                        "verified": festival["name"] not in APPROXIMATE,
                    }
                )
    results.sort(key=lambda item: item["date"])
    return results


def festival_names() -> list[str]:
    return [festival["name"] for festival in FESTIVALS]
