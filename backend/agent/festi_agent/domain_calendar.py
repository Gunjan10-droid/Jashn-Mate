from __future__ import annotations

import calendar as calendar_module
import re
import uuid
from datetime import date, datetime, time, timedelta
from itertools import combinations
from typing import Any

from .domain_common import (
    ToolContext,
    as_list,
    clean_fields,
    date_label,
    dt_label,
    event_end,
    event_start,
    human_date,
    human_dt,
    iso,
    location_name,
    parse_bool,
    parse_datetime,
    require,
    resolve_event,
)
from .festivals import resolve_festival
from .travel import detect_conflicts as detect_conflicts_core
from .travel import estimate_travel
from .utils import as_int, format_currency, to_date

# ------------------------------------------------------------------------ festivals
FESTIVAL_GUIDES: dict[str, dict[str, Any]] = {
    "Diwali": {
        "countries": ["India", "Nepal", "Sri Lanka", "Singapore", "Malaysia", "UAE", "UK", "USA"],
        "regions": ["North India", "Gujarat", "Maharashtra", "South India", "Bengal", "Pan-India diaspora"],
        "calendar": "Hindu lunisolar (Kartik Amavasya)",
        "significance": "Festival of lights celebrating the victory of light over darkness and the return of Rama to Ayodhya.",
        "traditions": ["Diya lighting", "Rangoli", "Lakshmi puja", "Fireworks", "Toran and marigold decor", "Card parties"],
        "food": ["Mithai and laddoo", "Kaju katli", "Chakli and namkeen", "Puran poli", "Kheer"],
        "decor": ["Diyas", "Rangoli", "Marigold garlands", "Fairy lights", "Torans"],
        "activities": ["Lantern making", "Diya painting", "Card party", "Rangoli competition"],
        "gifts": ["Sweets hamper", "Dry fruits", "Diya set", "Candles", "Personalised hamper"],
        "shopping": ["Diyas and candles", "Mithai", "Dry fruits", "Marigold flowers", "Rangoli colours"],
        "prep": ["Clean and declutter the home", "Order diyas, sweets and dry fruits", "Plan puja timing", "Arrange lights and rangoli"],
    },
    "Holi": {
        "countries": ["India", "Nepal"],
        "regions": ["North India", "Braj", "Maharashtra", "Bengal", "Odisha"],
        "calendar": "Hindu lunisolar (Phalguna Purnima)",
        "significance": "Festival of colours marking the arrival of spring and the triumph of devotion and good over evil.",
        "traditions": ["Playing with gulaal", "Holika Dahan", "Water play", "Thandai and gujiya"],
        "food": ["Gujiya", "Thandai", "Dahi bhalle", "Puran poli", "Malpua"],
        "decor": ["Colour stations", "Waterproof covers", "Anar and pichkari", "Bright drapes"],
        "activities": ["Colour bash", "Holi dance", "Water balloon games", "Photo booth"],
        "gifts": ["Herbal colours", "Pichkari", "Sweets box", "Skin-care kit"],
        "shopping": ["Herbal gulaal", "Pichkari", "Water balloons", "Thandai ingredients", "Gujiya"],
        "prep": ["Buy herbal colours", "Protect phones and furniture", "Arrange snacks and drinks", "Plan change of clothes"],
    },
    "Christmas": {
        "countries": ["India", "USA", "UK", "Canada", "Australia", "Europe", "Worldwide"],
        "regions": ["Goa", "Kerala", "North-East India", "Metro cities", "Global"],
        "calendar": "Gregorian (December 25)",
        "significance": "Christian festival celebrating the birth of Jesus; widely observed as a season of giving and family.",
        "traditions": ["Midnight mass", "Decorating the tree", "Secret Santa", "Carols", "Christmas feast"],
        "food": ["Cake and plum cake", "Cookies", "Roast", "Appam and stew", "Hot chocolate"],
        "decor": ["Christmas tree", "Fairy lights", "Wreaths", "Stockings", "Candles"],
        "activities": ["Secret Santa", "Carol singing", "Cookie decorating", "Movie night"],
        "gifts": ["Secret Santa gift", "Baked cookies", "Mug and hot chocolate", "Personalised ornament"],
        "shopping": ["Tree and ornaments", "Lights", "Cake ingredients", "Wrapping paper", "Gifts"],
        "prep": ["Set Secret Santa budget", "Order cake", "Decorate tree", "Plan carols and games"],
    },
    "Eid al-Fitr": {
        "countries": ["India", "Saudi Arabia", "UAE", "Indonesia", "Pakistan", "Bangladesh", "Worldwide"],
        "regions": ["Hyderabad", "Lucknow", "Kashmir", "Kerala", "Global Muslim communities"],
        "calendar": "Islamic Hijri (Shawwal 1, moon sighting)",
        "significance": "Marks the end of Ramadan with gratitude, charity and family gatherings.",
        "traditions": ["Eid namaz", "Seviyan", "Zakat and charity", "New clothes"],
        "food": ["Seviyan", "Biryani", "Sheer khurma", "Haleem", "Kebabs"],
        "decor": ["Crescent lights", "Lanterns", "Floral centrepieces", "Elegant table settings"],
        "activities": ["Family lunch", "Gift exchange", "Charity drive", "Eid photo"],
        "gifts": ["Eidi envelopes", "Dry fruits", "Attar", "Sweets box"],
        "shopping": ["Dates", "Dry fruits", "Seviyan", "New clothes", "Eidi envelopes"],
        "prep": ["Confirm moon-sighting date", "Plan charity", "Order biryani and sweets", "Prepare Eidi"],
    },
    "Navratri": {
        "countries": ["India"],
        "regions": ["Gujarat", "Maharashtra", "Karnataka", "Tamil Nadu", "North India"],
        "calendar": "Hindu lunisolar (nine nights of Ashwin/Chaitra)",
        "significance": "Nine nights dedicated to Goddess Durga; celebrated with fasting, dance and community.",
        "traditions": ["Garba and Dandiya", "Fasting", "Kanya pujan", "Durga puja"],
        "food": ["Sabudana khichdi", "Farali snacks", "Kesar shrikhand", "Kuttu puri"],
        "decor": ["Mirror work", "Marigold strings", "Diyas", "Dandiya sticks"],
        "activities": ["Garba night", "Dandiya", "Fasting meal planning", "Traditional dance"],
        "gifts": ["Dandiya sticks", "Traditional dupatta", "Farali sweets"],
        "shopping": ["Dandiya sticks", "Chaniya choli", "Sabudana", "Marigold", "Diya"],
        "prep": ["Plan fasting menu", "Arrange Garba outfits", "Book dance floor or music", "Confirm puja schedule"],
    },
    "Durga Puja": {
        "countries": ["India", "Bangladesh"],
        "regions": ["West Bengal", "Assam", "Tripura", "Odisha", "Delhi"],
        "calendar": "Hindu lunisolar (Ashwin Shukla Dashami)",
        "significance": "Celebrates Goddess Durga's victory over Mahishasura; a major cultural festival in eastern India.",
        "traditions": ["Pandal hopping", "Dhunuchi dance", "Sindoor khela", "Anjali"],
        "food": ["Bhog khichuri", "Luchi and aloo dum", "Rosogolla", "Mishti doi"],
        "decor": ["Theme pandal", "Dhunuchi", "Clay idol", "Alpona"],
        "activities": ["Pandal hopping", "Cultural program", "Dance", "Food trail"],
        "gifts": ["Sweet box", "Handloom", "Terracotta decor"],
        "shopping": ["New clothes", "Sweets", "Decor", "Puja items"],
        "prep": ["Plan pandal route", "Order sweets", "Confirm family visit", "Arrange traditional outfit"],
    },
    "Ganesh Chaturthi": {
        "countries": ["India"],
        "regions": ["Maharashtra", "Karnataka", "Telangana", "Goa", "Gujarat"],
        "calendar": "Hindu lunisolar (Bhadrapada Shukla Chaturthi)",
        "significance": "Marks the birth of Lord Ganesha, the remover of obstacles.",
        "traditions": ["Ganpati sthapana", "Modak offering", "Aarti", "Visarjan"],
        "food": ["Modak", "Puran poli", "Kothimbir vadi", "Shrikhand"],
        "decor": ["Ganpati idol", "Mango leaves", "Marigold", "Makhar"],
        "activities": ["Aarti", "Modak making", "Cultural night", "Visarjan procession"],
        "gifts": ["Modak box", "Eco-friendly idol", "Decor"],
        "shopping": ["Idol", "Modak ingredients", "Flowers", "Puja thali"],
        "prep": ["Book idol", "Plan aarti timings", "Order modak", "Arrange visarjan"],
    },
    "Onam": {
        "countries": ["India"],
        "regions": ["Kerala", "Malayali diaspora"],
        "calendar": "Malayalam solar calendar (Chingam)",
        "significance": "Kerala's harvest festival welcoming King Mahabali with feasting and unity.",
        "traditions": ["Onasadya", "Pookkalam", "Vallam kali", "Maveli visit"],
        "food": ["Avial", "Thoran", "Payasam", "Puli inji", "Banana chips"],
        "decor": ["Pookkalam", "Banana stems", "Kasavu decor", "Brass lamps"],
        "activities": ["Pookkalam making", "Sadya feast", "Traditional games", "Boat race screening"],
        "gifts": ["Kasavu saree", "Banana chips", "Brass lamp"],
        "shopping": ["Bananas", "Coconut", "Flowers", "Rice flour"],
        "prep": ["Plan sadya items", "Arrange pookkalam materials", "Confirm guests", "Prepare payasam"],
    },
    "Makar Sankranti": {
        "countries": ["India", "Nepal"],
        "regions": ["Gujarat", "Maharashtra", "Tamil Nadu", "Punjab", "Karnataka", "Bihar"],
        "calendar": "Solar (around January 14)",
        "significance": "Marks the sun's northward journey and the harvest season.",
        "traditions": ["Kite flying", "Til-gud", "Pongal", "Uttarayan"],
        "food": ["Til laddoo", "Gud jaggery", "Pongal", "Chikki"],
        "decor": ["Kites", "Sugarcane", "Rangoli", "Yellow and orange drapes"],
        "activities": ["Kite flying", "Healthy sweets making", "Rangoli", "Terrace picnic"],
        "gifts": ["Kites", "Til-gud box", "Sweets"],
        "shopping": ["Kites and manjha", "Til", "Jaggery", "Sugarcane"],
        "prep": ["Buy kites", "Make til-gud", "Check terrace access", "Arrange snacks"],
    },
    "Raksha Bandhan": {
        "countries": ["India", "Nepal"],
        "regions": ["North India", "Gujarat", "Maharashtra", "Pan-India"],
        "calendar": "Hindu lunisolar (Shravana Purnima)",
        "significance": "Celebrates the bond between siblings.",
        "traditions": ["Rakhi tying", "Sweets", "Sibling gifts", "Aarti thali"],
        "food": ["Mithai", "Kheer", "Chole bhature", "Puri"],
        "decor": ["Rakhi thali", "Flowers", "Diyas"],
        "activities": ["Rakhi ceremony", "Sibling lunch", "Gift exchange"],
        "gifts": ["Rakhi", "Sweets", "Personalised gift", "Gift hamper"],
        "shopping": ["Rakhi", "Roli chawal", "Sweets", "Gift"],
        "prep": ["Order rakhis", "Plan lunch", "Buy gifts", "Prepare thali"],
    },
}

