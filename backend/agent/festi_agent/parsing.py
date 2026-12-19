from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from typing import Any

from .festivals import festival_names, resolve_festival
from .utils import (
    ensure_aware,
    extract_date,
    extract_time,
    now_in,
    parse_budget,
    parse_headcount,
    parse_natural_datetime,
)

CATEGORY_KEYWORDS = {
    "birthday": ["birthday", "bday", "cake cutting"],
    "anniversary": ["anniversary", "marriage", "wedding anniversary"],
    "wedding": ["wedding", "shaadi", "reception", "sangeet", "engagement", "haldi", "mehendi"],
    "festival": festival_names() + ["festival", "pooja", "puja", "celebration"],
    "invited": ["invited", "i have been invited", "i'm invited", "rsvp", "attending"],
    "meeting": ["meeting", "call", "interview", "appointment", "standup", "catch-up", "catchup"],
    "hosting": ["hosting", "i am hosting", "i'm hosting", "throwing", "organising", "organizing"],
    "travel": ["flight", "train", "bus", "airport", "station", "trip", "travel"],
}

OCCASION_KEYWORDS = [
    ("birthday", ["birthday", "bday"]),
    ("anniversary", ["anniversary"]),
    ("wedding", ["wedding", "shaadi", "reception", "sangeet", "engagement"]),
    ("baby shower", ["baby shower", "godh bharai"]),
    ("house party", ["house party", "houseparty", "get together", "get-together"]),
    ("farewell", ["farewell", "send off", "send-off"]),
    ("reunion", ["reunion", "batch meet", "friends meet"]),
    ("corporate", ["office", "corporate", "team", "colleagues", "secret santa"]),
    ("festival", ["festival", "diwali", "christmas", "new year", "holi", "eid", "navratri", "pongal", "onam", "lohri", "sankranti"]),
    ("kids party", ["kids party", "children's party", "childrens party"]),
]

THEME_KEYWORDS = [
    "winter wonderland", "bollywood retro", "masquerade night", "desi festive utsav",
    "neon glow party", "cozy cabin / hot chocolate", "garden picnic", "minimal monochrome",
    "board game cafe night", "winter carnival",
]


def classify_event(text: str) -> str:
    lower = (text or "").lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(keyword in lower for keyword in keywords):
            return category
    return "custom"


def extract_occasion(text: str) -> str | None:
    lower = (text or "").lower()
    for festival in sorted(festival_names(), key=len, reverse=True):
        if festival.lower() in lower:
            return festival
    for occasion, keywords in OCCASION_KEYWORDS:
        if any(keyword in lower for keyword in keywords):
            return occasion
    return None


def _title_from_text(text: str) -> str:
    original = (text or "").strip()
    single_line = " ".join(original.split())
    summary = re.search(r"^\s*summary\s*:\s*(.+)$", original, flags=re.IGNORECASE | re.MULTILINE)
    if summary:
        candidate = summary.group(1).strip(" .,'\"")[:80]
        if candidate:
            return candidate
    match = re.search(
        r"(?:called|titled|named|for)\s+[\"']?([A-Za-z0-9][A-Za-z0-9 '\-&]{2,60})[\"']?",
        original,
        re.IGNORECASE,
    )
    if match:
        candidate = match.group(1).strip(" .,'\"")
        if candidate and not re.fullmatch(r"\d+", candidate):
            return candidate
    # First content line before a separator is usually the event name.
    lines = []
    for line in original.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("[Attachment:"):
            continue
        if re.match(r"^(summary|dtstart|dtend|location|description|organizer)\s*:", stripped, flags=re.IGNORECASE):
            continue
        if re.match(r"^(?:please\s+)?(?:add|create|schedule|book|save|put)\b.*\b(?:to\s+my\s+)?(?:calendar|reminders?)\b", stripped, flags=re.IGNORECASE):
            continue
        lines.append(stripped)
    candidate_text = lines[0] if lines else single_line
    first = re.split(r"[.]|(?:\s+-\s+)", candidate_text)[0].strip(" .,'\"")
    first = re.sub(
        r"^(?:please\s+)?(?:can\s+you\s+)?(?:(?:i'?m|i\s+am|i\s+have|we'?re|we\s+are)\s+)?"
        r"(?:been\s+)?(?:add|create|schedule|book|save|new|record|put|invited|going|attending)\s*"
        r"(?:to\s+)?(?:an?\s+)?(?:event|reminder)?\s*(?:for|titled|called|named)?\s*",
        "",
        first,
        flags=re.IGNORECASE,
    ).strip()
    first = re.sub(r"\s+to\s+my\s+calendar\b.*$", "", first, flags=re.IGNORECASE).strip()
    first = re.sub(r"^(?:the|an?)\s+", "", first, flags=re.IGNORECASE).strip()
    first = re.split(
        r"\s+(?:on|at|tomorrow|today|tonight|next|this|coming|from|between)\b",
        first,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0].strip(" .,'\"")
    if first and not re.match(r"^(?:this|that|it|the\s+event|an?\s+event|my\s+calendar)$", first, flags=re.IGNORECASE):
        words = first.split()
        if len(words) <= 10:
            return " ".join(words).strip(" .,'\"")[:80]
    for festival in sorted(festival_names(), key=len, reverse=True):
        if festival.lower() in single_line.lower():
            return festival
    if first:
        return " ".join(first.split()[:8]).strip(" .,'\"")[:80] or "Untitled event"
    return "Untitled event"


