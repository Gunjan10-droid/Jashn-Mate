from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from typing import Any

from .domain_calendar import analyze_invitations, festival_guide
from .domain_common import (
    ToolContext,
    as_list,
    clean_fields,
    date_label,
    dt_label,
    event_end,
    event_plan_details,
    event_start,
    guest_summary,
    human_date,
    human_dt,
    iso,
    location_name,
    money,
    parse_bool,
    parse_datetime,
    require,
    resolve_event,
)
from .domain_people import _gift_summary, _shopping_summary, _task_summary
from .festivals import upcoming_festivals
from .travel import detect_conflicts as detect_conflicts_core
from .utils import as_float, as_int, format_currency, to_date

EXPENSE_CATEGORIES = {"food", "venue", "decor", "gifts", "invitations", "entertainment", "photography", "travel", "shopping", "misc", "other"}
PREFERENCE_FIELDS = {
    "favorite_cuisines", "favorite_themes", "budget_min", "budget_max", "gift_categories", "dietary",
    "favorite_colors", "important_dates", "notification_timings", "notification_channels",
    "default_audience", "default_city", "currency", "timezone", "avoid", "notes",
}
LIST_PREFERENCES = {"favorite_cuisines", "favorite_themes", "gift_categories", "favorite_colors", "notification_timings", "notification_channels", "avoid", "important_dates"}