GENERIC_FESTIVAL_GUIDE = {
    "countries": ["India", "Worldwide"],
    "regions": ["Pan-regional"],
    "calendar": "Regional calendar (confirm locally)",
    "significance": "A cultural or community celebration; customs vary by region and family.",
    "traditions": ["Family gathering", "Traditional meal", "Decor and lights", "Gift exchange"],
    "food": ["Seasonal sweets", "Festive main course", "Snacks", "Signature beverage"],
    "decor": ["Lights", "Flowers", "Rangoli or table decor", "Festive entrance"],
    "activities": ["Family meal", "Music and games", "Photo session", "Community visit"],
    "gifts": ["Sweets box", "Dry fruits", "Home decor", "Personalised hamper"],
    "shopping": ["Decor and lights", "Sweets and dry fruits", "Gift items", "Fresh flowers"],
    "prep": ["Confirm date and guest list", "Order food and sweets", "Arrange decor", "Plan gifts"],
}


def festival_guide(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    require(args, "name")
    name = str(args["name"]).strip()
    year = as_int(args.get("year"))
    custom_date = to_date(args.get("date"), ctx.timezone) if args.get("date") else None
    resolved = resolve_festival(name, year=year, from_date=custom_date or ctx.now.date())
    if not resolved and not custom_date:
        raise ValueError(f"Unknown festival '{name}'. Pass date for a custom occasion or try list_festivals.")
    target = custom_date or date.fromisoformat(resolved["date"])
    if target < ctx.now.date() and not year and not custom_date:
        nxt = resolve_festival(name, year=target.year + 1, from_date=target + timedelta(days=1))
        if nxt:
            resolved = nxt
            target = date.fromisoformat(nxt["date"])
    guide = FESTIVAL_GUIDES.get(str(resolved["name"]) if resolved else name, GENERIC_FESTIVAL_GUIDE).copy()
    countries = [str(item) for item in guide.get("countries", [])]
    regions = [str(item) for item in guide.get("regions", [])]
    country = str(args.get("country") or "").strip()
    region = str(args.get("region") or "").strip()
    localized_note = ""
    if country and not any(country.lower() in item.lower() or item.lower() in country.lower() for item in countries):
        localized_note = f"Customs for {country} may differ; confirm local community timings and calendars."
    if region:
        regions = [region] + [item for item in regions if item.lower() != region.lower()]
    days_until = (target - ctx.now.date()).days
    return {
        "ok": True,
        "name": resolved["name"] if resolved else name,
        "date": target.isoformat(),
        "date_label": human_date(target, ctx.timezone),
        "weekday": target.strftime("%A"),
        "verified": bool(resolved.get("verified", False)) if resolved else bool(custom_date),
        "date_note": resolved.get("note", "Custom date supplied.") if resolved else "Custom date supplied.",
        "country": country or countries[0],
        "countries": countries,
        "region": region or regions[0],
        "regions": regions,
        "calendar": guide["calendar"],
        "significance": guide["significance"],
        "traditions": guide["traditions"],
        "food": guide["food"],
        "decor": guide["decor"],
        "activities": guide["activities"],
        "gifts": guide["gifts"],
        "shopping_list": guide["shopping"],
        "prep_checklist": [{"task": item, "done": False} for item in guide["prep"]],
        "countdown_days": days_until,
        "localized_note": localized_note,
        "note": "Regional and family traditions vary. Festival dates marked approximate can shift by a day by region.",
    }


# ------------------------------------------------------------------------ recurrence
def _add_months(value: datetime, months: int) -> datetime:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, calendar_module.monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)