def _location_from_text(text: str) -> dict[str, Any]:
    original = (text or "").strip()
    patterns = [
        r"(?:venue|location|place|address)\s*[:\-]\s*([^,.\n]{2,80})",
        r"\bat\s+([A-Za-z][^,.\n]{2,60}?)(?=\s+(?:at|on|from|for|with|between)\b|[,.!\n]|$)",
        r"\bin\s+([A-Za-z][^,.\n]{2,60}?)(?=\s+(?:at|on|from|for|with|between)\b|[,.!\n]|$)",
    ]
    for pattern in patterns:
        match = re.search(pattern, original, flags=re.IGNORECASE)
        if match:
            name = match.group(1).strip(" .,'\"")
            if name and not re.search(r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b", name, flags=re.IGNORECASE) and name.lower() not in {"home", "the"}:
                return {"name": name, "address": name}
    if re.search(r"\b(at|in)\s+home\b", original, flags=re.IGNORECASE):
        return {"name": "Home", "address": "Home"}
    return {}


def _time_range(text: str) -> tuple[time | None, time | None]:
    lower = (text or "").lower()
    match = re.search(
        r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:-|–|to|until|till|to)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b",
        lower,
    )
    if match:
        start_hour, start_minute = int(match.group(1)), int(match.group(2) or 0)
        end_hour, end_minute = int(match.group(4)), int(match.group(5) or 0)
        start_meridiem, end_meridiem = match.group(3), match.group(6)
        if start_meridiem is None:
            start_meridiem = end_meridiem
        if start_meridiem == "pm" and start_hour < 12:
            start_hour += 12
        elif start_meridiem == "am":
            start_hour = 0 if start_hour == 12 else start_hour
        if end_meridiem == "pm" and end_hour < 12:
            end_hour += 12
        elif end_meridiem == "am":
            end_hour = 0 if end_hour == 12 else end_hour
        if 0 <= start_hour <= 23 and 0 <= end_hour <= 23:
            return time(start_hour, start_minute), time(end_hour, end_minute)
    return extract_time(lower), None


