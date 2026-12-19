from __future__ import annotations

from datetime import date

from festi_agent.festivals import festival_date, resolve_festival, upcoming_festivals


def test_fixed_festival_date():
    assert festival_date("Republic Day", 2027) == date(2027, 1, 26)
    assert festival_date("Christmas", 2026) == date(2026, 12, 25)


def test_lunar_festival_resolution_rolls_to_next_year():
    resolved = resolve_festival("Diwali", from_date=date(2026, 12, 17))
    assert resolved is not None
    assert resolved["name"] == "Diwali"
    assert resolved["date"] == "2027-10-29"
    assert resolved["type"] == "lunar"


def test_alias_resolution_and_unknown():
    assert resolve_festival("deepavali", from_date=date(2026, 1, 1))["name"] == "Diwali"
    assert resolve_festival("xmas", from_date=date(2026, 1, 1))["name"] == "Christmas"
    assert resolve_festival("Not A Festival") is None


def test_upcoming_festivals_sorted_and_within_window():
    items = upcoming_festivals(from_date=date(2026, 12, 17), days=90)
    names = [item["name"] for item in items]
    assert "Christmas" in names
    assert "Republic Day" in names
    dates = [item["date"] for item in items]
    assert dates == sorted(dates)