# --------------------------------------------------------------------------- expenses
def _expense_fields(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for key in ("event_id", "plan_id", "occasion", "category", "description", "vendor", "notes", "receipt_url", "split_between"):
        if args.get(key) not in (None, "", []):
            fields[key] = args[key] if key == "split_between" else str(args[key]).strip()
    if "category" in fields:
        fields["category"] = fields["category"].lower() if fields["category"].lower() in EXPENSE_CATEGORIES else "other"
    for key in ("estimated_cost", "actual_cost", "estimated", "actual", "paid_amount", "amount"):
        if args.get(key) is not None:
            target = {"estimated": "estimated_cost", "actual": "actual_cost", "amount": "actual_cost"}.get(key, key)
            fields[target] = as_float(args[key])
    if args.get("paid") is not None:
        fields["paid"] = parse_bool(args["paid"])
    if args.get("paid_amount") is not None and args.get("paid") is None:
        fields["paid"] = as_float(args["paid_amount"]) >= (fields.get("actual_cost") or as_float(args.get("actual_cost")) or 0)
    if args.get("date") is not None:
        parsed = parse_datetime(str(args["date"]), ctx.timezone, now=ctx.now)
        fields["date"] = parsed.date().isoformat() if parsed else str(args["date"])
    if args.get("split_between") is not None:
        fields["split_between"] = [str(item) for item in as_list(args["split_between"])]
    return fields


def manage_expenses(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or ("list" if args.get("list") else "add")).strip().lower()
    event, plan = event_plan_details(ctx, args) if (args.get("event_id") or args.get("plan_id")) else (None, None)
    if action in {"list", "show"}:
        filters: dict[str, Any] = {}
        for key in ("event_id", "plan_id", "occasion", "category", "paid"):
            if args.get(key) is not None and args.get(key) != "":
                filters[key] = parse_bool(args[key]) if key == "paid" and isinstance(args[key], str) else args[key]
        if event and args.get("event_id"):
            filters["event_id"] = event["id"]
        expenses = ctx.store.list_records("expenses", ctx.user_id, filters=filters or None, limit=2000, sort_key="date")
        return {"ok": True, "expenses": expenses, "count": len(expenses), "summary": _expense_summary(expenses)}
    if action in {"summary", "stats"}:
        filters: dict[str, Any] = {}
        for key in ("occasion", "category", "paid"):
            if args.get(key) is not None and args.get(key) != "":
                filters[key] = parse_bool(args[key]) if key == "paid" and isinstance(args[key], str) else args[key]
        if event:
            filters["event_id"] = event["id"]
        elif args.get("event_id"):
            filters["event_id"] = str(args["event_id"])
        if plan:
            filters["plan_id"] = plan["id"]
        elif args.get("plan_id"):
            filters["plan_id"] = str(args["plan_id"])
        expenses = ctx.store.list_records("expenses", ctx.user_id, filters=filters or None, limit=2000)
        return {"ok": True, "summary": _expense_summary(expenses), "count": len(expenses)}
    if action in {"add", "add_expense", "bulk_add", "record"}:
        rows = args.get("expenses") if isinstance(args.get("expenses"), list) else [args]
        created = []
        skipped = []
        for raw in rows:
            if not isinstance(raw, dict):
                continue
            row = {**args, **raw}
            if not row.get("description") and not row.get("category"):
                skipped.append({"reason": "description or category is required"})
                continue
            fields = _expense_fields(row, ctx)
            if event:
                fields.setdefault("event_id", event["id"])
            if plan:
                fields.setdefault("plan_id", plan["id"])
                fields.setdefault("occasion", plan.get("occasion"))
                fields.setdefault("event_id", plan.get("event_id"))
            if fields.get("event_id") and not fields.get("plan_id"):
                ev = ctx.store.get_event(ctx.user_id, str(fields["event_id"]))
                if ev and ev.get("plan_id"):
                    fields["plan_id"] = ev["plan_id"]
            if fields.get("plan_id") and not fields.get("event_id"):
                pl = ctx.store.get_plan(ctx.user_id, str(fields["plan_id"]))
                if pl and pl.get("event_id"):
                    fields["event_id"] = pl["event_id"]
            if fields.get("actual_cost") is not None and fields.get("estimated_cost") is None:
                fields["estimated_cost"] = fields["actual_cost"]
            fields.setdefault("category", "other")
            fields.setdefault("description", fields["category"].title())
            fields.setdefault("paid", bool(fields.get("paid_amount") and fields["paid_amount"] >= (fields.get("actual_cost") or 0)))
            fields.setdefault("date", ctx.now.date().isoformat())
            expense = ctx.store.create_record("expenses", ctx.user_id, fields)
            created.append(expense)
        return {"ok": True, "created": created, "expenses": created, "skipped": skipped, "count": len(created), "message": f"Recorded {len(created)} expense(s).", "expense": created[0] if len(created) == 1 else None}
    if action in {"update", "edit", "mark_paid", "pay"}:
        expense = _find_expense(ctx, args)
        if not expense:
            raise ValueError("Expense not found. Provide expense_id or description.")
        fields = _expense_fields(args, ctx)
        if action in {"mark_paid", "pay"}:
            fields["paid"] = True
            fields["paid_at"] = iso(ctx.now)
            if args.get("paid_amount") is None:
                fields["paid_amount"] = fields.get("actual_cost") or expense.get("actual_cost") or expense.get("estimated_cost") or 0
        updated = ctx.store.update_record("expenses", ctx.user_id, expense["id"], fields)
        return {"ok": True, "expense": updated, "message": f"Updated expense '{updated.get('description')}'."}
    if action in {"delete", "remove"}:
        expense = _find_expense(ctx, args)
        if not expense:
            raise ValueError("Expense not found.")
        ctx.store.delete_record("expenses", ctx.user_id, expense["id"])
        return {"ok": True, "deleted": True, "expense_id": expense["id"], "message": f"Deleted expense '{expense.get('description')}'."}
    raise ValueError("action must be add, list, update, mark_paid or delete.")


def _find_expense(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any] | None:
    if args.get("expense_id"):
        expense = ctx.store.get_record("expenses", ctx.user_id, str(args["expense_id"]))
        if not expense:
            raise ValueError("Expense not found.")
        return expense
    expenses = ctx.store.list_records("expenses", ctx.user_id, limit=2000)
    needle = str(args.get("description") or args.get("query") or args.get("category") or "").lower()
    if not needle:
        return None
    for expense in expenses:
        if needle in " ".join(str(expense.get(key) or "") for key in ("description", "category", "vendor", "notes")).lower():
            return expense
    return None


def _expense_summary(expenses: list[dict[str, Any]]) -> dict[str, Any]:
    estimated = sum(float(item.get("estimated_cost") or 0) for item in expenses)
    actual = sum(float(item.get("actual_cost") or item.get("estimated_cost") or 0) for item in expenses)
    paid = sum(float(item.get("paid_amount") or (item.get("actual_cost") or 0) if item.get("paid") else 0) for item in expenses)
    pending_payment = 0.0
    for item in expenses:
        amount = float(item.get("paid_amount") or (item.get("actual_cost") or item.get("estimated_cost") or 0) if item.get("paid") else 0)
        actual_item = float(item.get("actual_cost") or item.get("estimated_cost") or 0)
        pending_payment += max(0, actual_item - amount)
    by_category: dict[str, dict[str, float]] = {}
    for item in expenses:
        category = str(item.get("category") or "other")
        bucket = by_category.setdefault(category, {"estimated": 0.0, "actual": 0.0, "paid": 0.0})
        bucket["estimated"] += float(item.get("estimated_cost") or 0)
        bucket["actual"] += float(item.get("actual_cost") or item.get("estimated_cost") or 0)
        bucket["paid"] += float(item.get("paid_amount") or (item.get("actual_cost") or 0) if item.get("paid") else 0)
    return {
        "count": len(expenses),
        "estimated_total": round(estimated, 2),
        "actual_total": round(actual, 2),
        "paid_total": round(paid, 2),
        "pending_payment": round(pending_payment, 2),
        "variance": round(actual - estimated, 2),
        "by_category": by_category,
    }


def budget_summary(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    plan = None
    event = None
    if args.get("plan_id"):
        plan = ctx.store.get_plan(ctx.user_id, str(args["plan_id"]))
        if not plan:
            raise ValueError("Plan not found.")
        if plan.get("event_id"):
            event = ctx.store.get_event(ctx.user_id, str(plan["event_id"]))
    elif args.get("event_id"):
        event = ctx.store.get_event(ctx.user_id, str(args["event_id"]))
        if not event:
            raise ValueError("Event not found.")
        if event.get("plan_id"):
            plan = ctx.store.get_plan(ctx.user_id, str(event["plan_id"]))
    budget = as_int(args.get("budget")) or as_int((plan or {}).get("budget"))
    headcount = as_int(args.get("headcount")) or as_int((plan or {}).get("headcount"), 1) or 1
    occasion = str(args.get("occasion") or (plan or {}).get("occasion") or (event or {}).get("title") or "")
    filters: dict[str, Any] = {}
    if plan:
        filters["plan_id"] = plan["id"]
    elif event:
        filters["event_id"] = event["id"]
    elif occasion:
        filters["occasion"] = occasion
    else:
        raise ValueError("Provide plan_id, event_id, occasion or budget.")
    expenses = ctx.store.list_records("expenses", ctx.user_id, filters=filters or None, limit=2000)
    expense_summary = _expense_summary(expenses)
    planned_categories = []
    breakdown = (plan or {}).get("budget_breakdown") or {}
    for item in breakdown.get("categories") or []:
        planned_categories.append({"category": item.get("category"), "planned": item.get("amount", 0), "planned_label": item.get("amount_label")})
    planned_by_key = {str(item["category"]).lower(): float(item.get("planned") or 0) for item in planned_categories}
    combined: dict[str, dict[str, Any]] = {}
    for key, amount in planned_by_key.items():
        combined[key] = {"category": key, "planned": round(amount, 2), "estimated": 0.0, "actual": 0.0, "paid": 0.0}
    for category, bucket in expense_summary["by_category"].items():
        key = category.lower()
        entry = combined.setdefault(key, {"category": category, "planned": 0.0, "estimated": 0.0, "actual": 0.0, "paid": 0.0})
        entry["estimated"] += bucket["estimated"]
        entry["actual"] += bucket["actual"]
        entry["paid"] += bucket["paid"]
    for entry in combined.values():
        entry["remaining_vs_planned"] = round(float(entry["planned"]) - float(entry["actual"]), 2)
    categories = list(combined.values())
    total_actual = expense_summary["actual_total"]
    remaining = (budget - total_actual) if budget else None
    over_budget = bool(budget and total_actual > budget)
    tips = []
    if over_budget:
        tips.append(f"Trim at least {money(total_actual - budget, ctx.currency)} from non-essential decor, gifts or entertainment before confirming vendors.")
        tips.append("Ask vendors for a revised quote with one premium item removed and a home/community venue alternative.")
    for entry in categories:
        if entry["planned"] and entry["actual"] > entry["planned"] * 1.15:
            tips.append(f"{entry['category']} is over its planned allocation by {money(entry['actual'] - entry['planned'], ctx.currency)}; renegotiate or move budget from a lower category.")
    if not tips:
        tips.append("Keep a 5-10% contingency and track every deposit in the expense log.")
    return {
        "ok": True,
        "plan_id": (plan or {}).get("id"),
        "event_id": (event or {}).get("id"),
        "occasion": occasion or None,
        "budget": budget,
        "budget_label": money(budget, ctx.currency) if budget else None,
        "headcount": headcount,
        "estimated_total": expense_summary["estimated_total"],
        "actual_total": total_actual,
        "paid_total": expense_summary["paid_total"],
        "pending_payment": expense_summary["pending_payment"],
        "remaining": None if remaining is None else round(remaining, 2),
        "per_person": round(total_actual / max(1, headcount), 2),
        "over_budget": over_budget,
        "over_budget_amount": round(max(0, total_actual - budget), 2) if budget else 0,
        "estimated_vs_actual_variance": round(total_actual - expense_summary["estimated_total"], 2),
        "categories": categories,
        "expenses": expenses,
        "cost_saving_tips": tips,
        "note": "Actuals include recorded expenses; unrecorded bills will not appear until logged.",
        "labels": {
            "actual_total": money(total_actual, ctx.currency),
            "remaining": money(remaining, ctx.currency) if remaining is not None else None,
            "per_person": money(total_actual / max(1, headcount), ctx.currency),
        },
    }


def split_expenses(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    total = as_float(args.get("total"))
    if total is None:
        if args.get("plan_id") or args.get("event_id"):
            summary = budget_summary(ctx, {"plan_id": args.get("plan_id"), "event_id": args.get("event_id"), "budget": args.get("budget")})
            total = summary.get("actual_total") or summary.get("budget") or 0
        else:
            raise ValueError("Provide total amount or plan_id/event_id.")
    total = float(total)
    people = as_list(args.get("people") or args.get("names") or args.get("split_between"))
    custom_shares = args.get("shares") if isinstance(args.get("shares"), dict) else None
    if custom_shares:
        normalized = {str(key): float(value) for key, value in custom_shares.items() if as_float(value) is not None}
        share_total = sum(normalized.values()) or 1
        shares = {name: round(total * value / share_total, 2) for name, value in normalized.items()}
    else:
        count = max(1, as_int(args.get("people_count")) or as_int(args.get("headcount")) or len(people) or 1)
        names = [str(name) for name in people] or [f"Person {index + 1}" for index in range(count)]
        if len(names) == 1 and count > 1:
            names = [f"{names[0]} {index + 1}" for index in range(count)]
        shares = {name: round(total / len(names), 2) for name in names}
    paid_by = args.get("paid_by")
    settlements = []
    if isinstance(paid_by, dict):
        paid_total = sum(float(value) for value in paid_by.values())
        for name, paid in paid_by.items():
            balance = round(float(paid) - shares.get(name, 0), 2)
            if balance > 0.01:
                settlements.append({"from_others_to": name, "amount": balance})
            elif balance < -0.01:
                settlements.append({"owes": name, "amount": abs(balance)})
    return {
        "ok": True,
        "total": round(total, 2),
        "total_label": money(total, ctx.currency),
        "split_between": len(shares),
        "shares": [{"name": name, "share": amount, "share_label": money(amount, ctx.currency)} for name, amount in shares.items()],
        "settlements": settlements,
        "note": "Custom shares are proportional weights. Settlement lines show net balances against who paid.",
    }


# --------------------------------------------------------------- preferences/memory
def _normalize_pref_value(key: str, value: Any) -> Any:
    if key in {"budget_min", "budget_max"}:
        return as_int(value)
    if key in LIST_PREFERENCES:
        if isinstance(value, list):
            return value
        if key == "important_dates" and isinstance(value, str):
            return [{"name": value}]
        return as_list(value)
    return value


def manage_preferences(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or "get").strip().lower()
    if action in {"get", "show", "list"}:
        prefs = ctx.store.get_preferences(ctx.user_id)
        return {"ok": True, "preferences": prefs, "note": "These preferences are applied when making personalised suggestions and plans."}
    if action in {"set", "update", "save"}:
        fields = {}
        for key in PREFERENCE_FIELDS:
            if args.get(key) is not None:
                fields[key] = _normalize_pref_value(key, args[key])
        if not fields:
            raise ValueError("Provide at least one preference to save.")
        prefs = ctx.store.update_preferences(ctx.user_id, fields)
        return {"ok": True, "preferences": prefs, "updated_fields": sorted(fields), "message": "Saved your preferences."}
    if action == "delete_field":
        key = str(args.get("field") or "").strip()
        if key not in PREFERENCE_FIELDS:
            raise ValueError("Specify a valid preference field to clear.")
        prefs = ctx.store.update_preferences(ctx.user_id, {key: [] if key in LIST_PREFERENCES else None})
        return {"ok": True, "preferences": prefs, "cleared": key, "message": f"Cleared {key}."}
    if action in {"clear", "reset"}:
        current = ctx.store.get_preferences(ctx.user_id)
        cleared = {key: ([] if key in LIST_PREFERENCES else None) for key in PREFERENCE_FIELDS}
        prefs = ctx.store.update_preferences(ctx.user_id, cleared)
        return {"ok": True, "preferences": prefs, "message": "Cleared saved preferences."}
    raise ValueError("action must be get, set, update, delete_field or clear.")


def manage_memory(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or "list").strip().lower()
    if action in {"list", "show"}:
        memories = ctx.store.list_records("memories", ctx.user_id, limit=500, sort_key="created_at", descending=True)
        if args.get("kind"):
            memories = [item for item in memories if item.get("kind") == args["kind"]]
        return {"ok": True, "memories": memories, "count": len(memories)}
    if action in {"save", "add", "remember"}:
        fields: dict[str, Any] = {}
        for key in ("key", "title", "content", "value", "kind", "event_id", "plan_id", "important_date", "importance"):
            if args.get(key) not in (None, ""):
                fields[key] = str(args[key]).strip()
        if args.get("category") and not fields.get("kind"):
            fields["kind"] = str(args["category"]).strip()
        if args.get("subject"):
            fields.setdefault("key", str(args["subject"]).strip())
            fields.setdefault("title", str(args["subject"]).strip())
        fields["tags"] = [str(item).lower() for item in as_list(args.get("tags"))]
        if not fields.get("content") and args.get("plan_id"):
            plan = ctx.store.get_plan(ctx.user_id, str(args["plan_id"]))
            if plan:
                fields["content"] = (
                    f"{plan.get('occasion')} on {plan.get('date')} for {plan.get('headcount')} guests, "
                    f"budget {format_currency(plan.get('budget') or 0, ctx.currency)}, theme {plan.get('theme')}, "
                    f"venue {plan.get('venue')}, cuisine {plan.get('cuisine')}."
                )
                fields.setdefault("kind", "past_plan")
                fields.setdefault("title", f"{plan.get('occasion')} plan")
        if not fields.get("content") and not fields.get("key"):
            raise ValueError("Provide content (or key/value) or plan_id to save a memory.")
        fields.setdefault("content", fields.get("value", ""))
        fields.setdefault("key", fields.get("title") or fields["content"][:50])
        fields.setdefault("kind", "note")
        if fields.get("important_date"):
            parsed = parse_datetime(fields["important_date"], ctx.timezone, now=ctx.now)
            if parsed:
                fields["important_date"] = parsed.date().isoformat()
        memory = ctx.store.create_record("memories", ctx.user_id, fields)
        return {"ok": True, "memory": memory, "message": "Saved to memory."}
    if action in {"recall", "search", "get"}:
        memories = ctx.store.list_records("memories", ctx.user_id, limit=1000)
        query = str(args.get("query") or args.get("key") or "").strip().lower()
        tags = {str(tag).lower() for tag in as_list(args.get("tags"))}
        if query:
            query_tokens = {token for token in re.findall(r"[a-z0-9]+", query) if len(token) > 1}
            scored = []
            for memory in memories:
                haystack = " ".join(str(memory.get(key) or "") for key in ("key", "title", "content", "kind")).lower()
                hay_tags = {str(tag).lower() for tag in memory.get("tags") or []}
                score = sum(1 for token in query_tokens if token in haystack)
                score += 3 * len(tags & hay_tags)
                if score:
                    scored.append((score, memory))
            scored.sort(key=lambda pair: -pair[0])
            memories = [memory for _, memory in scored[:20]]
        elif tags:
            memories = [memory for memory in memories if tags & {str(tag).lower() for tag in memory.get("tags") or []}]
        return {"ok": True, "memories": memories[:30], "count": len(memories[:30]), "query": query or None}
    if action in {"update", "edit"}:
        memory = None
        if args.get("memory_id"):
            memory = ctx.store.get_record("memories", ctx.user_id, str(args["memory_id"]))
        if not memory and (args.get("query") or args.get("key") or args.get("subject")):
            needle = str(args.get("query") or args.get("key") or args.get("subject") or "").strip().lower()
            memories = ctx.store.list_records("memories", ctx.user_id, limit=1000)
            memory = next((item for item in memories if needle and needle in " ".join(str(item.get(key) or "") for key in ("key", "title", "content")).lower()), None)
        if not memory:
            raise ValueError("Memory not found. Provide memory_id, query or key.")
        fields: dict[str, Any] = {}
        for key in ("key", "title", "content", "value", "kind", "event_id", "plan_id", "important_date", "importance"):
            if args.get(key) not in (None, ""):
                fields[key] = str(args[key]).strip()
        if args.get("category") and not fields.get("kind"):
            fields["kind"] = str(args["category"]).strip()
        if args.get("subject"):
            fields.setdefault("key", str(args["subject"]).strip())
            fields.setdefault("title", str(args["subject"]).strip())
        if args.get("tags") is not None:
            fields["tags"] = [str(item).lower() for item in as_list(args.get("tags"))]
        if not fields:
            raise ValueError("Provide fields to update.")
        updated = ctx.store.update_record("memories", ctx.user_id, memory["id"], fields)
        return {"ok": True, "memory": updated, "message": "Memory updated."}
    if action in {"delete", "remove", "forget"}:
        memory = None
        if args.get("memory_id"):
            memory = ctx.store.get_record("memories", ctx.user_id, str(args["memory_id"]))
        if not memory:
            needle = str(args.get("key") or args.get("query") or args.get("subject") or "").strip().lower()
            matches = [item for item in ctx.store.list_records("memories", ctx.user_id, limit=1000) if needle and needle in " ".join(str(item.get(key) or "") for key in ("key", "title", "content")).lower()]
            memory = matches[0] if matches else None
        if not memory:
            raise ValueError("Memory not found. Provide memory_id.")
        if not parse_bool(args.get("confirm"), False):
            return {"ok": True, "needs_confirmation": True, "memory": memory, "message": "Confirm forgetting this memory by calling again with confirm=true."}
        ctx.store.delete_record("memories", ctx.user_id, memory["id"])
        return {"ok": True, "deleted": True, "memory_id": memory["id"], "message": "Deleted memory."}
    raise ValueError("action must be save, list, recall, update, forget or delete.")


def personalized_recommendations(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    prefs = ctx.store.get_preferences(ctx.user_id)
    plans = ctx.store.list_plans(ctx.user_id, limit=50)
    memories = ctx.store.list_records("memories", ctx.user_id, limit=200)
    past_plans = [plan for plan in plans if plan.get("status") == "done" or (str(plan.get("date") or "") < ctx.now.date().isoformat())] or plans[:5]
    recent = past_plans[-3:]
    recent_budgets = [as_int(plan.get("budget")) for plan in recent if as_int(plan.get("budget"))]
    recent_headcounts = [as_int(plan.get("headcount")) for plan in recent if as_int(plan.get("headcount"))]
    budget_min = as_int(prefs.get("budget_min"))
    budget_max = as_int(prefs.get("budget_max"))
    suggested_budget = None
    if budget_min and budget_max:
        suggested_budget = int((budget_min + budget_max) / 2)
    elif recent_budgets:
        suggested_budget = int(sum(recent_budgets) / len(recent_budgets))
    elif budget_max:
        suggested_budget = budget_max
    elif budget_min:
        suggested_budget = budget_min
    suggested_headcount = as_int(args.get("headcount")) or (int(sum(recent_headcounts) / len(recent_headcounts)) if recent_headcounts else 20)
    favorite_themes = prefs.get("favorite_themes") or []
    favorite_cuisines = prefs.get("favorite_cuisines") or []
    dietary = str(prefs.get("dietary") or "")
    occasion = str(args.get("occasion") or "celebration")
    past_themes = [str(plan.get("theme")) for plan in recent if plan.get("theme")]
    past_cuisines = [str(plan.get("cuisine")) for plan in recent if plan.get("cuisine")]
    chosen_theme = str(args.get("theme") or (favorite_themes[0] if favorite_themes else (past_themes[-1] if past_themes else "")))
    chosen_cuisine = str(args.get("cuisine") or (favorite_cuisines[0] if favorite_cuisines else (past_cuisines[-1] if past_cuisines else "")))
    dietary_note = f" Include Jain/veg-safe options and avoid {', '.join(prefs.get('avoid') or [])}." if prefs.get("avoid") else ""
    suggestions_list = []
    if suggested_budget:
        suggestions_list.append(f"Start with a budget around {format_currency(suggested_budget, ctx.currency)} for {suggested_headcount} guests.")
    if chosen_theme:
        suggestions_list.append(f"Theme preference: {chosen_theme}.")
    if chosen_cuisine:
        suggestions_list.append(f"Food preference: {chosen_cuisine}." + dietary_note)
    if prefs.get("gift_categories"):
        suggestions_list.append(f"Gift categories to explore: {', '.join(str(item) for item in prefs['gift_categories'][:4])}.")
    if prefs.get("important_dates"):
        suggestions_list.append("Remember to add your important dates as recurring reminders.")
    if not suggestions_list:
        suggestions_list.append("No saved preferences yet. Tell me your favourite cuisines, themes and budget range and I'll remember them.")
    return {
        "ok": True,
        "occasion": occasion,
        "preferences": prefs,
        "suggested_budget": suggested_budget,
        "suggested_budget_label": money(suggested_budget, ctx.currency) if suggested_budget else None,
        "suggested_headcount": suggested_headcount,
        "suggested_theme": chosen_theme or None,
        "suggested_cuisine": chosen_cuisine or None,
        "dietary": dietary or None,
        "based_on_past_plans": [{"id": plan.get("id"), "occasion": plan.get("occasion"), "budget": plan.get("budget"), "theme": plan.get("theme"), "cuisine": plan.get("cuisine")} for plan in recent],
        "relevant_memories": [memory for memory in memories if memory.get("kind") in {"past_plan", "preference", "important_date"}][:5],
        "recommendations": suggestions_list,
        "note": "Recommendations use saved preferences, past plans and memories. Update them anytime with manage_preferences.",
    }


# --------------------------------------------------------------------- proactive/brief
def proactive_brief(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    horizon = max(1, min(365, as_int(args.get("horizon_days") or args.get("days"), 14) or 14))
    now = ctx.now
    end = now + timedelta(days=horizon)
    events = ctx.store.list_events(ctx.user_id, start=iso(now), end=iso(end), limit=500)
    events.sort(key=lambda item: item.get("start") or "")
    plans = [plan for plan in ctx.store.list_plans(ctx.user_id, limit=200) if str(plan.get("date") or "") >= now.date().isoformat() and str(plan.get("date") or "") <= end.date().isoformat()]
    tasks = ctx.store.list_records("tasks", ctx.user_id, limit=1000)
    shopping = ctx.store.list_records("shopping_items", ctx.user_id, limit=1000)
    gifts = ctx.store.list_records("gifts", ctx.user_id, limit=1000)
    expenses = ctx.store.list_records("expenses", ctx.user_id, limit=1000)
    guests = ctx.store.list_records("guests", ctx.user_id, limit=1000)
    priorities: list[dict[str, Any]] = []
    event_ids = {event["id"] for event in events}
    plan_ids = {plan["id"] for plan in plans}
    for task in tasks:
        if task.get("status") == "done":
            continue
        if (task.get("event_id") in event_ids) or (task.get("plan_id") in plan_ids):
            due = task.get("due")
            urgent = bool(due and str(due) <= iso(now + timedelta(days=2)))
            priorities.append({"type": "task", "priority": "urgent" if urgent else "soon", "title": task.get("title"), "event_id": task.get("event_id"), "plan_id": task.get("plan_id"), "due": due, "message": f"Complete task: {task.get('title')}" + (f" (due {dt_label(due, ctx)})" if due else "")})
    for item in shopping:
        if item.get("status") in {"purchased", "cancelled", "returned"}:
            continue
        if (item.get("event_id") in event_ids) or (item.get("plan_id") in plan_ids) or not (item.get("event_id") or item.get("plan_id")):
            if item.get("event_id") and item.get("event_id") not in event_ids and item.get("plan_id") not in plan_ids:
                continue
            urgency = "urgent" if item.get("priority") == "high" else "soon"
            priorities.append({"type": "shopping", "priority": urgency, "title": item.get("item_name"), "category": item.get("category"), "message": f"Buy pending item: {item.get('item_name')} ({item.get('category')})"})
    for gift in gifts:
        if gift.get("status") in {"purchased", "wrapped", "distributed", "returned"}:
            continue
        if gift.get("event_id") in plan_ids or gift.get("event_id") in event_ids or not gift.get("event_id"):
            priorities.append({"type": "gift", "priority": "soon", "title": gift.get("product_name") or gift.get("recipient_name"), "message": f"Choose/buy gift for {gift.get('recipient_name')} ({gift.get('occasion')})"})
    budget_alerts = []
    for plan in plans:
        expenses_for_plan = [item for item in expenses if item.get("plan_id") == plan["id"] or (plan.get("event_id") and item.get("event_id") == plan.get("event_id"))]
        actual = sum(float(item.get("actual_cost") or item.get("estimated_cost") or 0) for item in expenses_for_plan)
        budget = as_int(plan.get("budget")) or 0
        if budget and actual > budget:
            budget_alerts.append({"plan_id": plan["id"], "occasion": plan.get("occasion"), "budget": budget, "actual": round(actual, 2), "over_by": round(actual - budget, 2), "message": f"{plan.get('occasion')} is over budget by {money(actual - budget, ctx.currency)}."})
            priorities.append({"type": "budget", "priority": "urgent", "title": plan.get("occasion"), "message": f"Over budget by {money(actual - budget, ctx.currency)} — review expenses."})
    conflicts = detect_conflicts_core(events, tz_name=ctx.timezone, include_travel=True) if events else []
    for conflict in conflicts[:10]:
        priorities.append({"type": "conflict", "priority": "urgent", "title": "Schedule clash", "message": conflict.get("message")})
    upcoming = []
    for event in events[:20]:
        start = event_start(event, ctx)
        days = (start.date() - now.date()).days if start else None
        upcoming.append({
            "id": event.get("id"), "title": event.get("title"), "start": event.get("start"), "when": dt_label(event.get("start"), ctx),
            "location": location_name(event.get("location")), "category": event.get("category"), "days_away": days,
            "all_day": bool(event.get("all_day")),
        })
    important_dates = []
    prefs = ctx.store.get_preferences(ctx.user_id)
    for entry in prefs.get("important_dates") or []:
        if isinstance(entry, dict):
            name = str(entry.get("name") or entry.get("title") or "Important date")
            raw_date = entry.get("date") or entry.get("date_mm_dd")
        else:
            name, raw_date = str(entry), ""
        target = _next_occurrence(str(raw_date or ""), now.date())
        if target and target <= end.date():
            important_dates.append({"name": name, "date": target.isoformat(), "days_away": (target - now.date()).days})
    festivals = upcoming_festivals(now.date(), days=horizon)
    for festival in festivals[:10]:
        days = (date.fromisoformat(festival["date"]) - now.date()).days
        if days <= 7:
            priorities.append({"type": "festival", "priority": "soon", "title": festival["name"], "message": f"{festival['name']} is in {days} day(s). Plan shopping and prep if you're celebrating."})
    for plan in plans:
        plan_tasks = [task for task in tasks if task.get("plan_id") == plan["id"]]
        plan_shopping = [item for item in shopping if item.get("plan_id") == plan["id"] and item.get("status") not in {"purchased", "cancelled"}]
        plan_gifts = [gift for gift in gifts if gift.get("event_id") in {plan.get("event_id"), plan["id"]} and gift.get("status") not in {"purchased", "wrapped", "distributed"}]
        plan_guests = [guest for guest in guests if guest.get("event_id") == plan.get("event_id")]
        plan_guest_summary = guest_summary(plan_guests)
        pending_tasks = [task for task in plan_tasks if task.get("status") != "done"]
        days = (to_date(plan.get("date"), ctx.timezone) - now.date()).days if to_date(plan.get("date"), ctx.timezone) else None
        urgency = "urgent" if days is not None and days <= 3 else ("soon" if days is not None and days <= 10 else "upcoming")
        priorities.append({"type": "plan", "priority": urgency, "title": plan.get("occasion"), "plan_id": plan.get("id"), "message": f"{plan.get('occasion')} is in {days} day(s): {len(pending_tasks)} pending task(s), {len(plan_shopping)} shopping item(s), {len(plan_gifts)} gift(s) to buy, RSVP {plan_guest_summary['accepted']}/{plan_guest_summary['total']}."})
        if not plan_tasks:
            priorities.append({"type": "prep", "priority": "soon", "title": plan.get("occasion"), "plan_id": plan.get("id"), "message": "No execution tasks yet — ask me to seed the plan checklist."})
    priority_order = {"urgent": 0, "soon": 1, "upcoming": 2}
    priorities.sort(key=lambda item: priority_order.get(str(item.get("priority")), 3))
    reminder_window = ctx.store.list_reminders(ctx.user_id, upcoming_only=True, limit=500)
    due_reminders = [item for item in reminder_window if str(item.get("trigger_at") or "") <= iso(end)]
    return {
        "ok": True,
        "generated_at": iso(now),
        "horizon_days": horizon,
        "summary": {
            "upcoming_events": len(events), "active_plans": len(plans), "pending_tasks": len([task for task in tasks if task.get("status") != "done"]),
            "pending_shopping": len([item for item in shopping if item.get("status") not in {"purchased", "cancelled", "returned"}]),
            "pending_gifts": len([gift for gift in gifts if gift.get("status") not in {"purchased", "wrapped", "distributed", "returned"}]),
            "budget_alerts": len(budget_alerts), "conflicts": len(conflicts), "reminders_due": len(due_reminders),
        },
        "upcoming_events": upcoming,
        "upcoming_plans": [{"id": plan.get("id"), "occasion": plan.get("occasion"), "date": plan.get("date"), "days_away": (to_date(plan.get("date"), ctx.timezone) - now.date()).days if to_date(plan.get("date"), ctx.timezone) else None, "venue": plan.get("venue"), "headcount": plan.get("headcount"), "budget": plan.get("budget")} for plan in plans],
        "priorities": priorities,
        "budget_alerts": budget_alerts,
        "schedule_conflicts": conflicts,
        "important_dates": important_dates,
        "festivals": festivals,
        "reminders_due": due_reminders[:20],
        "weather_note": "No live weather provider is configured. Check the forecast for the venue 3 days before and keep an indoor/rain backup.",
        "readiness": {
            "tasks": _task_summary([task for task in tasks if task.get("plan_id") in plan_ids or task.get("event_id") in event_ids]),
            "shopping": _shopping_summary([item for item in shopping if item.get("plan_id") in plan_ids or item.get("event_id") in event_ids]),
            "gifts": _gift_summary([gift for gift in gifts if gift.get("event_id") in event_ids]),
        },
        "note": "This brief is built from your stored calendar, plans, tasks, lists and budgets. It does not send messages unless you ask separately.",
    }


def _next_occurrence(raw: str, today: date) -> date | None:
    if not raw:
        return None
    text = raw.strip()
    match = re.search(r"(\d{1,2})[/-](\d{1,2})", text)
    try:
        if match:
            month, day = int(match.group(1)), int(match.group(2))
            candidate = date(today.year, month, day)
            if candidate < today:
                candidate = date(today.year + 1, month, day)
            return candidate
        parsed = date.fromisoformat(text[:10])
        candidate = parsed.replace(year=today.year)
        if candidate < today:
            candidate = parsed.replace(year=today.year + 1)
        return candidate
    except (ValueError, TypeError):
        return None


def notification_digest(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    period = str(args.get("period") or "daily").strip().lower()
    if period not in {"daily", "weekly"}:
        period = "daily"
    horizon = 1 if period == "daily" else 7
    brief = proactive_brief(ctx, {"horizon_days": horizon})
    reminders = ctx.store.list_reminders(ctx.user_id, upcoming_only=True, limit=500)
    due = [item for item in reminders if str(item.get("trigger_at") or "") <= iso(ctx.now + timedelta(days=horizon))]
    lines = [f"FestiSync {period} digest — {human_date(ctx.now.date(), ctx.timezone)}", ""]
    if brief["upcoming_events"]:
        lines.append("Coming up:")
        for event in brief["upcoming_events"][:10]:
            lines.append(f"- {event['when']}: {event['title']}" + (f" at {event['location']}" if event.get("location") else ""))
    else:
        lines.append("No events in this period.")
    if due:
        lines.append("")
        lines.append("Reminders due:")
        for reminder in due[:10]:
            lines.append(f"- {reminder.get('title')} — {dt_label(reminder.get('trigger_at'), ctx)}")
    if brief["priorities"]:
        lines.append("")
        lines.append("Do next:")
        for item in brief["priorities"][:8]:
            lines.append(f"- [{item.get('priority')}] {item.get('message')}")
    if brief["budget_alerts"]:
        lines.append("")
        lines.append("Budget alerts: " + "; ".join(item["message"] for item in brief["budget_alerts"]))
    text = "\n".join(lines).strip()
    result: dict[str, Any] = {
        "ok": True,
        "period": period,
        "generated_at": iso(ctx.now),
        "text": text,
        "upcoming_events": brief["upcoming_events"],
        "reminders_due": due,
        "priorities": brief["priorities"][:15],
        "brief": brief,
        "note": "In-app digest. To email it, configure Amazon SES and ask to send the digest.",
    }
    if args.get("send_email") and args.get("email") and parse_bool(args.get("confirm"), False):
        from .aws_services import send_email
        outcome = send_email(str(args["email"]), f"FestiSync {period} digest", text)
        result["email_result"] = outcome
        result["sent"] = bool(outcome.get("sent"))
    elif args.get("send_email"):
        result["needs_confirmation"] = True
        result["message"] = "Provide email and confirm=true to send the digest via Amazon SES."
    return result


# -------------------------------------------------------------------------- post-event
def post_event_report(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    event, plan = event_plan_details(ctx, args)
    event = event or {}
    plan = plan or {}
    occasion = str(plan.get("occasion") or event.get("title") or args.get("occasion") or "Event")
    event_id = event.get("id") or plan.get("event_id") or args.get("event_id")
    plan_id = plan.get("id") or event.get("plan_id") or args.get("plan_id")
    expenses = ctx.store.list_records("expenses", ctx.user_id, filters={"plan_id": plan_id} if plan_id else ({"event_id": event_id} if event_id else {"occasion": occasion}), limit=2000)
    if not expenses and plan_id:
        expenses = ctx.store.list_records("expenses", ctx.user_id, filters={"event_id": event_id} if event_id else None, limit=2000)
    expense_summary = _expense_summary(expenses)
    budget = as_int(plan.get("budget")) or as_int(args.get("budget")) or 0
    actual = expense_summary["actual_total"]
    estimated = expense_summary["estimated_total"]
    budget_variance = actual - budget if budget else None
    gifts = ctx.store.list_records("gifts", ctx.user_id, limit=1000)
    if event_id:
        gifts = [gift for gift in gifts if gift.get("event_id") in {event_id, plan_id}]
    gift_summary = _gift_summary(gifts)
    shopping = ctx.store.list_records("shopping_items", ctx.user_id, filters={"plan_id": plan_id} if plan_id else ({"event_id": event_id} if event_id else None), limit=1000)
    if not shopping and event_id:
        shopping = [item for item in ctx.store.list_records("shopping_items", ctx.user_id, limit=1000) if item.get("event_id") == event_id]
    shopping_summary = _shopping_summary(shopping)
    guests = ctx.store.list_records("guests", ctx.user_id, filters={"event_id": event_id} if event_id else None, limit=1000)
    guest_stats = guest_summary(guests)
    accepted = [guest for guest in guests if guest.get("status") == "accepted" or guest.get("checked_in")]
    thank_you_drafts = []
    base_thanks = str(args.get("thank_you_message") or "Thank you so much for celebrating with us and making the day special!")
    for guest in (accepted or [{"name": name} for name in (event.get("attendees") or [])])[:10]:
        name = str(guest.get("name") or "Guest")
        thank_you_drafts.append({
            "guest": name,
            "channel": "email" if guest.get("email") else "whatsapp_or_message",
            "message": f"Dear {name}, {base_thanks} — {occasion}",
            "email": guest.get("email"),
        })
    pending_gifts = [gift for gift in gifts if gift.get("status") not in {"distributed", "returned"}]
    unused_or_returns = []
    for item in shopping:
        if item.get("status") == "returned":
            unused_or_returns.append({"item": item.get("item_name"), "action": "already returned", "actual_cost": item.get("actual_cost")})
        elif item.get("status") == "purchased" and item.get("category") in {"decor", "stationery", "other"} and str(item.get("notes") or "").lower().find("unused") >= 0:
            unused_or_returns.append({"item": item.get("item_name"), "action": "consider return or reuse", "actual_cost": item.get("actual_cost")})
    for gift in gifts:
        if gift.get("status") in {"purchased", "wrapped"}:
            unused_or_returns.append({"item": gift.get("product_name") or f"Gift for {gift.get('recipient_name')}", "action": "distribute or store for next occasion", "actual_cost": gift.get("price_estimate")})
    feedback_questions = [
        "What did you enjoy most about the event?",
        "What could have been organised better?",
        "Was the food, venue and timing comfortable?",
        "Would you attend or recommend a similar event next time?",
        "One thing we should repeat and one thing to skip next year.",
    ]
    improvements = []
    if budget_variance is not None and budget_variance > 0:
        improvements.append(f"Spent {money(budget_variance, ctx.currency)} over budget — lock vendor quotes earlier and keep a 10% contingency next time.")
    if budget_variance is not None and budget_variance < 0:
        improvements.append(f"Saved {money(abs(budget_variance), ctx.currency)} against budget — consider shifting it to food or photography.")
    if expense_summary["pending_payment"] > 0:
        improvements.append(f"Settle remaining payments of {money(expense_summary['pending_payment'], ctx.currency)} and collect receipts.")
    if pending_gifts:
        improvements.append(f"{len(pending_gifts)} gift(s) are still not marked distributed; distribute or store them with labels.")
    if guest_stats["total"] and guest_stats["pending"]:
        improvements.append("Follow up on pending RSVPs and record actual attendance for better headcount planning next time.")
    if not improvements:
        improvements.append("Everything is marked complete; save the key learnings for next time.")
    report = {
        "occasion": occasion,
        "date": plan.get("date_display") or human_date(event.get("start"), ctx.timezone) if event.get("start") else plan.get("date_display") or plan.get("date"),
        "attendance": guest_stats,
        "expenses": {
            "budget": budget,
            "estimated_total": estimated,
            "actual_total": actual,
            "paid_total": expense_summary["paid_total"],
            "pending_payment": expense_summary["pending_payment"],
            "variance_vs_budget": budget_variance,
            "estimated_vs_actual": round(actual - estimated, 2),
            "by_category": expense_summary["by_category"],
        },
        "gifts": gift_summary,
        "shopping": shopping_summary,
        "pending_gifts": [{"recipient": gift.get("recipient_name"), "status": gift.get("status"), "product": gift.get("product_name")} for gift in pending_gifts],
        "thank_you_drafts": thank_you_drafts,
        "photo_sharing": [
            "Create a shared album link and set viewing permission to invited guests only.",
            "Post 3-5 best photos with a thank-you note and ask guests to tag themselves.",
            "Download a ZIP of original photos before the cloud link expires.",
        ],
        "returns_or_unused": unused_or_returns,
        "feedback_form_questions": feedback_questions,
        "improvements": improvements,
        "archived": False,
    }
    if parse_bool(args.get("archive", True), True):
        if plan_id:
            ctx.store.update_plan(ctx.user_id, str(plan_id), {"status": "done", "completed_at": iso(ctx.now), "post_event_report": report})
        if event_id:
            ctx.store.update_event(ctx.user_id, str(event_id), {"status": "completed"})
        summary = f"{occasion}: spent {money(actual, ctx.currency)} of {money(budget, ctx.currency) if budget else 'unset budget'}; {guest_stats['total']} guests; {len(thank_you_drafts)} thank-you notes drafted."
        memory = ctx.store.create_record("memories", ctx.user_id, {
            "kind": "post_event", "key": f"post_event:{occasion}:{ctx.now.date().isoformat()}",
            "title": f"Post-event report — {occasion}", "content": summary,
            "tags": ["post_event", "report", occasion.lower()], "event_id": event_id, "plan_id": plan_id,
            "report": report,
        })
        report["archived"] = True
        report["memory_id"] = memory["id"]
        if plan_id:
            updated_plan = ctx.store.update_plan(ctx.user_id, str(plan_id), {"post_event_report": {**report, "memory_id": memory["id"]}})
            report["plan_status"] = (updated_plan or {}).get("status")
    return {"ok": True, "report": report, "message": f"Post-event report ready for {occasion}." + (" Archived to memory." if report["archived"] else "")}


__all__ = [
    "manage_expenses", "budget_summary", "split_expenses", "manage_preferences", "manage_memory",
    "personalized_recommendations", "proactive_brief", "notification_digest", "post_event_report",
]