def parse_event_text(
    text: str,
    now: datetime | None = None,
    tz_name: str | None = None,
) -> dict[str, Any]:
    """Offline parser used as a fallback and for quick drafts from pasted text."""
    now = ensure_aware(now, tz_name) if now else now_in(tz_name)
    content = (text or "").strip()
    result: dict[str, Any] = {
        "title": _title_from_text(content),
        "start": None,
        "end": None,
        "all_day": False,
        "location": _location_from_text(content),
        "description": content[:600],
        "category": classify_event(content),
        "confidence": 0.45,
        "missing_fields": [],
    }
    if not content:
        result["missing_fields"] = ["title", "start"]
        return result

    # Calendar files (ICS) carry exact ISO date-times; trust them over fuzzy parsing.
    ics_start = re.search(
        r"^\s*dtstart\s*:\s*(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2})(?::(\d{2}))?)?",
        content, flags=re.IGNORECASE | re.MULTILINE,
    )
    if ics_start:
        sy, sm, sd, sh, smin, _ = ics_start.groups()
        try:
            if sh is None:
                start_dt = datetime(int(sy), int(sm), int(sd), tzinfo=now.tzinfo)
                result["all_day"] = True
            else:
                start_dt = datetime(int(sy), int(sm), int(sd), int(sh), int(smin), tzinfo=now.tzinfo)
        except ValueError:
            start_dt = None
        if start_dt is not None:
            ics_end = re.search(
                r"^\s*dtend\s*:\s*(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2})(?::(\d{2}))?)?",
                content, flags=re.IGNORECASE | re.MULTILINE,
            )
            end_dt = None
            if ics_end:
                ey, em, ed, eh, emin, _ = ics_end.groups()
                try:
                    end_dt = (
                        datetime(int(ey), int(em), int(ed), tzinfo=now.tzinfo)
                        if eh is None
                        else datetime(int(ey), int(em), int(ed), int(eh), int(emin), tzinfo=now.tzinfo)
                    )
                except ValueError:
                    end_dt = None
            if end_dt is None:
                end_dt = start_dt + (timedelta(days=1) if result["all_day"] else timedelta(hours=1))
            result["start"] = start_dt.isoformat(timespec="minutes")
            result["end"] = end_dt.isoformat(timespec="minutes")
            result["confidence"] = 0.85 if not result["all_day"] else 0.75
            if not result["location"]:
                result["missing_fields"].append("location")
            if result["title"] == "Untitled event":
                result["missing_fields"].append("title")
            return result

    day = extract_date(content, now)
    start_time, end_time = _time_range(content)
    if start_time is None:
        start_time = extract_time(content)
    if day is None and start_time is None:
        result["missing_fields"] = ["start"]
        return result

    if day is None:
        day = now.date()
        if start_time and datetime.combine(day, start_time, tzinfo=now.tzinfo) < now:
            day = day + timedelta(days=1)
    if start_time is None:
        result["all_day"] = True
        result["start"] = datetime.combine(day, time.min, tzinfo=now.tzinfo).isoformat(timespec="minutes")
        result["end"] = datetime.combine(day + timedelta(days=1), time.min, tzinfo=now.tzinfo).isoformat(timespec="minutes")
        result["confidence"] = 0.5
    else:
        start_dt = datetime.combine(day, start_time, tzinfo=now.tzinfo)
        result["start"] = start_dt.isoformat(timespec="minutes")
        if end_time:
            end_dt = datetime.combine(day, end_time, tzinfo=now.tzinfo)
            if end_dt <= start_dt:
                end_dt += timedelta(days=1)
        else:
            end_dt = start_dt + timedelta(hours=1)
        result["end"] = end_dt.isoformat(timespec="minutes")
        result["confidence"] = 0.65
    if not result["location"]:
        result["missing_fields"].append("location")
    if result["title"] == "Untitled event":
        result["missing_fields"].append("title")
    return result


def extract_plan_fields(text: str, now: datetime | None = None, tz_name: str | None = None) -> dict[str, Any]:
    now = ensure_aware(now, tz_name) if now else now_in(tz_name)
    lower = (text or "").lower()
    fields: dict[str, Any] = {
        "occasion": extract_occasion(text),
        "headcount": parse_headcount(text),
        "budget": parse_budget(text),
        "audience": None,
        "city": None,
        "venue": None,
        "theme": None,
    }
    if any(word in lower for word in ["kids", "children", "child"]):
        fields["audience"] = "kids"
    elif any(word in lower for word in ["family", "parents", "relatives"]):
        fields["audience"] = "family"
    elif any(word in lower for word in ["friends", "buddies"]):
        fields["audience"] = "friends"
    elif any(word in lower for word in ["colleagues", "office", "team", "corporate"]):
        fields["audience"] = "colleagues"

    for theme in THEME_KEYWORDS:
        if theme in lower:
            fields["theme"] = theme.title()
            break

    match = re.search(r"\bin\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b", text or "")
    if match:
        fields["city"] = match.group(1)
    match = re.search(r"\b(?:at|venue)\s+([A-Za-z][A-Za-z0-9 '&.\-]{2,60})", text or "", flags=re.IGNORECASE)
    if match:
        candidate = re.split(r"\s+in\s+[A-Z][a-z]+", match.group(1), maxsplit=1)[0].strip(" .,")
        if candidate and not re.match(r"^(home|my|the)\b", candidate, flags=re.IGNORECASE):
            fields["venue"] = candidate
        elif candidate.lower().startswith("home") or candidate.lower() == "my home":
            fields["venue"] = "Home"
    if re.search(r"\b(at|in)\s+(my\s+)?home\b", lower):
        fields["venue"] = "Home"

    explicit_day = extract_date(text, now)
    if explicit_day:
        fields["date"] = explicit_day.isoformat()
    elif fields["occasion"]:
        resolved = resolve_festival(fields["occasion"], from_date=now.date())
        if resolved:
            fields["date"] = resolved["date"]
    return {key: value for key, value in fields.items() if value not in (None, "")}