def _advance(value: datetime, recurrence: str, interval: int) -> datetime:
    if recurrence == "daily":
        return value + timedelta(days=interval)
    if recurrence == "weekly":
        return value + timedelta(weeks=interval)
    if recurrence == "monthly":
        return _add_months(value, interval)
    if recurrence == "yearly":
        return _add_months(value, 12 * interval)
    raise ValueError("recurrence must be daily, weekly, monthly or yearly.")


def _summarize_conflicts(ctx: ToolContext, start: datetime, end: datetime, exclude_id: str | None = None) -> list[dict[str, Any]]:
    events = ctx.store.list_events(ctx.user_id, start=iso(start - timedelta(days=1)), end=iso(end + timedelta(days=1)), limit=500)
    if exclude_id:
        events = [event for event in events if event.get("id") != exclude_id]
    return detect_conflicts_core(events, tz_name=ctx.timezone, include_travel=True)


def create_recurring_event(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    require(args, "title", "start", "recurrence")
    recurrence = str(args["recurrence"]).strip().lower()
    if recurrence not in {"daily", "weekly", "monthly", "yearly"}:
        raise ValueError("recurrence must be daily, weekly, monthly or yearly.")
    interval = max(1, min(12, as_int(args.get("recurrence_interval"), 1) or 1))
    start = parse_datetime(args["start"], ctx.timezone, now=ctx.now)
    if not start:
        raise ValueError("Could not understand the start date/time.")
    end = parse_datetime(args["end"], ctx.timezone, now=ctx.now) if args.get("end") else None
    all_day = parse_bool(args.get("all_day"), False)
    if end is None:
        end = start + (timedelta(days=1) if all_day else timedelta(hours=1))
    duration = end - start
    if duration.total_seconds() <= 0:
        raise ValueError("The end time must be after the start time.")
    count = as_int(args.get("count"))
    until = parse_datetime(args["until"], ctx.timezone, now=ctx.now) if args.get("until") else None
    if until is None and count is None:
        count = 4
    if count is not None and count < 1:
        raise ValueError("count must be at least 1.")
    if count is not None and count > 60:
        raise ValueError("A single series is limited to 60 occurrences; split it into multiple series.")
    occurrences: list[datetime] = []
    cursor = start
    limit = 60
    while len(occurrences) < limit:
        if count is not None and len(occurrences) >= count:
            break
        if until is not None and cursor > until:
            break
        occurrences.append(cursor)
        cursor = _advance(cursor, recurrence, interval)
        if count is None and until is not None and cursor > until and not occurrences:
            break
    if not occurrences:
        raise ValueError("No occurrences matched the recurrence and until date.")
    series_id = uuid.uuid4().hex
    created: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    for occurrence in occurrences:
        occ_end = occurrence + duration
        event = ctx.store.create_event(
            ctx.user_id,
            {
                "title": str(args["title"]).strip(),
                "start": iso(occurrence),
                "end": iso(occ_end),
                "all_day": all_day,
                "description": str(args.get("description") or ""),
                "category": str(args.get("category") or "custom"),
                "location": args.get("location") or {},
                "tags": as_list(args.get("tags")),
                "recurrence": recurrence,
                "recurrence_interval": interval,
                "recurrence_until": iso(until) if until else None,
                "series_id": series_id,
                "reminder_minutes": as_int(args.get("reminder_minutes")),
                "source": "recurring",
            },
        )
        created.append(event)
        mins = as_int(args.get("reminder_minutes"))
        if mins is not None and mins >= 0:
            ctx.store.create_reminder(
                ctx.user_id,
                {
                    "event_id": event["id"],
                    "title": event["title"],
                    "trigger_at": iso(occurrence - timedelta(minutes=mins)),
                    "minutes_before": mins,
                    "note": f"Recurring event starts at {human_dt(occurrence, ctx.timezone)}",
                },
            )
        conflicts.extend(_summarize_conflicts(ctx, occurrence, occ_end, exclude_id=event["id"]))
    return {
        "ok": True,
        "series_id": series_id,
        "recurrence": recurrence,
        "interval": interval,
        "count": len(created),
        "events": created,
        "created_events": created,
        "conflicts": conflicts,
        "message": f"Created {len(created)} {recurrence} occurrences of '{args['title']}' starting {human_dt(start, ctx.timezone)}.",
    }


def manage_recurring_series(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    require(args, "series_id", "action")
    series_id = str(args["series_id"])
    action = str(args["action"]).strip().lower()
    all_events = ctx.store.list_events(
        ctx.user_id, start=iso(ctx.now - timedelta(days=365 * 5)), end=iso(ctx.now + timedelta(days=365 * 5)), limit=500
    )
    series = sorted([item for item in all_events if item.get("series_id") == series_id], key=lambda item: item.get("start") or "")
    if not series:
        raise ValueError("Recurring series not found.")
    if action in {"list", "get", "show"}:
        return {"ok": True, "series_id": series_id, "count": len(series), "events": series, "message": f"Recurring series has {len(series)} scheduled event(s)."}
    if action in {"delete", "delete_series", "cancel_series"}:
        if not parse_bool(args.get("confirm"), False):
            return {
                "ok": True,
                "needs_confirmation": True,
                "series_id": series_id,
                "count": len(series),
                "message": f"Confirm deleting all {len(series)} events in this series by calling again with confirm=true.",
            }
        for event in series:
            ctx.store.delete_event(ctx.user_id, event["id"])
        return {"ok": True, "deleted": True, "series_id": series_id, "count": len(series), "message": f"Deleted {len(series)} events in the series."}
    if action in {"skip", "cancel_one", "delete_one"}:
        occurrence = parse_datetime(args.get("occurrence_start"), ctx.timezone, now=ctx.now) if args.get("occurrence_start") else None
        target = next((item for item in series if item["id"] == args.get("event_id")), None)
        if target is None and occurrence:
            target = min(series, key=lambda item: abs((event_start(item, ctx) or occurrence) - occurrence))
        if not target:
            raise ValueError("Specify event_id or occurrence_start to skip one occurrence.")
        ctx.store.delete_event(ctx.user_id, target["id"])
        return {"ok": True, "deleted": True, "event_id": target["id"], "series_id": series_id, "remaining": len(series) - 1, "message": f"Removed occurrence on {date_label(target.get('start'), ctx)}."}
    if action in {"update", "update_series"}:
        fields = clean_fields(args, {"title", "description", "category", "status", "location", "tags"})
        shift = timedelta(0)
        if args.get("start"):
            new_start = parse_datetime(args["start"], ctx.timezone, now=ctx.now)
            if not new_start or not event_start(series[0], ctx):
                raise ValueError("Could not parse the new series start.")
            shift = new_start - event_start(series[0], ctx)  # type: ignore[operator]
        if not fields and not shift:
            raise ValueError("Provide fields to update or a new start time.")
        updated = []
        for event in series:
            patch = dict(fields)
            if shift:
                old_start = event_start(event, ctx)
                old_end = event_end(event, ctx)
                if old_start and old_end:
                    patch["start"] = iso(old_start + shift)
                    patch["end"] = iso(old_end + shift)
            changed = ctx.store.update_event(ctx.user_id, event["id"], patch)
            if changed:
                updated.append(changed)
        return {"ok": True, "series_id": series_id, "count": len(updated), "events": updated, "message": f"Updated {len(updated)} events in the series."}
    raise ValueError("action must be list, update, skip, delete or cancel_one.")


# --------------------------------------------------------------- alternatives/summary
def find_alternative_slots(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    event = resolve_event(ctx, args, required=False) if args.get("event_id") else None
    duration = as_int(args.get("duration_minutes"))
    if event:
        start = event_start(event, ctx)
        end = event_end(event, ctx)
        if start and end:
            duration = duration or max(30, int((end - start).total_seconds() // 60))
    duration = duration or 60
    if duration < 15:
        raise ValueError("duration_minutes must be at least 15.")
    base_date = to_date(args.get("date") or args.get("from_date"), ctx.timezone) or ctx.now.date()
    days = max(1, min(60, as_int(args.get("days"), 7) or 7))
    day_start = _clock(args.get("day_start"), time(9, 0))
    day_end = _clock(args.get("day_end"), time(21, 0))
    step = max(15, min(120, as_int(args.get("step_minutes"), 30) or 30))
    buffer_minutes = max(0, as_int(args.get("buffer_minutes"), 10) or 0)
    limit = max(1, min(30, as_int(args.get("limit"), 5) or 5))
    tz = ctx.now.tzinfo
    candidates: list[dict[str, Any]] = []
    for offset in range(days):
        day = base_date + timedelta(days=offset)
        window_start = datetime.combine(day, day_start, tzinfo=tz)
        window_end = datetime.combine(day, day_end, tzinfo=tz)
        events = ctx.store.list_events(ctx.user_id, start=iso(window_start), end=iso(window_end), limit=300)
        busy: list[tuple[datetime, datetime]] = []
        for item in events:
            if event and item.get("id") == event.get("id"):
                continue
            s, e = event_start(item, ctx), event_end(item, ctx)
            if s and e:
                busy.append((s - timedelta(minutes=buffer_minutes), e + timedelta(minutes=buffer_minutes)))
        cursor = window_start
        while cursor + timedelta(minutes=duration) <= window_end:
            end_slot = cursor + timedelta(minutes=duration)
            if end_slot <= ctx.now:
                cursor += timedelta(minutes=step)
                continue
            if any(cursor < b_end and b_start < end_slot for b_start, b_end in busy):
                cursor += timedelta(minutes=step)
                continue
            candidates.append(
                {
                    "start": iso(cursor),
                    "end": iso(end_slot),
                    "date": day.isoformat(),
                    "date_label": human_date(day, ctx.timezone),
                    "start_label": human_dt(cursor, ctx.timezone),
                    "end_label": human_dt(end_slot, ctx.timezone),
                    "duration_minutes": duration,
                }
            )
            if len(candidates) >= limit:
                break
            cursor += timedelta(minutes=step)
        if len(candidates) >= limit:
            break
    return {
        "ok": True,
        "for_event_id": event.get("id") if event else None,
        "duration_minutes": duration,
        "from_date": base_date.isoformat(),
        "days": days,
        "candidates": candidates,
        "conflict_free": True,
        "note": f"Candidates avoid existing events plus a {buffer_minutes}-min buffer; travel time is not reserved.",
    }


def _clock(value: Any, default: time) -> time:
    if value is None or value == "":
        return default
    if isinstance(value, time):
        return value
    match = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", str(value).strip().lower())
    if not match:
        return default
    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    meridiem = match.group(3)
    if meridiem == "pm" and hour < 12:
        hour += 12
    if meridiem == "am" and hour == 12:
        hour = 0
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return default
    return time(hour, minute)


def schedule_summary(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    period = str(args.get("period") or "week").strip().lower()
    if period not in {"day", "daily", "week", "weekly", "month", "monthly"}:
        raise ValueError("period must be day, week or month.")
    period = {"daily": "day", "weekly": "week", "monthly": "month"}.get(period, period)
    anchor = to_date(args.get("date"), ctx.timezone) or ctx.now.date()
    if period == "day":
        start_day, end_day = anchor, anchor + timedelta(days=1)
    elif period == "week":
        start_day = anchor - timedelta(days=anchor.weekday())
        end_day = start_day + timedelta(days=7)
    else:
        start_day = anchor.replace(day=1)
        end_day = _add_months(datetime.combine(start_day, time.min), 1).date()
    tz = ctx.now.tzinfo
    start_dt = datetime.combine(start_day, time.min, tzinfo=tz)
    end_dt = datetime.combine(end_day, time.min, tzinfo=tz)
    events = ctx.store.list_events(ctx.user_id, start=iso(start_dt), end=iso(end_dt), limit=500)
    events.sort(key=lambda item: (item.get("start") or "", item.get("title") or ""))
    conflicts = detect_conflicts_core(events, tz_name=ctx.timezone, include_travel=True)
    groups: dict[str, list[dict[str, Any]]] = {}
    total_minutes = 0
    for item in events:
        day_key = (item.get("start") or "")[:10]
        groups.setdefault(day_key, []).append(items_view(ctx, item))
        s, e = event_start(item, ctx), event_end(item, ctx)
        if s and e and not item.get("all_day"):
            total_minutes += max(0, int((e - s).total_seconds() // 60))
    days = []
    for key in sorted(groups):
        day_events = groups[key]
        days.append({"date": key, "date_label": date_label(key, ctx), "count": len(day_events), "events": day_events})
    return {
        "ok": True,
        "period": period,
        "from": start_day.isoformat(),
        "to": (end_day - timedelta(days=1)).isoformat(),
        "count": len(events),
        "days": days,
        "total_scheduled_minutes": total_minutes,
        "total_scheduled_hours": round(total_minutes / 60, 1),
        "conflicts": conflicts,
        "note": "All-day and festival items are included in the event list but not counted in scheduled hours.",
    }


def items_view(ctx: ToolContext, event: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": event.get("id"),
        "title": event.get("title"),
        "start": event.get("start"),
        "end": event.get("end"),
        "all_day": bool(event.get("all_day")),
        "start_label": dt_label(event.get("start"), ctx),
        "location": location_name(event.get("location")),
        "category": event.get("category"),
        "series_id": event.get("series_id"),
    }


def _duplicate_key(event: dict[str, Any]) -> tuple[str, str]:
    title = re.sub(r"[^a-z0-9]+", " ", str(event.get("title") or "").lower()).strip()
    start = str(event.get("start") or "")[:16]
    return title, start


def detect_duplicate_events(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    events = ctx.store.list_events(
        ctx.user_id,
        start=iso(ctx.now - timedelta(days=as_int(args.get("lookback_days"), 30) or 30)),
        end=iso(ctx.now + timedelta(days=as_int(args.get("lookahead_days"), 365) or 365)),
        limit=500,
    )
    target_id = args.get("event_id")
    if target_id and not any(item.get("id") == target_id for item in events):
        target = ctx.store.get_event(ctx.user_id, str(target_id))
        if not target:
            raise ValueError("Event not found.")
        events.append(target)
    groups: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, first in enumerate(events):
        if first["id"] in seen:
            continue
        group = [first]
        first_title, first_start = _duplicate_key(first)
        first_dt = parse_datetime(first.get("start"), ctx.timezone)
        for second in events[i + 1 :]:
            if second["id"] in seen:
                continue
            second_title, _ = _duplicate_key(second)
            second_dt = parse_datetime(second.get("start"), ctx.timezone)
            same_title = bool(first_title and second_title and (first_title == second_title or first_title in second_title or second_title in first_title))
            close_time = bool(first_dt and second_dt and abs((first_dt - second_dt).total_seconds()) <= 3600)
            if same_title and close_time:
                group.append(second)
        if len(group) > 1:
            for item in group:
                seen.add(item["id"])
            if not target_id or any(item["id"] == target_id for item in group):
                groups.append({
                    "events": [{"id": item["id"], "title": item.get("title"), "start": item.get("start"), "start_label": dt_label(item.get("start"), ctx)} for item in group],
                    "reason": "Same/similar title and start within one hour",
                    "suggested_action": "Keep one and delete or reschedule the extras.",
                })
    return {"ok": True, "count": len(groups), "groups": groups, "note": "Similar-title events within an hour are flagged for review."}


def bulk_create_events(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    require(args, "events")
    raw_events = args.get("events")
    if not isinstance(raw_events, list) or not raw_events:
        raise ValueError("events must be a non-empty array of event objects.")
    confirm = parse_bool(args.get("confirm"), False)
    allow_duplicates = parse_bool(args.get("allow_duplicates"), False)
    preview: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    existing = ctx.store.list_events(
        ctx.user_id, start=iso(ctx.now - timedelta(days=365)), end=iso(ctx.now + timedelta(days=730)), limit=500
    )
    for index, raw in enumerate(raw_events[:100]):
        if not isinstance(raw, dict):
            missing.append({"index": index, "missing": ["object"]})
            continue
        title = str(raw.get("title") or "").strip()
        start_value = raw.get("start") or raw.get("date")
        if raw.get("time") and start_value and "T" not in str(start_value):
            start_value = f"{str(start_value)[:10]}T{raw['time']}"
        start_dt = parse_datetime(start_value, ctx.timezone, now=ctx.now) if start_value else None
        if not title or not start_dt:
            missing.append({"index": index, "title": title or None, "missing": [key for key, val in (("title", title), ("start", start_dt)) if not val]})
            continue
        duplicate_of = None
        for item in existing:
            if _duplicate_key(item)[0] == _duplicate_key({"title": title})[0]:
                other_dt = parse_datetime(item.get("start"), ctx.timezone)
                if other_dt and abs((other_dt - start_dt).total_seconds()) <= 3600:
                    duplicate_of = item
                    break
        for earlier in preview:
            earlier_dt = parse_datetime(earlier.get("start"), ctx.timezone)
            if earlier.get("_title_key") == _duplicate_key({"title": title})[0] and earlier_dt and abs((earlier_dt - start_dt).total_seconds()) <= 3600:
                duplicate_of = earlier
                break
        entry = {
            "index": index,
            "title": title,
            "start": iso(start_dt),
            "start_label": human_dt(start_dt, ctx.timezone),
            "end": raw.get("end"),
            "all_day": bool(raw.get("all_day", False)),
            "location": raw.get("location") or {},
            "description": str(raw.get("description") or ""),
            "category": str(raw.get("category") or "custom"),
            "duplicate_of": duplicate_of.get("id") if duplicate_of else None,
            "_title_key": _duplicate_key({"title": title})[0],
        }
        if duplicate_of:
            duplicates.append({"index": index, "title": title, "start": entry["start"], "duplicate_of": duplicate_of.get("title")})
        preview.append(entry)
    if not confirm:
        return {
            "ok": True,
            "needs_confirmation": True,
            "preview": [{key: value for key, value in item.items() if not key.startswith("_")} for item in preview],
            "missing": missing,
            "duplicates": duplicates,
            "count": len(preview),
            "message": (
                f"Found {len(preview)} events to add, {len(duplicates)} possible duplicates and {len(missing)} with missing details. "
                "Confirm to save the valid events."
            ),
        }
    from .tools import create_event

    created: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    for entry in preview:
        if entry.get("duplicate_of") and not allow_duplicates:
            skipped.append({"title": entry["title"], "reason": "duplicate"})
            continue
        payload = {key: value for key, value in entry.items() if not key.startswith("_") and key not in {"index", "duplicate_of", "start_label"}}
        result = create_event(ctx, payload)
        if result.get("ok") and result.get("event"):
            created.append(result["event"])
            conflicts.extend(result.get("conflicts") or [])
        else:
            skipped.append({"title": entry["title"], "reason": result.get("error") or "failed"})
    return {
        "ok": True,
        "created_events": created,
        "count": len(created),
        "skipped": skipped,
        "missing": missing,
        "conflicts": conflicts,
        "message": f"Added {len(created)} events" + (f"; skipped {len(skipped)}." if skipped else "."),
    }


def export_calendar_ics(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    event_ids = as_list(args.get("event_ids")) if args.get("event_ids") else []
    if args.get("event_id"):
        event_ids.append(str(args["event_id"]))
    if args.get("plan_id"):
        plan = ctx.store.get_plan(ctx.user_id, str(args["plan_id"]))
        if plan and plan.get("event_id"):
            event_ids.append(str(plan["event_id"]))
    events = []
    if event_ids:
        for event_id in event_ids:
            event = ctx.store.get_event(ctx.user_id, str(event_id))
            if event:
                events.append(event)
    else:
        from_day = to_date(args.get("from"), ctx.timezone) or (ctx.now.date() - timedelta(days=365))
        to_day = to_date(args.get("to"), ctx.timezone) or (ctx.now.date() + timedelta(days=730))
        events = ctx.store.list_events(
            ctx.user_id,
            start=iso(datetime.combine(from_day, time.min, tzinfo=ctx.now.tzinfo)),
            end=iso(datetime.combine(to_day, time.min, tzinfo=ctx.now.tzinfo)),
            limit=1000,
        )
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//FestiSync//AI Agent//EN", "CALSCALE:GREGORIAN"]
    for event in events:
        start = event_start(event, ctx)
        end = event_end(event, ctx)
        if not start:
            continue
        end = end or start + timedelta(hours=1)
        uid = f"{event.get('id')}@festsync"
        stamp = ctx.now.astimezone().strftime("%Y%m%dT%H%M%SZ")
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{start.strftime('%Y%m%dT%H%M%S')}",
            f"DTEND:{end.strftime('%Y%m%dT%H%M%S')}",
            f"SUMMARY:{_ics_escape(event.get('title') or 'Event')}",
            f"DESCRIPTION:{_ics_escape(event.get('description') or '')}",
            f"LOCATION:{_ics_escape(location_name(event.get('location')))}",
            f"CATEGORIES:{_ics_escape(event.get('category') or 'custom')}",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    content = "\r\n".join(lines) + "\r\n"
    return {
        "ok": True,
        "count": len(events),
        "mime_type": "text/calendar",
        "filename": "festsync-calendar.ics",
        "content": content,
        "note": "Import this .ics into any calendar app. Times are floating local times in the user's timezone.",
    }


def _ics_escape(value: Any) -> str:
    return str(value or "").replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


# ---------------------------------------------------------------- navigation/conflicts
def analyze_invitations(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    raw_events = args.get("events")
    events: list[dict[str, Any]] = []
    if isinstance(raw_events, list) and raw_events:
        events = [item for item in raw_events if isinstance(item, dict)]
    else:
        target_date = to_date(args.get("date"), ctx.timezone) or ctx.now.date()
        start = datetime.combine(target_date, time.min, tzinfo=ctx.now.tzinfo)
        stored = ctx.store.list_events(ctx.user_id, start=iso(start), end=iso(start + timedelta(days=1)), limit=100)
        events = [
            {
                "title": item.get("title"),
                "start": item.get("start"),
                "end": item.get("end"),
                "venue": location_name(item.get("location")),
                "mandatory": item.get("category") not in {"invited", "custom"} or True,
                "event_id": item.get("id"),
            }
            for item in stored
            if not item.get("all_day")
        ]
    if not events:
        raise ValueError("Provide events (with title and date/start) or add events to the calendar for a date.")
    origin = args.get("origin") or "Home"
    buffer_minutes = max(0, as_int(args.get("buffer_minutes"), 10) or 0)
    default_duration = max(15, as_int(args.get("default_duration_minutes"), 60) or 60)
    mode = str(args.get("mode") or "cab")
    normalized = []
    for index, raw in enumerate(events[:10]):
        start_value = raw.get("start")
        if not start_value and raw.get("date"):
            start_value = f"{raw['date']}T{raw.get('time') or '18:00'}"
        start_dt = parse_datetime(start_value, ctx.timezone, now=ctx.now) if start_value else None
        if not start_dt:
            continue
        end_dt = parse_datetime(raw.get("end"), ctx.timezone, now=ctx.now) if raw.get("end") else start_dt + timedelta(minutes=as_int(raw.get("duration_minutes"), default_duration) or default_duration)
        normalized.append({
            "index": index,
            "title": str(raw.get("title") or f"Event {index + 1}"),
            "start": start_dt,
            "end": end_dt,
            "venue": location_name(raw.get("venue") or raw.get("location")) or "Venue not specified",
            "mandatory": parse_bool(raw.get("mandatory"), True),
            "priority": str(raw.get("priority") or ("high" if parse_bool(raw.get("mandatory"), True) else "optional")),
            "event_id": raw.get("event_id"),
        })
    if not normalized:
        raise ValueError("None of the events had a usable date/start time.")
    normalized.sort(key=lambda item: item["start"])
    conflicts = detect_conflicts_core(normalized, tz_name=ctx.timezone, include_travel=True, origin=origin)
    travel_legs = []
    previous_end = None
    previous_place = origin
    for item in normalized:
        feasible = True
        warnings: list[str] = []
        leave_by = None
        travel_minutes = 0
        if previous_end is not None:
            leg = estimate_travel(previous_place, item["venue"], mode=mode, arrive_by=item["start"], buffer_minutes=buffer_minutes, tz_name=ctx.timezone, osrm_base_url=ctx.osrm_base_url, now=ctx.now)
            travel_minutes = leg.get("travel_minutes", 0)
            buffer_total = leg.get("total_minutes", travel_minutes)
            if previous_end + timedelta(minutes=buffer_total) > item["start"]:
                feasible = False
                warnings.append("Not enough time for travel and buffer after the previous event.")
            leave_by = iso(previous_end) if not feasible else None
            travel_legs.append({
                "from": previous_place,
                "to": item["venue"],
                "travel_minutes": travel_minutes,
                "buffer_minutes": buffer_minutes,
                "total_minutes": buffer_total,
                "latest_departure_from_previous": iso(item["start"] - timedelta(minutes=buffer_total)),
                "feasible": feasible,
            })
        else:
            leg = estimate_travel(origin, item["venue"], mode=mode, arrive_by=item["start"], buffer_minutes=buffer_minutes, tz_name=ctx.timezone, osrm_base_url=ctx.osrm_base_url, now=ctx.now)
            travel_minutes = leg.get("travel_minutes", 0)
            leave_by = leg.get("depart_by")
            travel_legs.append({
                "from": origin,
                "to": item["venue"],
                "travel_minutes": travel_minutes,
                "buffer_minutes": buffer_minutes,
                "total_minutes": leg.get("total_minutes", travel_minutes),
                "leave_by": leave_by,
                "leave_by_label": leg.get("depart_by_label"),
                "feasible": True,
            })
            if leave_by and parse_datetime(leave_by, ctx.timezone) < ctx.now:
                warnings.append("Leave-by time is already in the past.")
        first_overlap = any(
            item["start"] < other["end"] and other["start"] < item["end"]
            for other in normalized
            if other is not item
        )
        if first_overlap:
            warnings.append("Overlaps another event.")
            feasible = False
        item.update(
            {
                "start_label": human_dt(item["start"], ctx.timezone),
                "end_label": human_dt(item["end"], ctx.timezone),
                "travel_from_previous_minutes": travel_minutes,
                "feasible": feasible,
                "leave_by": leave_by,
                "warnings": warnings,
            }
        )
        previous_end = item["end"]
        previous_place = item["venue"]
    optional_indices = [item["index"] for item in normalized if not item["mandatory"]]
    combos: list[dict[str, Any]] = []
    for drop_count in range(0, min(len(optional_indices), 3) + 1):
        for dropped in combinations(optional_indices, drop_count):
            selected = [item for item in normalized if item["index"] not in dropped]
            feasible, leg_results, warnings = _check_sequence(ctx, selected, origin, mode, buffer_minutes)
            combos.append({
                "dropped": [next(item["title"] for item in normalized if item["index"] == index) for index in dropped],
                "order": [item["title"] for item in selected],
                "feasible": feasible,
                "travel_minutes": sum(leg.get("total_minutes", 0) for leg in leg_results),
                "warnings": warnings,
                "legs": leg_results,
            })
            if feasible and not dropped:
                break
        if combos and combos[-1]["feasible"] and drop_count == 0:
            break
    combos.sort(key=lambda item: (len(item["dropped"]), item["travel_minutes"]))
    best = combos[0] if combos else None
    return {
        "ok": True,
        "origin": origin,
        "mode": mode,
        "event_count": len(normalized),
        "events": [
            {
                "title": item["title"],
                "start": iso(item["start"]),
                "end": iso(item["end"]),
                "venue": item["venue"],
                "mandatory": item["mandatory"],
                "feasible": item["feasible"],
                "leave_by": item["leave_by"],
                "warnings": item["warnings"],
            }
            for item in normalized
        ],
        "travel_legs": travel_legs,
        "conflicts": conflicts,
        "feasible_combinations": [combo for combo in combos if combo["feasible"]][:5],
        "best_plan": best,
        "impossible": not any(combo["feasible"] for combo in combos),
        "recommendation": (
            f"Best option: attend {', '.join(best['order'])}."
            + (f" Skip: {', '.join(best['dropped'])}." if best and best.get("dropped") else "")
            if best else "No feasible combination found; move or drop an event."
        ),
        "assumptions": "Travel times are estimates; traffic, parking and check-in can add 10-20 minutes. Keep a buffer.",
    }


def _check_sequence(ctx: ToolContext, selected: list[dict[str, Any]], origin: str, mode: str, buffer_minutes: int) -> tuple[bool, list[dict[str, Any]], list[str]]:
    legs = []
    feasible = True
    warnings: list[str] = []
    previous_end = None
    previous_place = origin
    for index, item in enumerate(selected):
        if previous_end is not None and previous_end > item["start"]:
            feasible = False
            warnings.append(f"Overlap before {item['title']}.")
        if previous_end is not None:
            leg = estimate_travel(previous_place, item["venue"], mode=mode, buffer_minutes=buffer_minutes, tz_name=ctx.timezone, osrm_base_url=ctx.osrm_base_url, now=ctx.now)
            total = leg.get("total_minutes", 0)
            if previous_end + timedelta(minutes=total) > item["start"]:
                feasible = False
                warnings.append(f"Not enough travel time to reach {item['title']}.")
            legs.append({"from": previous_place, "to": item["venue"], "total_minutes": total, "feasible": previous_end + timedelta(minutes=total) <= item["start"]})
        else:
            leg = estimate_travel(origin, item["venue"], mode=mode, buffer_minutes=buffer_minutes, tz_name=ctx.timezone, osrm_base_url=ctx.osrm_base_url, now=ctx.now)
            legs.append({"from": origin, "to": item["venue"], "total_minutes": leg.get("total_minutes", 0), "leave_by": iso(item["start"] - timedelta(minutes=leg.get("total_minutes", 0))), "feasible": True})
        previous_end = item["end"]
        previous_place = item["venue"]
    return feasible, legs, warnings


__all__ = [
    "festival_guide", "create_recurring_event", "manage_recurring_series", "find_alternative_slots",
    "schedule_summary", "detect_duplicate_events", "bulk_create_events", "export_calendar_ics",
    "analyze_invitations",
]
