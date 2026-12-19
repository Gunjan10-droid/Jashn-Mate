from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Callable

from . import suggestions
from .extract import structure_event
from .festivals import festival_names, resolve_festival, upcoming_festivals
from .llm import LLMProvider
from .store import Store
from .travel import detect_conflicts as detect_conflicts_core
from .travel import estimate_travel as estimate_travel_core
from .travel import plan_day as plan_day_core
from .utils import (
    as_float,
    as_int,
    ensure_aware,
    extract_date,
    format_currency,
    human_date,
    human_dt,
    iso,
    now_in,
    parse_datetime,
    to_date,
)

EVENT_CATEGORIES = {
    "festival", "birthday", "anniversary", "wedding", "invited",
    "meeting", "hosting", "travel", "custom", "reminder",
}
CATEGORY_ALIASES = {
    "party": "invited", "social": "invited", "personal": "custom", "work": "meeting",
    "office": "meeting", "appointment": "meeting", "celebration": "festival",
}


class ToolError(ValueError):
    pass


@dataclass
class ToolContext:
    store: Store
    user_id: str
    session_id: str
    timezone: str = "Asia/Kolkata"
    now: datetime | None = None
    provider: LLMProvider | None = None
    currency: str = "INR"
    osrm_base_url: str | None = None
    host_name: str = ""

    def __post_init__(self) -> None:
        self.now = ensure_aware(self.now, self.timezone) if self.now else now_in(self.timezone)


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., dict[str, Any]]

    @property
    def required(self) -> list[str]:
        return list(self.parameters.get("required") or [])

    def openai_spec(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def _obj(properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def _s(description: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    item = {"type": "string", "description": description}
    if extra:
        item.update(extra)
    return item


def _i(description: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    item = {"type": "integer", "description": description}
    if extra:
        item.update(extra)
    return item


def _n(description: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    item = {"type": "number", "description": description}
    if extra:
        item.update(extra)
    return item


def _b(description: str) -> dict[str, Any]:
    return {"type": "boolean", "description": description}


def _location_schema(value: Any) -> dict[str, Any]:
    return {
        "description": value,
        "oneOf": [
            {"type": "string"},
            {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "address": {"type": "string"},
                    "lat": {"type": "number"},
                    "lng": {"type": "number"},
                },
            },
        ],
    }


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [item.strip() for item in re.split(r",|\band\b", value) if item.strip()]
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    return [str(value)]


def _parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def _normalize_category(value: Any) -> str:
    key = str(value or "custom").strip().lower()
    key = CATEGORY_ALIASES.get(key, key)
    return key if key in EVENT_CATEGORIES else "custom"


def _parse_user_datetime(value: Any, ctx: ToolContext, all_day: bool = False) -> datetime | None:
    return parse_datetime(value, ctx.timezone, now=ctx.now, default_time=time.min)


def _location_name(location: Any) -> str:
    if isinstance(location, dict):
        return str(location.get("name") or location.get("address") or "")
    return str(location or "")


def _require(args: dict[str, Any], *names: str) -> None:
    missing = [name for name in names if args.get(name) in (None, "")]
    if missing:
        raise ToolError(f"Missing required field(s): {', '.join(missing)}.")


def _event_conflicts(
    ctx: ToolContext,
    start: datetime,
    end: datetime,
    event_id: str | None = None,
    include_travel: bool = True,
    origin: Any = None,
) -> list[dict[str, Any]]:
    window_start = iso(start - timedelta(days=1))
    window_end = iso(end + timedelta(days=1))
    events = ctx.store.list_events(ctx.user_id, start=window_start, end=window_end)
    if event_id:
        events = [event for event in events if event.get("id") != event_id]
        current = ctx.store.get_event(ctx.user_id, event_id)
        if current:
            events.append(current)
    conflicts = detect_conflicts_core(
        events,
        tz_name=ctx.timezone,
        include_travel=include_travel,
        origin=origin,
        osrm_base_url=ctx.osrm_base_url,
    )
    if event_id:
        conflicts = [
            conflict
            for conflict in conflicts
            if (conflict.get("event_a") or {}).get("id") == event_id
            or (conflict.get("event_b") or {}).get("id") == event_id
        ]
    return conflicts


# ============================================================================ calendar
def create_event(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "title", "start")
    all_day = _parse_bool(args.get("all_day"), False)
    start = _parse_user_datetime(args.get("start"), ctx)
    if start is None:
        raise ToolError(
            "Could not understand the start date/time. Use ISO format like 2026-12-25T18:00 or a clear phrase."
        )
    end = _parse_user_datetime(args.get("end"), ctx) if args.get("end") else None
    if end is None:
        end = start + (timedelta(days=1) if all_day else timedelta(hours=1))
    if end <= start:
        raise ToolError("The end time must be after the start time.")
    event = ctx.store.create_event(
        ctx.user_id,
        {
            "title": str(args["title"]).strip(),
            "description": str(args.get("description") or ""),
            "category": _normalize_category(args.get("category")),
            "status": str(args.get("status") or "confirmed"),
            "start": iso(start),
            "end": iso(end),
            "all_day": all_day,
            "location": args.get("location") or {},
            "attendees": _as_list(args.get("attendees")),
            "tags": _as_list(args.get("tags")),
            "source": str(args.get("source") or "agent"),
            "color": args.get("color"),
        },
    )
    reminder = None
    reminder_minutes = as_int(args.get("reminder_minutes"))
    if reminder_minutes is not None and reminder_minutes >= 0:
        reminder = ctx.store.create_reminder(
            ctx.user_id,
            {
                "event_id": event["id"],
                "title": event["title"],
                "trigger_at": iso(start - timedelta(minutes=reminder_minutes)),
                "minutes_before": reminder_minutes,
                "note": f"Starts at {human_dt(start, ctx.timezone)}",
            },
        )
    conflicts = _event_conflicts(ctx, start, end, event_id=event["id"], include_travel=True, origin=args.get("origin"))
    result: dict[str, Any] = {
        "ok": True,
        "event": event,
        "conflicts": conflicts,
        "message": f"Added '{event['title']}' on {human_dt(start, ctx.timezone)}.",
    }
    if reminder:
        result["reminder"] = reminder
    if conflicts:
        result["message"] += " Heads up: there is a clash nearby — see conflicts."
    return result


def update_event(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "event_id")
    existing = ctx.store.get_event(ctx.user_id, args["event_id"])
    if not existing:
        raise ToolError("Event not found. It may have been deleted or belongs to another user.")
    fields: dict[str, Any] = {}
    for key in ("title", "description", "category", "status", "color"):
        if key in args and args[key] is not None:
            fields[key] = _normalize_category(args[key]) if key == "category" else str(args[key])
    if args.get("location") is not None:
        fields["location"] = args["location"]
    if args.get("attendees") is not None:
        fields["attendees"] = _as_list(args["attendees"])
    if args.get("tags") is not None:
        fields["tags"] = _as_list(args["tags"])
    if args.get("all_day") is not None:
        fields["all_day"] = _parse_bool(args["all_day"])
    old_start = parse_datetime(existing.get("start"), ctx.timezone)
    old_end = parse_datetime(existing.get("end"), ctx.timezone)
    duration = (old_end - old_start) if old_start and old_end else timedelta(hours=1)
    new_start = _parse_user_datetime(args.get("start"), ctx) if args.get("start") else old_start
    new_end = _parse_user_datetime(args.get("end"), ctx) if args.get("end") else None
    if new_start and new_end is None:
        new_end = new_start + duration if args.get("start") else old_end
    if new_start is None:
        raise ToolError("Could not parse the new start date/time.")
    if new_end is None:
        new_end = new_start + duration
    if new_end <= new_start:
        raise ToolError("The end time must be after the start time.")
    fields["start"] = iso(new_start)
    fields["end"] = iso(new_end)
    event = ctx.store.update_event(ctx.user_id, args["event_id"], fields)
    if not event:
        raise ToolError("Could not update the event.")
    reminder_minutes = as_int(args.get("reminder_minutes"))
    if reminder_minutes is not None and reminder_minutes >= 0:
        ctx.store.create_reminder(
            ctx.user_id,
            {
                "event_id": event["id"],
                "title": event["title"],
                "trigger_at": iso(new_start - timedelta(minutes=reminder_minutes)),
                "minutes_before": reminder_minutes,
                "note": f"Updated reminder for {human_dt(new_start, ctx.timezone)}",
            },
        )
    conflicts = _event_conflicts(ctx, new_start, new_end, event_id=event["id"], include_travel=True)
    return {
        "ok": True,
        "event": event,
        "conflicts": conflicts,
        "message": f"Updated '{event['title']}'.",
    }


def delete_event(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "event_id")
    event = ctx.store.get_event(ctx.user_id, args["event_id"])
    if not event:
        raise ToolError("Event not found.")
    if not _parse_bool(args.get("confirm"), False):
        return {
            "ok": True,
            "deleted": False,
            "needs_confirmation": True,
            "event": {"id": event["id"], "title": event["title"], "start": event["start"]},
            "message": (
                f"Ask the user to confirm deleting '{event['title']}' on "
                f"{human_dt(event['start'], ctx.timezone)}. Then call delete_event again with confirm=true."
            ),
        }
    ctx.store.delete_event(ctx.user_id, event["id"])
    return {"ok": True, "deleted": True, "event_id": event["id"], "title": event["title"], "message": f"Deleted '{event['title']}'."}


def list_events(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    include_past = _parse_bool(args.get("include_past"), False)
    from_value = args.get("from")
    to_value = args.get("to")
    from_dt = _parse_user_datetime(from_value, ctx) if from_value else None
    to_dt = _parse_user_datetime(to_value, ctx) if to_value else None
    if from_dt is None and not include_past:
        from_dt = ctx.now.replace(hour=0, minute=0, second=0, microsecond=0)
    if to_dt is None and not include_past:
        to_dt = from_dt + timedelta(days=180) if from_dt else ctx.now + timedelta(days=180)
    if from_dt and to_dt and to_dt < from_dt:
        raise ToolError("The 'to' date must be after the 'from' date.")
    limit = min(max(1, as_int(args.get("limit"), 100) or 100), 500)
    events = ctx.store.list_events(
        ctx.user_id,
        start=iso(from_dt) if from_dt else None,
        end=iso(to_dt) if to_dt else None,
        category=str(args.get("category") or "").strip() or None,
        query=str(args.get("query") or "").strip() or None,
        limit=limit,
    )
    return {
        "ok": True,
        "count": len(events),
        "events": events,
        "range": {
            "from": iso(from_dt) if from_dt else None,
            "to": iso(to_dt) if to_dt else None,
            "include_past": include_past,
        },
        "note": "Festival markers are all-day events with category 'festival'.",
    }


def search_events(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "query")
    limit = min(max(1, as_int(args.get("limit"), 50) or 50), 200)
    events = ctx.store.list_events(
        ctx.user_id,
        query=str(args["query"]),
        category=str(args.get("category") or "").strip() or None,
        limit=limit,
    )
    return {"ok": True, "count": len(events), "events": events, "query": args["query"]}


def mark_festival(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "name")
    name = str(args["name"]).strip()
    year = as_int(args.get("year"))
    if args.get("date"):
        target = to_date(args["date"], ctx.timezone)
        if target is None:
            raise ToolError("Could not understand the festival date.")
        resolved = resolve_festival(name, from_date=target)
        canonical = resolved["name"] if resolved else name
        note = resolved["note"] if resolved else "Custom occasion entered by the user."
        verified = resolved["verified"] if resolved else True
    else:
        resolved = resolve_festival(name, year=year, from_date=ctx.now.date())
        if not resolved:
            known = ", ".join(festival_names())
            raise ToolError(f"I don't have '{name}' in the festival list. Known festivals: {known}. Pass a date to add a custom occasion.")
        target = date.fromisoformat(resolved["date"])
        canonical = resolved["name"]
        note = resolved["note"]
        verified = resolved["verified"]
    start = datetime.combine(target, time.min, tzinfo=ctx.now.tzinfo)
    end = start + timedelta(days=1)
    existing = [
        event for event in ctx.store.list_events(ctx.user_id, start=iso(start), end=iso(end), category="festival")
        if event.get("title", "").lower() == canonical.lower()
        and (event.get("start") or "").startswith(target.isoformat())
    ]
    if existing:
        return {
            "ok": True,
            "created": False,
            "festival": {"name": canonical, "date": target.isoformat(), "verified": verified, "note": note},
            "event": existing[0],
            "message": f"{canonical} ({target.isoformat()}) is already marked in the calendar.",
        }
    event = ctx.store.create_event(
        ctx.user_id,
        {
            "title": canonical,
            "description": note,
            "category": "festival",
            "status": "confirmed",
            "start": iso(start),
            "end": iso(end),
            "all_day": True,
            "location": {},
            "tags": ["festival"],
            "source": "festival",
        },
    )
    reminder = ctx.store.create_reminder(
        ctx.user_id,
        {
            "event_id": event["id"],
            "title": f"{canonical} is tomorrow",
            "trigger_at": iso(start - timedelta(days=1)),
            "minutes_before": 1440,
            "note": "Festival marker added to the calendar.",
        },
    )
    return {
        "ok": True,
        "created": True,
        "festival": {"name": canonical, "date": target.isoformat(), "verified": verified, "note": note},
        "event": event,
        "reminder": reminder,
        "message": f"Marked {canonical} on {target.isoformat()} (all-day).",
    }


def list_festivals(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    days = min(max(1, as_int(args.get("days"), 365) or 365), 730)
    if _parse_bool(args.get("names_only"), False):
        return {"ok": True, "names": festival_names()}
    festivals = upcoming_festivals(ctx.now.date(), days=days)
    return {
        "ok": True,
        "festivals": festivals,
        "days": days,
        "note": "Lunar festivals marked verified=false can shift by a day by region.",
    }


def festival_lookup(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "name")
    year = as_int(args.get("year"))
    resolved = resolve_festival(str(args["name"]), year=year, from_date=ctx.now.date())
    if not resolved:
        raise ToolError(f"Unknown festival '{args['name']}'. Known: {', '.join(festival_names())}")
    return {"ok": True, **resolved}


def detect_conflicts(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    include_travel = _parse_bool(args.get("include_travel"), True)
    event_id = args.get("event_id")
    if event_id:
        event = ctx.store.get_event(ctx.user_id, str(event_id))
        if not event:
            raise ToolError("Event not found.")
        start = parse_datetime(event["start"], ctx.timezone)
        end = parse_datetime(event["end"], ctx.timezone)
        conflicts = _event_conflicts(
            ctx, start, end, event_id=event["id"], include_travel=include_travel, origin=args.get("origin")
        )
        return {"ok": True, "count": len(conflicts), "conflicts": conflicts, "scope": f"around '{event['title']}'"}
    start_dt = _parse_user_datetime(args.get("from"), ctx) if args.get("from") else None
    end_dt = _parse_user_datetime(args.get("to"), ctx) if args.get("to") else None
    if start_dt is None:
        start_dt = ctx.now.replace(hour=0, minute=0, second=0, microsecond=0)
    if end_dt is None:
        end_dt = start_dt + timedelta(days=30)
    events = ctx.store.list_events(ctx.user_id, start=iso(start_dt), end=iso(end_dt))
    conflicts = detect_conflicts_core(
        events,
        tz_name=ctx.timezone,
        include_travel=include_travel,
        origin=args.get("origin"),
        osrm_base_url=ctx.osrm_base_url,
    )
    return {
        "ok": True,
        "count": len(conflicts),
        "conflicts": conflicts,
        "scope": {"from": iso(start_dt), "to": iso(end_dt)},
        "note": "Travel conflicts use estimated travel times.",
    }


def find_free_slots(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "date")
    target = to_date(args["date"], ctx.timezone)
    if not target:
        raise ToolError("Could not understand the date.")
    duration = max(15, as_int(args.get("duration_minutes"), 60) or 60)
    day_start = _parse_clock(args.get("day_start"), time(9, 0))
    day_end = _parse_clock(args.get("day_end"), time(21, 0))
    if day_end <= day_start:
        raise ToolError("day_end must be after day_start.")
    tz = ctx.now.tzinfo
    window_start = datetime.combine(target, day_start, tzinfo=tz)
    window_end = datetime.combine(target, day_end, tzinfo=tz)
    events = ctx.store.list_events(ctx.user_id, start=iso(window_start), end=iso(window_end))
    busy: list[tuple[datetime, datetime]] = []
    for event in events:
        if event.get("all_day"):
            continue
        start = parse_datetime(event.get("start"), ctx.timezone)
        end = parse_datetime(event.get("end"), ctx.timezone) or (start + timedelta(hours=1) if start else None)
        if start and end and end > window_start and start < window_end:
            busy.append((max(start, window_start), min(end, window_end)))
    busy.sort()
    merged: list[tuple[datetime, datetime]] = []
    for start, end in busy:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    slots = []
    cursor = window_start
    for start, end in merged:
        if start - cursor >= timedelta(minutes=duration):
            slots.append(_slot(ctx, cursor, start, duration))
        cursor = max(cursor, end)
    if window_end - cursor >= timedelta(minutes=duration):
        slots.append(_slot(ctx, cursor, window_end, duration))
    return {
        "ok": True,
        "date": target.isoformat(),
        "duration_minutes": duration,
        "day_start": day_start.strftime("%H:%M"),
        "day_end": day_end.strftime("%H:%M"),
        "slots": slots,
        "busy_count": len(merged),
        "message": f"{len(slots)} free slot(s) of at least {duration} min on {human_date(target)}.",
    }


def _parse_clock(value: Any, default: time) -> time:
    if not value:
        return default
    match = re.match(r"^(\d{1,2}):?(\d{2})?$", str(value).strip())
    if not match:
        return default
    hour, minute = int(match.group(1)), int(match.group(2) or 0)
    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return time(hour, minute)
    return default


def _slot(ctx: ToolContext, start: datetime, end: datetime, duration: int) -> dict[str, Any]:
    latest_start = min(end, start + timedelta(minutes=duration))
    return {
        "start": iso(start),
        "end": iso(latest_start),
        "start_label": human_dt(start, ctx.timezone),
        "end_label": human_dt(latest_start, ctx.timezone),
        "available_minutes": int((end - start).total_seconds() // 60),
    }


def plan_day_tool(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    target = to_date(args.get("date"), ctx.timezone) if args.get("date") else ctx.now.date()
    if not target:
        raise ToolError("Could not understand the date. Use YYYY-MM-DD.")
    tz = ctx.now.tzinfo
    window_start = datetime.combine(target, time.min, tzinfo=tz)
    window_end = datetime.combine(target + timedelta(days=1), time.min, tzinfo=tz)
    events = ctx.store.list_events(ctx.user_id, start=iso(window_start), end=iso(window_end + timedelta(hours=6)))
    day_events = []
    for event in events:
        start = parse_datetime(event.get("start"), ctx.timezone)
        if start and start.date() == target:
            day_events.append(event)
    buffer_minutes = max(0, as_int(args.get("buffer_minutes"), 10) or 10)
    result = plan_day_core(
        day_events,
        day=target,
        origin=args.get("origin"),
        tz_name=ctx.timezone,
        buffer_minutes=buffer_minutes,
        osrm_base_url=ctx.osrm_base_url,
        now=ctx.now,
    )
    result["note"] = "Leave-by times use estimated travel. Check live traffic before leaving."
    result["all_day_events"] = [
        {"id": event["id"], "title": event["title"], "category": event.get("category")}
        for event in day_events if event.get("all_day")
    ]
    return result


def estimate_travel_tool(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "origin", "destination")
    result = estimate_travel_core(
        args["origin"],
        args["destination"],
        mode=str(args.get("mode") or "driving"),
        depart_at=args.get("depart_at"),
        arrive_by=args.get("arrive_by"),
        buffer_minutes=as_int(args.get("buffer_minutes"), 10) or 0,
        tz_name=ctx.timezone,
        osrm_base_url=ctx.osrm_base_url,
        now=ctx.now,
    )
    if result.get("ok"):
        result["disclaimer"] = "This is an estimate, not live traffic. Leave extra time for peak hours and events."
    return result


# ============================================================================== planning
def create_plan(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "occasion", "date", "headcount", "budget")
    target = to_date(args["date"], ctx.timezone)
    if not target:
        raise ToolError("Could not understand the event date. Use YYYY-MM-DD.")
    headcount = as_int(args.get("headcount"))
    budget = as_int(args.get("budget"))
    if headcount is None or not 1 <= headcount <= 5000:
        raise ToolError("headcount must be a whole number between 1 and 5000.")
    if budget is None or budget <= 0:
        raise ToolError("budget must be a positive number in INR.")
    start_time = _parse_clock(args.get("start_time"), time(18, 0))
    venue = args.get("venue")
    if isinstance(venue, str) and venue.strip().lower() in {"suggest", "suggestion", "suggest a place", "auto", "none"}:
        venue = None
    indoor = args.get("indoor")
    indoor_value = _parse_bool(indoor) if indoor is not None else None
    occurrence = str(args["occasion"]).strip()
    if not occurrence:
        raise ToolError("occasion is required.")
    venue_name = _location_name(venue) if isinstance(venue, dict) else str(venue).strip() if venue else None
    online = args.get("online")
    online_value = _parse_bool(online) if online is not None else None
    plan_data = suggestions.build_plan_draft(
        occasion=occurrence,
        date_str=target.isoformat(),
        headcount=headcount,
        budget=budget,
        venue=venue_name,
        city=str(args.get("city") or "").strip(),
        audience=str(args.get("audience") or "").strip(),
        indoor=indoor_value,
        theme=str(args.get("theme") or "").strip() or None,
        dress_code=str(args.get("dress_code") or "").strip() or None,
        cuisine=str(args.get("cuisine") or "").strip() or None,
        dietary=str(args.get("dietary") or "").strip() or None,
        notes=str(args.get("notes") or "").strip(),
        currency=ctx.currency,
        host=str(args.get("host") or ctx.host_name or ""),
        online=online_value,
    )
    plan_data["date_display"] = human_date(target)
    plan_data["time_display"] = start_time.strftime("%I:%M %p").lstrip("0")
    plan_data["start_time"] = start_time.strftime("%H:%M")
    plan_data["event_id"] = None
    plan = ctx.store.create_plan(ctx.user_id, plan_data)
    start_dt = datetime.combine(target, start_time, tzinfo=ctx.now.tzinfo)
    end_dt = start_dt + timedelta(hours=4)
    location = venue_name or plan.get("venue") or ""
    event = ctx.store.create_event(
        ctx.user_id,
        {
            "title": plan.get("occasion") or occurrence,
            "description": f"{occurrence} planned with FestiSync. Budget {format_currency(budget, ctx.currency)} for {headcount} guests.",
            "category": "hosting",
            "status": "confirmed",
            "start": iso(start_dt),
            "end": iso(end_dt),
            "all_day": False,
            "location": {"name": location, "address": location} if location else {},
            "attendees": [],
            "tags": ["plan", "hosting"],
            "source": "plan",
            "plan_id": plan["id"],
        },
    )
    ctx.store.create_reminder(
        ctx.user_id,
        {
            "event_id": event["id"],
            "title": f"{occurrence} is coming up",
            "trigger_at": iso(start_dt - timedelta(days=1)),
            "minutes_before": 1440,
            "note": "One day before. Reconfirm headcount, vendors and weather plan.",
        },
    )
    ctx.store.create_reminder(
        ctx.user_id,
        {
            "event_id": event["id"],
            "title": f"{occurrence} starts soon",
            "trigger_at": iso(start_dt - timedelta(hours=2)),
            "minutes_before": 120,
            "note": "Start setup and keep the checklist handy.",
        },
    )
    # Regenerate invitation with the actual date and time.
    plan_data["invitation"] = suggestions.generate_invitation(
        occasion=occurrence,
        date=human_date(target),
        time=plan_data["time_display"],
        venue=plan.get("venue") or "Venue to be confirmed",
        host=str(args.get("host") or ctx.host_name or ""),
        theme=plan.get("theme") or "",
        dress_code=plan.get("dress_code") or "",
        message=str(args.get("notes") or ""),
        rsvp="",
    )
    updated = ctx.store.update_plan(ctx.user_id, plan["id"], {"event_id": event["id"], "invitation": plan_data["invitation"]})
    plan = updated or plan
    conflicts = _event_conflicts(ctx, start_dt, end_dt, event_id=event["id"], include_travel=True)
    return {
        "ok": True,
        "plan": plan,
        "event": event,
        "conflicts": conflicts,
        "message": (
            f"Created a plan for {occurrence} on {human_date(target)} for {headcount} guests "
            f"with a budget of {format_currency(budget, ctx.currency)}."
        ),
    }


def update_plan(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "plan_id")
    existing = ctx.store.get_plan(ctx.user_id, args["plan_id"])
    if not existing:
        raise ToolError("Plan not found.")
    simple_status = args.get("status")
    merged = dict(existing)
    changed_fields: dict[str, Any] = {}
    for key in ("occasion", "headcount", "budget", "venue", "theme", "dress_code", "cuisine", "dietary", "notes", "audience", "city"):
        if key in args and args[key] is not None:
            merged[key] = args[key]
    if "theme" in args and "dress_code" not in args:
        merged["dress_code"] = None  # let the new theme drive the dress-code suggestion
    if args.get("date"):
        target = to_date(args["date"], ctx.timezone)
        if not target:
            raise ToolError("Could not understand the new date.")
        merged["date"] = target.isoformat()
    else:
        target = to_date(existing.get("date"), ctx.timezone)
    if args.get("start_time"):
        merged["start_time"] = _parse_clock(args["start_time"], time(18, 0)).strftime("%H:%M")
    headcount = as_int(merged.get("headcount"))
    budget = as_int(merged.get("budget"))
    if not headcount or not 1 <= headcount <= 5000:
        raise ToolError("headcount must be a whole number between 1 and 5000.")
    if not budget or budget <= 0:
        raise ToolError("budget must be a positive number in INR.")
    if target is None:
        raise ToolError("Plan has no valid date.")
    venue_value = merged.get("venue")
    if isinstance(venue_value, str) and venue_value.strip().lower() in {"suggest", "auto", "suggestion", "none"}:
        venue_value = None
    if "venue" not in args and existing.get("venue_status") == "suggested":
        venue_value = None  # re-suggest if the old one was only a suggestion
    start_time = _parse_clock(merged.get("start_time"), time(18, 0))
    venue_name = _location_name(venue_value) if venue_value else None
    plan_data = suggestions.build_plan_draft(
        occasion=str(merged.get("occasion") or existing.get("occasion")),
        date_str=target.isoformat(),
        headcount=headcount,
        budget=budget,
        venue=venue_name,
        city=str(merged.get("city") or ""),
        audience=str(merged.get("audience") or ""),
        indoor=None,
        theme=str(merged.get("theme") or "") or None,
        dress_code=str(merged.get("dress_code") or "") or None,
        cuisine=str(merged.get("cuisine") or "") or None,
        dietary=str(merged.get("dietary") or "") or None,
        notes=str(merged.get("notes") or ""),
        currency=ctx.currency,
        host=ctx.host_name,
        online=_parse_bool(merged.get("_online")) if merged.get("_online") is not None else None,
    )
    plan_data["start_time"] = start_time.strftime("%H:%M")
    plan_data["date_display"] = human_date(target)
    plan_data["time_display"] = start_time.strftime("%I:%M %p").lstrip("0")
    plan_data["event_id"] = existing.get("event_id")
    plan_data["invitation"] = suggestions.generate_invitation(
        occasion=plan_data["occasion"],
        date=human_date(target),
        time=plan_data["time_display"],
        venue=plan_data.get("venue") or "Venue to be confirmed",
        host=ctx.host_name,
        theme=plan_data.get("theme") or "",
        dress_code=plan_data.get("dress_code") or "",
        message=str(merged.get("notes") or ""),
        rsvp="",
    )
    if simple_status:
        plan_data["status"] = simple_status
    updated = ctx.store.update_plan(ctx.user_id, args["plan_id"], plan_data)
    if not updated:
        raise ToolError("Could not update the plan.")
    if existing.get("event_id"):
        start_dt = datetime.combine(target, start_time, tzinfo=ctx.now.tzinfo)
        venue_name_final = updated.get("venue") or ""
        ctx.store.update_event(
            ctx.user_id,
            existing["event_id"],
            {
                "title": updated.get("occasion") or existing.get("occasion"),
                "start": iso(start_dt),
                "end": iso(start_dt + timedelta(hours=4)),
                "location": {"name": venue_name_final, "address": venue_name_final} if venue_name_final else {},
                "description": f"{updated.get('occasion')} planned with FestiSync. Budget {format_currency(budget, ctx.currency)} for {headcount} guests.",
            },
        )
    return {"ok": True, "plan": updated, "message": f"Updated the plan for {updated.get('occasion')}."}


def get_plan(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "plan_id")
    plan = ctx.store.get_plan(ctx.user_id, args["plan_id"])
    if not plan:
        raise ToolError("Plan not found.")
    return {"ok": True, "plan": plan}


def list_plans(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    limit = min(max(1, as_int(args.get("limit"), 50) or 50), 200)
    plans = ctx.store.list_plans(ctx.user_id, limit=limit)
    return {"ok": True, "count": len(plans), "plans": plans}


def delete_plan(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "plan_id")
    plan = ctx.store.get_plan(ctx.user_id, args["plan_id"])
    if not plan:
        raise ToolError("Plan not found.")
    if not _parse_bool(args.get("confirm"), False):
        return {
            "ok": True,
            "deleted": False,
            "needs_confirmation": True,
            "plan": {"id": plan["id"], "occasion": plan.get("occasion"), "date": plan.get("date")},
            "message": f"Ask the user to confirm deleting the plan for {plan.get('occasion')}. Then call delete_plan with confirm=true.",
        }
    delete_linked = _parse_bool(args.get("delete_linked_event"), False)
    ctx.store.delete_plan(ctx.user_id, plan["id"])
    linked_deleted = False
    if delete_linked and plan.get("event_id"):
        linked_deleted = ctx.store.delete_event(ctx.user_id, plan["event_id"])
    return {
        "ok": True,
        "deleted": True,
        "plan_id": plan["id"],
        "linked_event_deleted": linked_deleted,
        "message": f"Deleted the plan for {plan.get('occasion')}."
        + ("" if delete_linked or not plan.get("event_id") else " The linked calendar event was kept."),
    }


def suggest_venue(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    indoor_raw = args.get("indoor")
    indoor = _parse_bool(indoor_raw) if indoor_raw is not None else None
    online_raw = args.get("online")
    online = _parse_bool(online_raw) if online_raw is not None else None
    return suggestions.suggest_venues(
        city=str(args.get("city") or ""),
        headcount=as_int(args.get("headcount"), 20) or 20,
        budget=as_int(args.get("budget")),
        occasion=str(args.get("occasion") or ""),
        indoor=indoor,
        online=online,
    )


def suggest_theme(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    return suggestions.suggest_themes(
        occasion=str(args.get("occasion") or ""),
        audience=str(args.get("audience") or ""),
        budget=as_int(args.get("budget")),
    )


def suggest_food(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    return suggestions.suggest_food(
        headcount=as_int(args.get("headcount"), 20) or 20,
        budget=as_int(args.get("budget")),
        cuisine=str(args.get("cuisine") or ""),
        dietary=str(args.get("dietary") or ""),
        occasion=str(args.get("occasion") or ""),
    )


def suggest_games(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    return suggestions.suggest_games(
        occasion=str(args.get("occasion") or ""),
        audience=str(args.get("audience") or ""),
        venue=str(args.get("venue") or ""),
        headcount=as_int(args.get("headcount"), 20) or 20,
    )


def suggest_gifts(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    return suggestions.suggest_gifts(
        occasion=str(args.get("occasion") or ""),
        headcount=as_int(args.get("headcount"), 20) or 20,
        budget=as_int(args.get("budget")),
        audience=str(args.get("audience") or ""),
    )


def suggest_dress_code(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    return suggestions.suggest_dress_code(
        occasion=str(args.get("occasion") or ""),
        theme=str(args.get("theme") or ""),
    )


def budget_breakdown(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    total = as_int(args.get("total"))
    headcount = as_int(args.get("headcount"))
    occasion = str(args.get("occasion") or "")
    venue_kind = str(args.get("venue_kind") or "venue")
    if args.get("plan_id"):
        plan = ctx.store.get_plan(ctx.user_id, str(args["plan_id"]))
        if not plan:
            raise ToolError("Plan not found.")
        total = total if total is not None else as_int(plan.get("budget"))
        headcount = headcount or as_int(plan.get("headcount"))
        occasion = occasion or str(plan.get("occasion") or "")
        venue_text = str(plan.get("venue") or "").lower()
        if venue_text and not args.get("venue_kind"):
            venue_kind = "home" if any(word in venue_text for word in ("home", "house", "residence")) else "venue"
    elif args.get("event_id"):
        event = ctx.store.get_event(ctx.user_id, str(args["event_id"]))
        if not event:
            raise ToolError("Event not found.")
        plan = next((item for item in ctx.store.list_plans(ctx.user_id, limit=500) if item.get("event_id") == event.get("id")), None)
        if plan:
            total = total if total is not None else as_int(plan.get("budget"))
            headcount = headcount or as_int(plan.get("headcount"))
            occasion = occasion or str(plan.get("occasion") or "")
            venue_text = str(plan.get("venue") or "").lower()
            if venue_text and not args.get("venue_kind"):
                venue_kind = "home" if any(word in venue_text for word in ("home", "house", "residence")) else "venue"
    if total is None or total <= 0:
        raise ToolError("total must be a positive number, or provide plan_id/event_id for a plan with a budget.")
    return suggestions.budget_breakdown(
        total=total,
        headcount=headcount or 1,
        occasion=occasion,
        venue_kind=venue_kind,
        currency=ctx.currency,
    )


def generate_invitation(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    plan = None
    if args.get("plan_id"):
        plan = ctx.store.get_plan(ctx.user_id, args["plan_id"])
        if not plan:
            raise ToolError("Plan not found.")
    if plan:
        date_text = args.get("date") or args.get("date_display") or plan.get("date_display") or human_date(plan.get("date") or "")
        time_text = args.get("time") or plan.get("time_display") or ""
        venue = _location_name(args.get("venue")) if args.get("venue") else plan.get("venue") or ""
        occasion = str(args.get("occasion") or plan.get("occasion") or "Celebration")
        theme = str(args.get("theme") or plan.get("theme") or "")
        dress_code = str(args.get("dress_code") or plan.get("dress_code") or "")
    else:
        _require(args, "occasion")
        target = to_date(args.get("date"), ctx.timezone)
        date_text = human_date(target) if target else str(args.get("date") or "")
        time_text = str(args.get("time") or "")
        venue = _location_name(args.get("venue")) if args.get("venue") else ""
        occasion = str(args["occasion"])
        theme = str(args.get("theme") or "")
        dress_code = str(args.get("dress_code") or "")
    result = suggestions.generate_invitation(
        occasion=occasion,
        date=date_text,
        time=time_text,
        venue=venue,
        host=str(args.get("host") or ctx.host_name or ""),
        theme=theme,
        dress_code=dress_code,
        message=str(args.get("message") or ""),
        rsvp=str(args.get("rsvp") or ""),
        template=str(args.get("template") or ""),
    )
    result["plan_id"] = plan["id"] if plan else None
    return result


def create_reminder(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    event_id = args.get("event_id")
    event = ctx.store.get_event(ctx.user_id, str(event_id)) if event_id else None
    if event_id and not event:
        raise ToolError("Event not found.")
    trigger_at: datetime | None = None
    minutes_before = as_int(args.get("minutes_before"))
    if args.get("trigger_at"):
        trigger_at = parse_datetime(args["trigger_at"], ctx.timezone, now=ctx.now)
        if trigger_at is None:
            raise ToolError("Could not understand trigger_at.")
    elif event:
        if minutes_before is None:
            minutes_before = 60
        event_start = parse_datetime(event["start"], ctx.timezone)
        trigger_at = event_start - timedelta(minutes=max(0, minutes_before))
    else:
        raise ToolError("Provide trigger_at, or an event_id with minutes_before.")
    title = str(args.get("title") or (event.get("title") if event else "Reminder") + " reminder")
    reminder = ctx.store.create_reminder(
        ctx.user_id,
        {
            "event_id": event["id"] if event else None,
            "title": title,
            "trigger_at": iso(trigger_at),
            "minutes_before": minutes_before,
            "note": str(args.get("note") or ""),
            "channel": str(args.get("channel") or "in_app"),
        },
    )
    return {
        "ok": True,
        "reminder": reminder,
        "trigger_at_label": human_dt(trigger_at, ctx.timezone),
        "message": f"Reminder set for {human_dt(trigger_at, ctx.timezone)}.",
    }


def list_reminders(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    reminders = ctx.store.list_reminders(ctx.user_id, upcoming_only=not _parse_bool(args.get("include_past"), False))
    return {"ok": True, "count": len(reminders), "reminders": reminders}


def parse_event_text_tool(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    _require(args, "text")
    draft = structure_event(
        str(args["text"]),
        provider=ctx.provider,
        hint=str(args.get("hint") or ""),
        now=ctx.now,
        tz_name=ctx.timezone,
    )
    return {"ok": True, "draft": draft, "note": "Draft only. Confirm missing fields, then use create_event to save."}


# ============================================================================= registry
class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}
        self._register_defaults()
        self._register_extra_tools()

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def openai_specs(self) -> list[dict[str, Any]]:
        return [tool.openai_spec() for tool in self._tools.values()]

    def call(self, name: str, arguments: dict[str, Any] | str | None, ctx: ToolContext) -> dict[str, Any]:
        tool = self._tools.get(name)
        if not tool:
            return {"ok": False, "error": f"Unknown tool '{name}'. Available: {', '.join(self._tools)}"}
        if arguments is None:
            args: dict[str, Any] = {}
        elif isinstance(arguments, str):
            try:
                parsed = json.loads(arguments or "{}")
            except ValueError as exc:
                return {"ok": False, "error": f"Invalid JSON arguments for {name}: {exc}"}
            args = parsed if isinstance(parsed, dict) else {}
        elif isinstance(arguments, dict):
            args = arguments
        else:
            return {"ok": False, "error": "Tool arguments must be an object."}
        missing = [field for field in tool.required if args.get(field) in (None, "")]
        if missing:
            return {"ok": False, "error": f"Missing required argument(s) for {name}: {', '.join(missing)}"}
        try:
            result = tool.handler(ctx, args)
            if not isinstance(result, dict):
                result = {"ok": True, "result": result}
            result.setdefault("ok", True)
            return result
        except ToolError as exc:
            return {"ok": False, "error": str(exc)}
        except Exception as exc:  # Keep one bad tool call from ending the conversation.
            return {"ok": False, "error": f"{name} failed: {exc}"}

    def _register_defaults(self) -> None:
        loc = _location_schema
        self.register(Tool(
            name="create_event",
            description=(
                "Add an event to the user's calendar. Use for invited events, meetings, birthdays, anniversaries, "
                "festivals, travel and custom reminders. start and end accept ISO 8601 or clear phrases like "
                "'2026-12-25T19:00' or 'tomorrow 7 pm'. Returns the event plus any conflicts."
            ),
            parameters=_obj(
                {
                    "title": _s("Clear, short event title."),
                    "start": _s("Start date-time (ISO 8601 preferred). Date-only means an all-day event."),
                    "end": _s("End date-time. Defaults to 1 hour after start (or next day if all_day)."),
                    "all_day": _b("True for an all-day event (date-only start)."),
                    "location": loc("Venue name or {name, address, lat, lng}."),
                    "description": _s("Notes, dress code, RSVP or anything useful."),
                    "category": _s("One of festival, birthday, anniversary, wedding, invited, meeting, hosting, travel, custom.", {"enum": sorted(EVENT_CATEGORIES)}),
                    "attendees": {"type": "array", "items": {"type": "string"}, "description": "Names of people attending."},
                    "tags": {"type": "array", "items": {"type": "string"}, "description": "Optional labels."},
                    "reminder_minutes": _i("Minutes before start to remind the user."),
                    "origin": loc("Optional starting location for travel-conflict checks."),
                },
                ["title", "start"],
            ),
            handler=create_event,
        ))
        self.register(Tool(
            name="update_event",
            description="Edit an existing event by event_id. Only pass fields that change; changing start keeps the duration unless end is given.",
            parameters=_obj(
                {
                    "event_id": _s("ID of the event to update."),
                    "title": _s("New title."),
                    "start": _s("New start date-time."),
                    "end": _s("New end date-time."),
                    "all_day": _b("Whether the event is all-day."),
                    "location": loc("New venue."),
                    "description": _s("New notes."),
                    "category": _s("New category.", {"enum": sorted(EVENT_CATEGORIES)}),
                    "status": _s("confirmed, tentative or cancelled."),
                    "attendees": {"type": "array", "items": {"type": "string"}},
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "reminder_minutes": _i("Create an additional reminder this many minutes before the new start."),
                },
                ["event_id"],
            ),
            handler=update_event,
        ))
        self.register(Tool(
            name="delete_event",
            description="Delete an event. Requires confirm=true; if confirm is false it only reports what would be deleted so you can ask the user.",
            parameters=_obj(
                {
                    "event_id": _s("ID of the event to delete."),
                    "confirm": _b("True only after the user explicitly confirms."),
                },
                ["event_id"],
            ),
            handler=delete_event,
        ))
        self.register(Tool(
            name="list_events",
            description="List the user's calendar events. Defaults to upcoming events in the next 180 days. Use from/to to narrow.",
            parameters=_obj({
                "from": _s("Range start (ISO or phrase)."),
                "to": _s("Range end (ISO or phrase)."),
                "category": _s("Filter by category.", {"enum": sorted(EVENT_CATEGORIES)}),
                "query": _s("Filter by text."),
                "limit": _i("Max results (default 100)."),
                "include_past": _b("Include past events (default false)."),
            }),
            handler=list_events,
        ))
        self.register(Tool(
            name="search_events",
            description="Search all events by title, description, location, tags or attendees.",
            parameters=_obj({
                "query": _s("Text to search for."),
                "category": _s("Optional category filter.", {"enum": sorted(EVENT_CATEGORIES)}),
                "limit": _i("Max results (default 50)."),
            }, ["query"]),
            handler=search_events,
        ))
        self.register(Tool(
            name="mark_festival",
            description=(
                "Mark a festival as an all-day calendar event with a reminder. Knows major Indian/world festivals "
                "(Diwali, Holi, Eid al-Fitr, Eid al-Adha, Navratri, Durga Puja, Ganesh Chaturthi, Raksha Bandhan, "
                "Janmashtami, Onam, Christmas, New Year, Lohri, Makar Sankranti, Pongal, Republic Day, etc.). "
                "Use date for a custom occasion."
            ),
            parameters=_obj({
                "name": _s("Festival or occasion name."),
                "year": _i("Year to resolve a lunar festival date."),
                "date": _s("Exact date (YYYY-MM-DD) for custom occasions or to override."),
            }, ["name"]),
            handler=mark_festival,
        ))
        self.register(Tool(
            name="list_festivals",
            description="List upcoming festivals with dates. Set names_only=true to get the supported festival names.",
            parameters=_obj({
                "days": _i("Look ahead days (default 365, max 730)."),
                "names_only": _b("Only return the list of supported festival names."),
            }),
            handler=list_festivals,
        ))
        self.register(Tool(
            name="festival_lookup",
            description="Resolve the date of a specific festival in a year without changing the calendar.",
            parameters=_obj({"name": _s("Festival name."), "year": _i("Year (default: next occurrence).")}, ["name"]),
            handler=festival_lookup,
        ))
        self.register(Tool(
            name="detect_conflicts",
            description=(
                "Find scheduling clashes among calendar events, including tight travel transitions when locations "
                "differ. Pass event_id to check around one event, or from/to for a range."
            ),
            parameters=_obj({
                "event_id": _s("Check conflicts around this event."),
                "from": _s("Range start."),
                "to": _s("Range end."),
                "include_travel": _b("Also flag transitions where travel makes it impossible to arrive on time (default true)."),
                "origin": loc("Starting location for the first event (optional)."),
            }),
            handler=detect_conflicts,
        ))
        self.register(Tool(
            name="find_free_slots",
            description="Find free time slots on a date between day_start and day_end given booked events.",
            parameters=_obj({
                "date": _s("Date YYYY-MM-DD."),
                "duration_minutes": _i("Minimum slot length (default 60)."),
                "day_start": _s("Start of day HH:MM (default 09:00)."),
                "day_end": _s("End of day HH:MM (default 21:00)."),
            }, ["date"]),
            handler=find_free_slots,
        ))
        self.register(Tool(
            name="plan_day",
            description=(
                "Build an ordered itinerary for a day with leave-by times and feasibility checks. "
                "Use this when the user has multiple events on a day or asks whether they can manage all of them. "
                "Events are read from the calendar for that date."
            ),
            parameters=_obj({
                "date": _s("Date YYYY-MM-DD (default today)."),
                "origin": loc("Where the user starts the day (e.g. home)."),
                "buffer_minutes": _i("Extra buffer beyond travel time (default 10)."),
            }),
            handler=plan_day_tool,
        ))
        self.register(Tool(
            name="estimate_travel",
            description=(
                "Estimate distance, travel minutes and the time to leave for a trip between two places. "
                "Provide arrive_by to get a leave-by time, or depart_at for an arrival estimate. "
                "Times are estimates; with lat/lng and OSRM configured they are closer to real road times."
            ),
            parameters=_obj({
                "origin": loc("Starting place."),
                "destination": loc("Destination place."),
                "mode": _s("driving, cab, bike, transit, train, walking or cycling.", {"enum": ["driving", "cab", "bike", "transit", "train", "walking", "cycling"]}),
                "depart_at": _s("When the user leaves (ISO or phrase)."),
                "arrive_by": _s("When the user must arrive (ISO or phrase)."),
                "buffer_minutes": _i("Extra buffer minutes (default 10)."),
            }, ["origin", "destination"]),
            handler=estimate_travel_tool,
        ))
        self.register(Tool(
            name="create_plan",
            description=(
                "Create a complete hosted-event plan: venue (or suggestions), theme, dress code, food/menu, games, "
                "return gifts, invitation card (text + HTML), checklist, timeline and budget breakdown. "
                "Also adds a hosting event to the calendar and two reminders. Ask about the place first. "
                "Venue can be omitted or set to 'suggest' to get options."
            ),
            parameters=_obj({
                "occasion": _s("What the event is (birthday, Diwali party, wedding, farewell...)."),
                "date": _s("Event date YYYY-MM-DD."),
                "headcount": _i("Number of guests (1-5000)."),
                "budget": _i("Total budget in INR, above 0."),
                "start_time": _s("Start time HH:MM (default 18:00)."),
                "city": _s("City or area for venue suggestions and cost estimates."),
                "venue": loc("Venue name if the user already chose one; omit or 'suggest' to get ideas."),
                "indoor": _b("Prefer indoor (true) or outdoor (false) venues."),
                "online": _b("True only if the event is virtual / video call."),
                "audience": _s("Who is coming: friends, family, kids, colleagues."),
                "theme": _s("Theme name, or omit for suggestions."),
                "dress_code": _s("Dress code, or omit for a suggestion."),
                "cuisine": _s("Cuisine preference (e.g. North Indian, Italian)."),
                "dietary": _s("Dietary needs (veg, jain, non-veg, allergies)."),
                "notes": _s("Any extra instructions to reflect in invitation/plan."),
                "host": _s("Host name to print on the invitation."),
            }, ["occasion", "date", "headcount", "budget"]),
            handler=create_plan,
        ))
        self.register(Tool(
            name="update_plan",
            description="Change a saved plan (date, time, headcount, budget, venue, theme, dress code, cuisine, notes, status) and refresh all suggestions.",
            parameters=_obj({
                "plan_id": _s("Plan ID."),
                "date": _s("New date YYYY-MM-DD."),
                "start_time": _s("New start time HH:MM."),
                "headcount": _i("New headcount."),
                "budget": _i("New total budget in INR."),
                "venue": _s("Venue name, or 'suggest' for new suggestions."),
                "theme": _s("Theme name."),
                "dress_code": _s("Dress code."),
                "cuisine": _s("Cuisine."),
                "dietary": _s("Dietary needs."),
                "audience": _s("Audience."),
                "city": _s("City."),
                "notes": _s("Notes."),
                "status": _s("draft, confirmed or done."),
            }, ["plan_id"]),
            handler=update_plan,
        ))
        self.register(Tool(
            name="get_plan",
            description="Get a saved plan by plan_id.",
            parameters=_obj({"plan_id": _s("Plan ID.")}, ["plan_id"]),
            handler=get_plan,
        ))
        self.register(Tool(
            name="list_plans",
            description="List the user's saved event plans.",
            parameters=_obj({"limit": _i("Max plans (default 50).")}),
            handler=list_plans,
        ))
        self.register(Tool(
            name="delete_plan",
            description="Delete a saved plan. Requires confirm=true; if confirm is false it only asks for confirmation. The linked calendar event is kept unless delete_linked_event=true.",
            parameters=_obj({
                "plan_id": _s("Plan ID."),
                "confirm": _b("True only after the user confirms."),
                "delete_linked_event": _b("Also delete the linked calendar event (default false)."),
            }, ["plan_id"]),
            handler=delete_plan,
        ))
        self.register(Tool(
            name="suggest_venue",
            description="Suggest venue types/options based on city, headcount, budget, occasion and indoor/outdoor preference.",
            parameters=_obj({
                "city": _s("City or area."),
                "headcount": _i("Number of guests."),
                "budget": _i("Total budget in INR."),
                "occasion": _s("Occasion."),
                "indoor": _b("True for indoor, false for outdoor."),
                "online": _b("True for a virtual / video-call event."),
            }),
            handler=suggest_venue,
        ))
        self.register(Tool(
            name="suggest_theme",
            description="Suggest 3 party themes with decor, palette, dress code and music.",
            parameters=_obj({
                "occasion": _s("Occasion."),
                "audience": _s("Audience (friends, family, kids, colleagues)."),
                "budget": _i("Total budget in INR."),
            }),
            handler=suggest_theme,
        ))
        self.register(Tool(
            name="suggest_food",
            description="Suggest cuisines/menus for the headcount and food budget, respecting cuisine and dietary needs.",
            parameters=_obj({
                "headcount": _i("Number of guests."),
                "budget": _i("Total budget in INR."),
                "cuisine": _s("Preferred cuisine."),
                "dietary": _s("veg, jain, non-veg or allergies."),
                "occasion": _s("Occasion."),
            }),
            handler=suggest_food,
        ))
        self.register(Tool(
            name="suggest_games",
            description="Suggest party games/activities by occasion, audience, venue and group size.",
            parameters=_obj({
                "occasion": _s("Occasion."),
                "audience": _s("Audience."),
                "venue": _s("Venue type/name."),
                "headcount": _i("Number of guests."),
            }),
            handler=suggest_games,
        ))
        self.register(Tool(
            name="suggest_gifts",
            description="Suggest return gifts/party favours with per-gift budget based on occasion, headcount and audience.",
            parameters=_obj({
                "occasion": _s("Occasion."),
                "headcount": _i("Number of guests."),
                "budget": _i("Total budget in INR."),
                "audience": _s("Audience (kids, friends, family, colleagues)."),
            }),
            handler=suggest_gifts,
        ))
        self.register(Tool(
            name="suggest_dress_code",
            description="Suggest dress codes for the occasion/theme.",
            parameters=_obj({"occasion": _s("Occasion."), "theme": _s("Theme name.")}),
            handler=suggest_dress_code,
        ))
        self.register(Tool(
            name="budget_breakdown",
            description="Split a total budget into food, venue, decor, gifts, invitations, entertainment and misc.",
            parameters=_obj({
                "total": _i("Total budget in INR; optional when plan_id or event_id is provided."),
                "plan_id": _s("Optional budget plan whose total, headcount and venue inform the split."),
                "event_id": _s("Optional event; its linked plan supplies the budget if total is omitted."),
                "headcount": _i("Number of guests."),
                "occasion": _s("Occasion."),
                "venue_kind": _s("home, virtual, banquet, outdoor, etc."),
            }),
            handler=budget_breakdown,
        ))
        self.register(Tool(
            name="generate_invitation",
            description="Generate an invitation card (plain text + styled HTML) from a plan or given details.",
            parameters=_obj({
                "plan_id": _s("Plan ID to build the invitation from."),
                "occasion": _s("Occasion."),
                "date": _s("Date (YYYY-MM-DD or display text)."),
                "time": _s("Time."),
                "venue": _s("Venue."),
                "host": _s("Host name."),
                "theme": _s("Theme."),
                "dress_code": _s("Dress code."),
                "message": _s("Short invitation message."),
                "rsvp": _s("RSVP details."),
                "template": _s("festive, elegant, playful or minimal.", {"enum": ["festive", "elegant", "playful", "minimal"]}),
            }),
            handler=generate_invitation,
        ))
        self.register(Tool(
            name="create_reminder",
            description="Set a reminder for an event (minutes_before) or at an absolute trigger_at.",
            parameters=_obj({
                "event_id": _s("Event ID to remind about."),
                "title": _s("Reminder title."),
                "trigger_at": _s("Absolute date-time for the reminder."),
                "minutes_before": _i("Minutes before the event start."),
                "note": _s("Reminder note."),
                "channel": _s("in_app, email or push."),
            }),
            handler=create_reminder,
        ))
        self.register(Tool(
            name="list_reminders",
            description="List upcoming reminders.",
            parameters=_obj({"include_past": _b("Include past reminders.")}),
            handler=list_reminders,
        ))
        self.register(Tool(
            name="parse_event_text",
            description=(
                "Extract a structured event draft (title, start, end, location, category, notes) from raw text "
                "such as an invitation or message. Does not save it; confirm or create_event afterwards."
            ),
            parameters=_obj({
                "text": _s("Raw event text or extracted attachment text."),
                "hint": _s("Optional extra context."),
            }, ["text"]),
            handler=parse_event_text_tool,
        ))


    def _register_extra_tools(self) -> None:
        from . import domain_calendar as cal
        from . import domain_documents as docs
        from . import domain_finance as fin
        from . import domain_people as people
        from . import domain_reminders as rem

        arr = lambda desc, item="string": {"type": "array", "description": desc, "items": {"type": item}}
        obj_arr = lambda desc: {"type": "array", "description": desc, "items": {"type": "object"}}
        loc = _location_schema("Venue name, address or location object.")
        event_ref = {"event_id": _s("Calendar event ID."), "plan_id": _s("Event plan ID linked to a calendar event.")}

        def reg(name, description, props, handler, required=None):
            self.register(Tool(name=name, description=description, parameters=_obj(props, required), handler=handler))

        # ------------------------------------------------------------ calendar & planning
        reg("festival_guide", "Get cultural context, dates, traditions, food, decor, gifts, shopping and preparation tips for a festival.", {"name": _s("Festival name, e.g. Diwali or Onam."), "year": _i("Greeting/occurrence year."), "date": _s("Optional explicit date."), "country": _s("Country for regional context."), "region": _s("Region for regional context.")}, cal.festival_guide, ["name"])
        reg("create_recurring_event", "Create a repeating calendar event (daily, weekly, monthly or yearly) with optional reminders and end conditions.", {"title": _s("Event title."), "start": _s("First occurrence start date-time."), "end": _s("Optional first occurrence end."), "recurrence": _s("daily, weekly, monthly or yearly.", {"enum": ["daily", "weekly", "monthly", "yearly"]}), "recurrence_interval": _i("Occurrence interval, 1-12."), "count": _i("Number of occurrences (max 60)."), "until": _s("Stop repeating after this date/date-time."), "all_day": _b("All-day event."), "location": loc, "description": _s("Notes."), "category": _s("Event category."), "tags": arr("Tags."), "plan_id": _s("Optional linked plan ID."), "reminder_minutes": _i("Minutes before each occurrence for a reminder.")}, cal.create_recurring_event, ["title", "start", "recurrence"])
        reg("manage_recurring_series", "Inspect, update, skip/cancel one occurrence or delete an entire recurring series.", {"series_id": _s("Recurring series ID."), "action": _s("list, update, skip, cancel_one or delete.", {"enum": ["list", "update", "skip", "cancel_one", "delete"]}), "event_id": _s("Occurrence event ID for skip."), "occurrence_start": _s("Occurrence start for skip."), "title": _s("New series title."), "location": loc, "description": _s("New description."), "category": _s("New category."), "until": _s("New series end."), "count": _i("New remaining occurrence count."), "confirm": _b("Confirm deleting the whole series.")}, cal.manage_recurring_series, ["series_id", "action"])
        reg("find_alternative_slots", "Find conflict-free alternative time slots for an event or requested duration.", {"event_id": _s("Event to reschedule."), "duration_minutes": _i("Meeting duration."), "date": _s("Start search from this date."), "days": _i("Days to search (1-60)."), "day_start": _s("Earliest clock time, e.g. 09:00."), "day_end": _s("Latest clock time, e.g. 21:00."), "step_minutes": _i("Slot increment."), "buffer_minutes": _i("Buffer around existing events."), "limit": _i("Maximum candidates.")}, cal.find_alternative_slots)
        reg("schedule_summary", "Summarise a day, week or month schedule with counts, busy hours, free time and conflicts.", {"period": _s("day, week or month.", {"enum": ["day", "week", "month"]}), "date": _s("Reference date for day/week/month."), "start": _s("Explicit range start."), "end": _s("Explicit range end.")}, cal.schedule_summary)
        reg("detect_duplicate_events", "Find likely duplicate calendar events and optionally merge/delete confirmed duplicates.", {"action": _s("scan or merge.", {"enum": ["scan", "merge"]}), "event_ids": arr("IDs to merge.", "string"), "keep_id": _s("Event to keep when merging."), "confirm": _b("Confirm merge/delete duplicates.")}, cal.detect_duplicate_events)
        reg("bulk_create_events", "Create several events at once from a list of event drafts; skips duplicates and reports conflicts.", {"events": obj_arr("Event drafts: title, start, end, location, description, category, all_day."), "skip_duplicates": _b("Skip likely duplicates (default true)."), "category": _s("Default category.")}, cal.bulk_create_events, ["events"])
        reg("export_calendar_ics", "Export events as an iCalendar (.ics) string, optionally filtered by date range, category or plan.", {"start": _s("Range start."), "end": _s("Range end."), "event_id": _s("One event."), "category": _s("Category filter."), "plan_id": _s("Plan event filter."), "user_id": _s("Optional override.")}, cal.export_calendar_ics)
        reg("analyze_invitations", "Analyse multiple invitations for feasibility, overlaps, travel legs, tight buffers and best event combinations.", {"events": obj_arr("Extracted invitation events with title, start, end, location and priority."), "origin": _s("Starting location."), "mode": _s("driving, walking, transit or cycling."), "buffer_minutes": _i("Buffer between events."), "required_ids": arr("Event indexes/IDs the user must attend.", "string"), "max_travel_minutes": _i("Maximum acceptable travel leg."), "include_existing": _b("Also check against saved calendar.")}, cal.analyze_invitations)
        reg("extract_multiple_events", "Split a message, invitation digest or attachment text into multiple structured event drafts with duplicates, conflicts and host/dress/RSVP/contact details. Does not save anything.", {"text": _s("Text containing one or more invitations or events."), "hint": _s("Optional context.")}, docs.extract_multiple_events, ["text"])

        # ------------------------------------------------------------ guests, tasks, venues
        reg("manage_guests", "List, add, update, remove or summarise guests for an event or plan, including plus-ones, dietary needs and RSVP status.", {"action": _s("list, add, update, remove or summary.", {"enum": ["list", "add", "update", "remove", "summary"]}), **event_ref, "guest_id": _s("Existing guest ID."), "name": _s("Guest name."), "contact": _s("Phone/contact."), "email": _s("Email."), "plus_one": _s("Number of plus-ones or boolean."), "status": _s("invited, accepted, declined, pending, maybe or waitlist."), "category": _s("family, friend, colleague, VIP or other."), "dietary": _s("Dietary notes."), "notes": _s("Guest notes."), "guests": obj_arr("Bulk guest rows."), "query": _s("Search text."), "confirm": _b("Confirm removal.")}, people.manage_guests)
        reg("update_rsvp", "Record a guest's RSVP, plus-one count and notes.", {"guest_id": _s("Guest ID."), "event_id": _s("Event ID."), "name": _s("Guest name if ID unknown."), **event_ref, "status": _s("accepted, declined, pending, maybe or waitlist."), "plus_one": _s("Plus-one count or boolean."), "notes": _s("RSVP notes.")}, people.update_rsvp)
        reg("checkin_guest", "Check in or undo check-in for a guest using guest ID, name, email or check-in code; returns attendance stats.", {"guest_id": _s("Guest ID."), "checkin_code": _s("Check-in code."), "event_id": _s("Event ID."), "name": _s("Guest name or email."), "undo": _b("Undo check-in.")}, people.checkin_guest)
        reg("generate_guest_invitations", "Generate personalized invitations (optionally with QR codes and ICS attachments) for guests.", {"event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "guest_ids": arr("Specific guest IDs."), "include_qr": _b("Attach QR SVG/data URI."), "include_ics": _b("Attach calendar invite."), "template": _s("festive, elegant, playful or minimal."), "tone": _s("Message tone."), "instructions": _s("Extra details.")}, people.generate_guest_invitations)
        reg("send_invitations", "Send generated invitations to guests by email through Amazon SES when configured, or preview/draft them offline.", {"event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "guest_ids": arr("Specific guest IDs."), "to": arr("Override recipient emails."), "subject": _s("Email subject."), "template": _s("festive, elegant, playful or minimal."), "include_qr": _b("Include QR."), "confirm": _b("Confirm sending real email."), "dry_run": _b("Preview only.")}, people.send_invitations)
        reg("manage_tasks", "Create, list, update, complete, assign or delete event-planning checklist tasks.", {"action": _s("list, add, update, complete, delete or summary.", {"enum": ["list", "add", "update", "complete", "delete", "summary"]}), "task_id": _s("Task ID."), "event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "title": _s("Task title."), "due_date": _s("Due date."), "priority": _s("high, medium or low."), "assignee": _s("Person responsible."), "status": _s("pending, in_progress, done or cancelled."), "notes": _s("Task notes."), "tasks": obj_arr("Bulk tasks."), "confirm": _b("Confirm delete.")}, people.manage_tasks)
        reg("compare_venues", "Compare candidate venues with estimated capacity, facilities, travel time, cost per head, pros/cons and a ranked recommendation.", {"venues": obj_arr("Venue names or objects with name, location, capacity, cost, price, rating, facilities."), "headcount": _i("Guest count."), "budget": _n("Total budget."), "event_id": _s("Event to compare against."), "plan_id": _s("Plan to compare against."), "origin": _s("Starting location."), "mode": _s("Driving/walking/transit mode."), "occasion": _s("Occasion.")}, people.compare_venues, ["venues"])
        reg("plan_food", "Plan menu courses, per-person and total quantities, grocery list, allergens, prep schedule and food cost for a headcount.", {"headcount": _i("Guest count."), "budget": _n("Food budget."), "cuisine": _s("Cuisine preference."), "dietary": _s("veg, vegan, jain, non-veg etc."), "occasion": _s("Occasion."), "meal_type": _s("breakfast, lunch, dinner or snack."), "catering_mode": _s("homemade, catering, mixed or restaurant."), "menu": arr("Menu item names."), "plan_id": _s("Plan to use for defaults."), "allergies": arr("Extra allergens to flag.")}, people.plan_food)
        reg("plan_entertainment", "Plan activities, music/playlists, games, performers, photo moments, timeline and costs for an occasion and audience.", {"occasion": _s("Occasion."), "audience": _s("Audience description."), "venue": _s("Venue type/name."), "budget": _n("Entertainment budget."), "guests": _i("Headcount."), "interests": arr("Interests/hobbies."), "duration_hours": _n("Event duration."), "plan_id": _s("Plan ID."), "event_id": _s("Event ID.")}, people.plan_entertainment)
        reg("plan_theme", "Suggest a cohesive theme with palette, decor, dress code, food synergy, invitations and budget split.", {"occasion": _s("Occasion."), "theme": _s("Preferred theme."), "venue": _s("Venue or setting."), "audience": _s("Audience."), "budget": _n("Budget."), "guests": _i("Headcount."), "season": _s("Season."), "plan_id": _s("Plan ID."), "event_id": _s("Event ID.")}, people.plan_theme)
        reg("recommend_gifts", "Recommend gifts for a recipient, occasion and budget using preferences, relationship and interests.", {"recipient": _s("Recipient name or relation."), "occasion": _s("Occasion."), "budget": _n("Budget."), "interests": arr("Interests."), "relationship": _s("Relationship."), "age_group": _s("Age group."), "event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "count": _i("Number of recommendations.")}, people.recommend_gifts)
        reg("manage_gifts", "Track gift ideas and purchased gifts: add, list, update, mark purchased/wrapped/given or delete.", {"action": _s("list, add, update, delete or summary.", {"enum": ["list", "add", "update", "delete", "summary"]}), "gift_id": _s("Gift ID."), "event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "recipient": _s("Recipient name."), "item": _s("Gift item/name."), "budget": _n("Gift budget."), "cost": _n("Actual cost."), "status": _s("idea, planned, purchased, wrapped, given or returned."), "occasion": _s("Occasion."), "notes": _s("Notes."), "gifts": obj_arr("Bulk gifts."), "confirm": _b("Confirm delete.")}, people.manage_gifts)
        reg("gift_summary", "Summarise gifts by recipient, status and budget, including purchased spend and remaining people.", {"event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "occasion": _s("Occasion.")}, people.gift_summary)
        reg("manage_shopping", "Track shopping list items: add, list, update, mark purchased/ordered/returned or delete, with cost summary.", {"action": _s("list, add, update, delete or summary.", {"enum": ["list", "add", "update", "delete", "summary"]}), "item_id": _s("Shopping item ID."), "item_name": _s("Item name."), "name": _s("Item name alias."), "event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "category": _s("Shopping category."), "quantity": _i("Quantity."), "unit": _s("Unit."), "estimated_cost": _n("Estimated cost."), "actual_cost": _n("Actual cost."), "deadline": _s("Buy-by date/time."), "platform": _s("Store/platform."), "product_url": _s("Product link."), "priority": _s("high, medium or low."), "status": _s("pending, purchased, ordered, returned or cancelled."), "notes": _s("Notes."), "items": obj_arr("Bulk shopping items."), "query": _s("Search."), "confirm": _b("Confirm delete.")}, people.manage_shopping)
        reg("shopping_summary", "Summarise a shopping list with budget, spend, remaining items and category breakdown.", {"event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "occasion": _s("Occasion.")}, people.shopping_summary)

        # ------------------------------------------------------------ finance, preferences, proactive
        reg("manage_expenses", "Record, list, update, delete or summarise expenses and budgets against an event, plan or occasion.", {"action": _s("list, add, update, delete or summary.", {"enum": ["list", "add", "update", "delete", "summary"]}), "expense_id": _s("Expense ID."), "event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "occasion": _s("Occasion."), "category": _s("food, venue, decor, gifts, invitations, entertainment, photography, travel, shopping or misc."), "description": _s("Description."), "vendor": _s("Vendor."), "estimated_cost": _n("Estimated/budget cost."), "actual_cost": _n("Actual/paid cost."), "paid": _b("Whether paid."), "paid_amount": _n("Amount paid."), "date": _s("Expense date."), "split_between": arr("People to split with."), "notes": _s("Notes."), "receipt_url": _s("Receipt URL."), "expenses": obj_arr("Bulk expenses."), "confirm": _b("Confirm delete.")}, fin.manage_expenses)
        reg("budget_summary", "Summarise budget vs actual spend, category breakdown, estimated/actual variance, pending payments and savings tips.", {"event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "occasion": _s("Occasion.")}, fin.budget_summary)
        reg("split_expenses", "Split event expenses among people, compute shares, settlements and who owes whom.", {"event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "people": arr("People to split among."), "expense_ids": arr("Specific expenses."), "mode": _s("equal or custom."), "shares": _s("Custom shares object if needed.")}, fin.split_expenses)
        reg("manage_preferences", "Get, update or reset the user's long-term planning preferences: cuisines, themes, budget, dietary, colors, channels, currency, timezone and avoid list.", {"action": _s("get, update, set or reset.", {"enum": ["get", "update", "set", "reset"]}), "preferences": _s("Preferences object or fields passed at top level."), "favorite_cuisines": arr("Favourite cuisines."), "favorite_themes": arr("Favourite themes."), "budget_min": _n("Minimum budget."), "budget_max": _n("Maximum budget."), "gift_categories": arr("Preferred gift categories."), "dietary": _s("Dietary preferences."), "favorite_colors": arr("Favourite colours."), "important_dates": arr("Important dates."), "notification_timings": arr("Preferred times."), "notification_channels": arr("Channels."), "default_audience": _s("Default audience."), "default_city": _s("Default city."), "currency": _s("Currency code."), "timezone": _s("IANA timezone."), "avoid": arr("Things to avoid."), "notes": _s("Free-form notes.")}, fin.manage_preferences)
        reg("manage_memory", "Store, list, search or forget long-term facts about the user, people, preferences or past events.", {"action": _s("add, list, search, update, forget or delete.", {"enum": ["add", "list", "search", "update", "forget", "delete"]}), "memory_id": _s("Memory record ID."), "content": _s("Fact/content to remember."), "category": _s("preference, person, event, venue, gift or other."), "subject": _s("Person/topic key."), "tags": arr("Tags."), "query": _s("Search."), "importance": _s("high, medium, low."), "confirm": _b("Confirm forget.")}, fin.manage_memory)
        reg("personalized_recommendations", "Give personalised recommendations for themes, food, gifts, venues, timing and budget using stored preferences and history.", {"event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "occasion": _s("Occasion."), "headcount": _i("Guest count."), "budget": _n("Budget."), "topics": arr("Focus areas."), "city": _s("City.")}, fin.personalized_recommendations)
        reg("proactive_brief", "Generate a proactive planning brief: upcoming events, tasks, shopping, gifts, reminders, conflicts, budget alerts, important dates and upcoming festivals.", {"days": _i("Look-ahead window in days (default 14)."), "include_festivals": _b("Include upcoming festivals."), "today": _s("Optional override date.")}, fin.proactive_brief)
        reg("notification_digest", "Build a prioritised notification digest with deadlines, RSVPs, shopping, reminders and budget alerts, optionally send by email.", {"days": _i("Window in days."), "channels": arr("in_app, email, push."), "send": _b("Actually send when AWS SES configured."), "to": _s("Email recipient."), "confirm": _b("Confirm sending.")}, fin.notification_digest)
        reg("post_event_report", "Generate a post-event recap with attendance, expenses, gifts, shopping, thank-you drafts, returns/unused items, feedback questions and memories.", {"event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "occasion": _s("Occasion to match."), "notes": _s("User notes about how it went."), "save_memory": _b("Persist the recap to memory.")}, fin.post_event_report)

        # ------------------------------------------------------------ reminders and cloud integrations
        reg("schedule_reminders", "Schedule one or more reminders for an event with offsets, absolute times, channels and repeat options.", {"event_id": _s("Event ID."), "plan_id": _s("Plan ID."), "title": _s("Reminder title."), "minutes_before": {"description": "Offset or list of offsets in minutes.", "oneOf": [{"type": "integer"}, {"type": "array", "items": {"type": "integer"}}]}, "channels": arr("in_app, email, push."), "channel": _s("Single channel."), "repeat": _s("none, daily, weekly, monthly or yearly."), "note": _s("Reminder note."), "trigger_at": _s("Absolute reminder date/time."), "reminders": obj_arr("Custom reminders with title, trigger_at, minutes_before, channels, repeat, note.")}, rem.schedule_reminders)
        reg("manage_reminder", "List, update, postpone, snooze, reschedule, complete or delete a reminder.", {"action": _s("list, update, postpone, snooze, reschedule, complete or delete.", {"enum": ["list", "update", "postpone", "snooze", "reschedule", "complete", "delete"]}), "reminder_id": _s("Reminder ID."), "event_id": _s("Event ID."), "title": _s("Reminder title."), "note": _s("Reminder note."), "trigger_at": _s("New absolute trigger date/time."), "minutes_before": _i("New offset in minutes."), "minutes": _i("Snooze/postpone minutes."), "days": _i("Reschedule by days."), "channels": arr("Channels."), "status": _s("scheduled, done, dismissed, snoozed or cancelled."), "repeat": _s("Repeat cadence."), "include_past": _b("Include past reminders in list."), "confirm": _b("Confirm delete.")}, rem.manage_reminder)
        reg("aws_integration_status", "Report which AWS integrations (Bedrock, AgentCore, Lambda, SES, credentials) are configured and available; fails open.", {}, rem.aws_integration_status)
        reg("cloud_operation", "Invoke the AWS Lambda operations worker for calendar, gift, event, budget or reminder operations when configured; returns not-configured status otherwise.", {"operation": _s("calendar, gift, event, budget or reminder (or custom worker operation)."), "payload": _s("Operation payload object."), "event_id": _s("Event ID to include."), "plan_id": _s("Plan ID to include."), "async": _b("Invoke asynchronously.")}, rem.cloud_operation, ["operation"])
        reg("cloud_memory", "Recall or save long-term memories through Amazon Bedrock AgentCore Memory when configured.", {"action": _s("recall or save.", {"enum": ["recall", "save"]}), "query": _s("Search query."), "content": _s("Memory content to save."), "limit": _i("Max records.")}, rem.cloud_memory)
