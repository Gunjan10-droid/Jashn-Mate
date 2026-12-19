from __future__ import annotations

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from festi_agent.utils import (
    extract_date,
    extract_time,
    format_currency,
    parse_budget,
    parse_headcount,
)

NOW = datetime(2026, 12, 17, 10, 0, tzinfo=ZoneInfo("Asia/Kolkata"))


def test_extract_date_relative_and_absolute():
    assert extract_date("tomorrow at 4 pm", NOW) == date(2026, 12, 18)
    assert extract_date("day after tomorrow", NOW) == date(2026, 12, 19)
    assert extract_date("in 5 days", NOW) == date(2026, 12, 22)
    assert extract_date("25 Dec", NOW) == date(2026, 12, 25)
    assert extract_date("Plan a birthday party for 20 people with budget 10000 on 25 Dec in Pune", NOW) == date(2026, 12, 25)
    assert extract_date("2027-03-04T18:00:00", NOW) == date(2027, 3, 4)
    assert extract_date("on 02/01/2027", NOW) == date(2027, 1, 2)


def test_extract_date_rolls_past_month_forward():
    assert extract_date("4 Mar", NOW) == date(2027, 3, 4)


def test_extract_time_variants_and_iso():
    assert extract_time("at 4 pm") == time(16, 0)
    assert extract_time("4:30pm") == time(16, 30)
    assert extract_time("at 16:30") == time(16, 30)
    assert extract_time("Dtstart: 2027-03-04T18:00:00") == time(18, 0)
    assert extract_time("2027-03-04T18:00:00") == time(18, 0)
    assert extract_time("no time here") is None


def test_parse_budget_phrases():
    assert parse_budget("Plan a birthday party for 20 people with budget 10000 on 25 Dec in Pune") == 10000
    assert parse_budget("₹10,000") == 10000
    assert parse_budget("Rs 5000") == 5000
    assert parse_budget("5000 rupees") == 5000
    assert parse_budget("10k budget") == 10000
    assert parse_budget("budget of 1.5 lakh") == 150000
    assert parse_budget("change budget to 15000") == 15000
    assert parse_budget("budget for 20 people is 10000") == 10000
    assert parse_budget("for 20 people") is None


def test_parse_headcount():
    assert parse_headcount("for 20 people") == 20
    assert parse_headcount("30 guests") == 30
    assert parse_headcount("make it 15 friends") == 15


def test_format_currency():
    assert format_currency(10000, "INR") == "₹10,000"
    assert format_currency(250.5, "USD") == "250.50 USD"
