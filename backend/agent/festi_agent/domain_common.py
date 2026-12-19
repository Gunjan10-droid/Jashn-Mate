from __future__ import annotations

import copy
import re
from datetime import datetime
from typing import Any

from .tools import ToolContext
from .utils import as_float, as_int, format_currency, human_date, human_dt, iso, parse_datetime, to_date


def require(args: dict[str, Any], *names: str) -> None:
    missing = [name for name in names if args.get(name) in (None, "", [])]
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(missing)}.")


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, str):
        return [item.strip() for item in re.split(r",|\band\b", value) if item.strip()]
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def location_name(location: Any) -> str:
    if isinstance(location, dict):
        return str(location.get("name") or location.get("address") or "").strip()
    return str(location or "").strip()


def parse_dt(value: Any, ctx: ToolContext) -> datetime | None:
    return parse_datetime(value, ctx.timezone, now=ctx.now)


def event_start(event: dict[str, Any], ctx: ToolContext) -> datetime | None:
    return parse_datetime(event.get("start"), ctx.timezone)


def event_end(event: dict[str, Any], ctx: ToolContext) -> datetime | None:
    return parse_datetime(event.get("end"), ctx.timezone)


def resolve_event(ctx: ToolContext, args: dict[str, Any], required: bool = True) -> dict[str, Any] | None:
    event_id = args.get("event_id")
    if event_id:
        event = ctx.store.get_event(ctx.user_id, str(event_id))
        if not event:
            raise ValueError("Event not found.")
        return event
    if args.get("plan_id"):
        plan = ctx.store.get_plan(ctx.user_id, str(args["plan_id"]))
        if plan and plan.get("event_id"):
            event = ctx.store.get_event(ctx.user_id, str(plan["event_id"]))
            if event:
                return event
    if required:
        raise ValueError("event_id is required.")
    return None


def resolve_plan(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any] | None:
    plan_id = args.get("plan_id")
    if plan_id:
        plan = ctx.store.get_plan(ctx.user_id, str(plan_id))
        if not plan:
            raise ValueError("Plan not found.")
        return plan
    return None


def event_plan_details(ctx: ToolContext, args: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    plan = resolve_plan(ctx, args) if args.get("plan_id") else None
    event = resolve_event(ctx, args, required=False) if (args.get("event_id") or plan) else None
    if event is None and plan is None:
        raise ValueError("Provide event_id or plan_id.")
    if plan is None and event and event.get("plan_id"):
        plan = ctx.store.get_plan(ctx.user_id, str(event["plan_id"]))
    if event is None and plan and plan.get("event_id"):
        event = ctx.store.get_event(ctx.user_id, str(plan["event_id"]))
    return event, plan


def guest_summary(guests: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for guest in guests:
        status = str(guest.get("status") or "pending")
        counts[status] = counts.get(status, 0) + 1
    return {
        "total": len(guests),
        "accepted": counts.get("accepted", 0),
        "declined": counts.get("declined", 0),
        "pending": counts.get("pending", 0) + counts.get("maybe", 0),
        "checked_in": sum(1 for guest in guests if guest.get("checked_in")),
        "by_status": counts,
    }


def money(value: Any, currency: str = "INR") -> str:
    amount = as_float(value)
    return format_currency(amount if amount is not None else 0, currency)


def date_label(value: Any, ctx: ToolContext) -> str:
    parsed = parse_datetime(value, ctx.timezone) if value else None
    return human_date(parsed, ctx.timezone) if parsed else "date not set"


def dt_label(value: Any, ctx: ToolContext) -> str:
    parsed = parse_datetime(value, ctx.timezone) if value else None
    return human_dt(parsed, ctx.timezone) if parsed else "time not set"


def clean_fields(data: dict[str, Any], allowed: set[str]) -> dict[str, Any]:
    result = {}
    for key, value in data.items():
        if key in allowed and value is not None and value != "":
            result[key] = copy.deepcopy(value)
    return result


def find_by_text(records: list[dict[str, Any]], text: str, fields: tuple[str, ...] = ("name", "title")) -> dict[str, Any] | None:
    needle = (text or "").lower().strip()
    if not needle:
        return None
    tokens = {token for token in re.findall(r"[a-z0-9]+", needle) if len(token) > 1}
    best = None
    best_score = 0
    for record in records:
        haystack = " ".join(str(record.get(field) or "") for field in fields).lower()
        if not haystack:
            continue
        score = 0
        if haystack in needle or needle in haystack:
            score += 5
        score += len(tokens & {token for token in re.findall(r"[a-z0-9]+", haystack) if len(token) > 1})
        if score > best_score:
            best, best_score = record, score
    return best if best_score >= 2 else None


def day_bounds(day: Any, ctx: ToolContext) -> tuple[datetime, datetime]:
    target = to_date(day, ctx.timezone) or ctx.now.date()
    tz = ctx.now.tzinfo
    return datetime.combine(target, datetime.min.time(), tzinfo=tz), datetime.combine(target, datetime.min.time(), tzinfo=tz)


def overlaps(start: datetime, end: datetime, other_start: datetime | None, other_end: datetime | None) -> bool:
    if not other_start or not other_end:
        return False
    return start < other_end and other_start < end


def iso_out(value: datetime | None) -> str | None:
    return iso(value) if value else None


def as_float_safe(value: Any) -> float | None:
    return as_float(value)


def as_int_safe(value: Any) -> int | None:
    return as_int(value)


__all__ = [
    "ToolContext", "require", "as_list", "parse_bool", "location_name", "parse_dt", "event_start",
    "event_end", "resolve_event", "resolve_plan", "event_plan_details", "guest_summary", "money",
    "date_label", "dt_label", "clean_fields", "find_by_text", "day_bounds", "overlaps", "iso_out",
    "human_date", "human_dt", "iso", "parse_datetime", "to_date",
]
