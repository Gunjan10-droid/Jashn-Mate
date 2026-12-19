from __future__ import annotations

import json
import math
import re
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

DEFAULT_TZ = "Asia/Kolkata"

MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

WEEKDAYS = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}


def get_tz(name: str | None = None) -> ZoneInfo:
    try:
        return ZoneInfo(name or DEFAULT_TZ)
    except Exception:
        return ZoneInfo(DEFAULT_TZ)


def now_in(tz_name: str | None = None) -> datetime:
    return datetime.now(get_tz(tz_name))


def ensure_aware(value: datetime, tz_name: str | None = None) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=get_tz(tz_name))
    return value


def iso(value: datetime) -> str:
    return ensure_aware(value).isoformat(timespec="minutes")


def human_dt(value: datetime | str, tz_name: str | None = None) -> str:
    dt = parse_datetime(value, tz_name) if isinstance(value, str) else ensure_aware(value, tz_name)
    return dt.strftime("%a, %d %b %Y, %I:%M %p").replace(" 0", " ")


def human_date(value: datetime | date | str, tz_name: str | None = None) -> str:
    if isinstance(value, str):
        value = parse_datetime(value, tz_name)
    if isinstance(value, datetime):
        value = value.date()
    return value.strftime("%a, %d %b %Y").replace(" 0", " ")


def parse_datetime(
    value: str | datetime | date | None,
    tz_name: str | None = None,
    now: datetime | None = None,
    default_time: time | None = None,
) -> datetime | None:
    """Parse an ISO date/time or a friendly phrase into an aware datetime."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return ensure_aware(value, tz_name)
    if isinstance(value, date):
        return datetime.combine(value, default_time or time.min, tzinfo=get_tz(tz_name))

    text = str(value).strip()
    now = ensure_aware(now, tz_name) if now else now_in(tz_name)

    lower = text.lower()
    if lower in {"now", "right now"}:
        return now
    if lower in {"today", "tonight"}:
        base = now.date()
        return datetime.combine(base, default_time or (time(19, 0) if lower == "tonight" else time.min), tzinfo=get_tz(tz_name))
    if lower == "tomorrow":
        base = now.date() + timedelta(days=1)
        return datetime.combine(base, default_time or time.min, tzinfo=get_tz(tz_name))
    if lower in {"day after tomorrow", "overmorrow"}:
        base = now.date() + timedelta(days=2)
        return datetime.combine(base, default_time or time.min, tzinfo=get_tz(tz_name))
    if lower == "yesterday":
        base = now.date() - timedelta(days=1)
        return datetime.combine(base, default_time or time.min, tzinfo=get_tz(tz_name))

    match = re.fullmatch(r"in\s+(\d+)\s+(minute|hour|day|week)s?", lower)
    if match:
        amount = int(match.group(1))
        unit = match.group(2)
        delta = {
            "minute": timedelta(minutes=amount),
            "hour": timedelta(hours=amount),
            "day": timedelta(days=amount),
            "week": timedelta(weeks=amount),
        }[unit]
        return now + delta

    # ISO-ish values. fromisoformat handles date-only, offsets and Z (3.11+).
    cleaned = text.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(cleaned)
        if parsed.tzinfo is None:
            if len(text) == 10 and default_time:
                parsed = datetime.combine(parsed.date(), default_time)
            parsed = parsed.replace(tzinfo=get_tz(tz_name))
        return parsed
    except ValueError:
        pass

    # Friendly date + optional time: "25 Dec 2026 at 7:30 pm", "Dec 25, 7 pm"
    parsed = parse_natural_datetime(text, tz_name, now=now, default_time=default_time)
    return parsed[0] if parsed else None


def parse_natural_datetime(
    text: str,
    tz_name: str | None = None,
    now: datetime | None = None,
    default_time: time | None = None,
) -> tuple[datetime, bool] | None:
    """Return (datetime, all_day). Understands common festival/event phrasing."""
    now = ensure_aware(now, tz_name) if now else now_in(tz_name)
    tz = get_tz(tz_name)
    lower = text.lower().strip()

    parsed_time = extract_time(lower)
    all_day = parsed_time is None

    base_date = extract_date(lower, now)
    if base_date is None:
        return None

    if parsed_time is None:
        if default_time:
            parsed_time = default_time
        else:
            parsed_time = time.min
            all_day = True

    return datetime.combine(base_date, parsed_time, tzinfo=tz), all_day


def extract_time(text: str) -> time | None:
    lower = text.lower()
    match = re.search(r"(?<![\d:])(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", lower)
    if match:
        hour = int(match.group(1)) % 12
        minute = int(match.group(2) or 0)
        if match.group(3) == "pm":
            hour += 12
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return time(hour, minute)
    match = re.search(r"(?<![\d:])(\d{1,2}):(\d{2})(?::\d{2})?\b", lower)
    if match:
        hour, minute = int(match.group(1)), int(match.group(2))
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return time(hour, minute)
    match = re.search(r"(?<![\d:])(\d{1,2})\s*(am|pm)\b", lower)
    if match:
        hour = int(match.group(1)) % 12
        if match.group(2) == "pm":
            hour += 12
        return time(hour, 0)
    return None


def extract_date(text: str, now: datetime | None = None) -> date | None:
    now = now or now_in()
    lower = text.lower()
    today = now.date()

    if "day after tomorrow" in lower:
        return today + timedelta(days=2)
    if re.search(r"\btomorrow\b", lower):
        return today + timedelta(days=1)
    if re.search(r"\btoday\b|\btonight\b", lower):
        return today
    if re.search(r"\byesterday\b", lower):
        return today - timedelta(days=1)

    match = re.search(r"\bin\s+(\d+)\s+days?\b", lower)
    if match:
        return today + timedelta(days=int(match.group(1)))
    match = re.search(r"\bin\s+(\d+)\s+weeks?\b", lower)
    if match:
        return today + timedelta(weeks=int(match.group(1)))

    # Weekday: "next friday" or "friday" means the upcoming one.
    for word, weekday in WEEKDAYS.items():
        if re.search(rf"\b(?:next\s+)?{word}\b", lower):
            ahead = (weekday - today.weekday()) % 7
            if ahead == 0:
                ahead = 7
            if "next" in lower and ahead < 7:
                ahead += 7
            return today + timedelta(days=ahead)

    # YYYY-MM-DD / YYYY/MM/DD
    match = re.search(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", lower)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            pass

    # DD/MM/YYYY or DD-MM-YYYY (Indian convention) and MM/DD/YYYY fallback.
    match = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})(?!\d)", lower)
    if match:
        a, b, y = int(match.group(1)), int(match.group(2)), int(match.group(3))
        if y < 100:
            y += 2000
        try:
            if a > 12:
                return date(y, b, a)
            if b > 12:
                return date(y, a, b)
            return date(y, b, a)
        except ValueError:
            pass

    # "25 Dec 2026", "25th December", "Dec 25 2026", "December 25".
    # Scan every candidate so phrases like "20 people on 25 Dec" still find 25 Dec.
    day = month = year = None
    for match in re.finditer(
        r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([a-z]+)(?:\s*,?\s*(\d{4}))?\b",
        lower,
    ):
        if match.group(2) in MONTHS:
            day, month = int(match.group(1)), MONTHS[match.group(2)]
            year = int(match.group(3)) if match.group(3) else None
            break
    if day is None:
        for match in re.finditer(
            r"\b([a-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{4}))?\b",
            lower,
        ):
            if match.group(1) in MONTHS:
                month, day = MONTHS[match.group(1)], int(match.group(2))
                year = int(match.group(3)) if match.group(3) else None
                break

    if day and month:
        year = year or now.year
        try:
            candidate = date(year, month, day)
        except ValueError:
            return None
        if year == now.year and candidate < today:
            try:
                candidate = date(year + 1, month, day)
            except ValueError:
                return None
        return candidate

    return None


def to_date(value: str | date | datetime | None, tz_name: str | None = None) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    parsed = parse_datetime(value, tz_name)
    return parsed.date() if parsed else None


def as_int(value: Any, default: int | None = None) -> int | None:
    try:
        return int(float(str(value).replace(",", "")))
    except (TypeError, ValueError):
        return default


def as_float(value: Any, default: float | None = None) -> float | None:
    try:
        return float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return default


def parse_budget(text: str) -> int | None:
    lower = (text or "").lower().replace(",", "")
    patterns = [
        r"(?:₹|rs\.?|inr)\s*(\d+(?:\.\d+)?)\s*(k|lakh|lac|thousand)?",
        r"(?:budget|cost|spend|spending|price|total)\s+(?:for\s+\d+\s+(?:people|guests?|persons?|friends?|pax)\s+)?(?:of\s+|is\s+|to\s+|:\s*)?(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)\s*(k|lakh|lac|thousand)?",
        r"(\d+(?:\.\d+)?)\s*(k|lakh|lac|thousand)?\s*(?:rupees|budget|inr|rs)\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, lower)
        if not match:
            continue
        value = float(match.group(1))
        unit = (match.group(2) or "").strip()
        if unit == "k" or unit == "thousand":
            value *= 1000
        elif unit in {"lakh", "lac"}:
            value *= 100000
        return int(value)
    return None


def parse_headcount(text: str) -> int | None:
    lower = text.lower()
    match = re.search(r"\b(\d{1,4})\s*(?:people|persons?|guests?|friends?|family members?|heads?|pax)\b", lower)
    if match:
        return int(match.group(1))
    match = re.search(r"\bfor\s+(\d{1,4})\b", lower)
    if match:
        return int(match.group(1))
    return None


def safe_json_loads(value: Any, default: Any = None) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if not isinstance(value, str):
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def json_from_text(text: str) -> dict | list | None:
    """Best-effort JSON extraction from an LLM response."""
    if not text:
        return None
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except ValueError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(cleaned[start : end + 1])
        except ValueError:
            pass
    return None


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def normalize_location(value: Any) -> dict:
    if not value:
        return {}
    if isinstance(value, str):
        return {"name": value.strip(), "address": value.strip()}
    if isinstance(value, dict):
        name = str(value.get("name") or value.get("label") or value.get("address") or "").strip()
        address = str(value.get("address") or name).strip()
        result = {"name": name, "address": address}
        for key in ("lat", "lng", "latitude", "longitude"):
            if value.get(key) not in (None, ""):
                result["lat" if key.startswith("lat") else "lng"] = float(value[key])
        return result
    return {}


def format_currency(amount: float | int, currency: str = "INR") -> str:
    try:
        value = float(amount)
    except (TypeError, ValueError):
        return str(amount)
    if currency.upper() == "INR":
        return "₹{:,.0f}".format(value)
    return "{:,.2f} {}".format(value, currency.upper())


def truncate(text: str, limit: int = 20000) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "\n...[truncated]"
