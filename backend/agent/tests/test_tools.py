from __future__ import annotations

from datetime import timedelta

from festi_agent.utils import iso


def test_registry_has_67_tools_with_schemas(agent):
    names = agent.tools.names()
    assert len(names) == 67
    for name in names:
        tool = agent.tools.get(name)
        assert tool is not None
        assert tool.description
        assert tool.parameters.get("type") == "object"
        assert isinstance(tool.parameters.get("properties"), dict)


def test_event_crud_and_conflicts(agent):
    ctx = agent._context("u1", "s1", "Asia/Kolkata")
    day = (ctx.now + timedelta(days=2)).date()
    start = iso(ctx.now.replace(year=day.year, month=day.month, day=day.day, hour=10, minute=0, second=0, microsecond=0))
    end = iso(ctx.now.replace(year=day.year, month=day.month, day=day.day, hour=11, minute=0, second=0, microsecond=0))
    first = agent.tools.call("create_event", {"title": "Meeting A", "start": start, "end": end}, ctx)
    assert first["ok"]
    second = agent.tools.call(
        "create_event",
        {"title": "Meeting B", "start": iso(ctx.now.replace(year=day.year, month=day.month, day=day.day, hour=10, minute=30, second=0, microsecond=0)), "end": iso(ctx.now.replace(year=day.year, month=day.month, day=day.day, hour=11, minute=30, second=0, microsecond=0))},
        ctx,
    )
    assert second["ok"]
    assert second["conflicts"]

    listed = agent.tools.call("list_events", {"include_past": True}, ctx)
    assert listed["count"] == 2
    found = agent.tools.call("search_events", {"query": "Meeting B"}, ctx)
    assert found["count"] == 1

    conflicts = agent.tools.call("detect_conflicts", {"from": start, "to": iso(ctx.now.replace(year=day.year, month=day.month, day=day.day, hour=23, minute=59, second=0, microsecond=0))}, ctx)
    assert conflicts["count"] == 1

    updated = agent.tools.call("update_event", {"event_id": first["event"]["id"], "title": "Meeting A updated"}, ctx)
    assert updated["ok"]
    assert updated["event"]["title"] == "Meeting A updated"

    deleted = agent.tools.call("delete_event", {"event_id": first["event"]["id"], "confirm": True}, ctx)
    assert deleted["ok"]


def test_free_slots_travel_and_day_plan(agent):
    ctx = agent._context("u1", "s2", "Asia/Kolkata")
    day = (ctx.now + timedelta(days=3)).date()
    free = agent.tools.call("find_free_slots", {"date": day.isoformat()}, ctx)
    assert free["ok"]
    assert free["slots"]

    travel = agent.tools.call("estimate_travel", {"origin": "Home", "destination": "Taj Hotel"}, ctx)
    assert travel["ok"]
    assert travel["travel_minutes"] > 0

    day_plan = agent.tools.call("plan_day", {"date": day.isoformat()}, ctx)
    assert day_plan["ok"]
    assert "itinerary" in day_plan


def test_festival_tools(agent):
    ctx = agent._context("u1", "s3", "Asia/Kolkata")
    lookup = agent.tools.call("festival_lookup", {"name": "Diwali"}, ctx)
    assert lookup["ok"]
    assert lookup["date"].endswith("-10-29") or lookup["name"] == "Diwali"

    listed = agent.tools.call("list_festivals", {"days": 365}, ctx)
    assert listed["ok"]
    assert listed["festivals"]

    marked = agent.tools.call("mark_festival", {"name": "Diwali"}, ctx)
    assert marked["ok"]
    assert marked["created"] is True
    again = agent.tools.call("mark_festival", {"name": "Diwali"}, ctx)
    assert again["ok"]
    assert again["created"] is False


def test_suggestion_tools(agent):
    ctx = agent._context("u1", "s4", "Asia/Kolkata")
    venues = agent.tools.call("suggest_venue", {"city": "Pune", "headcount": 20, "budget": 10000, "occasion": "birthday"}, ctx)
    assert venues["ok"]
    assert venues["options"]
    assert all(item["kind"] != "virtual" for item in venues["options"])

    online = agent.tools.call("suggest_venue", {"headcount": 20, "budget": 10000, "occasion": "birthday", "online": True}, ctx)
    assert online["ok"]
    assert online["options"][0]["kind"] == "virtual"

    for name, args in [
        ("suggest_theme", {"occasion": "birthday", "audience": "friends", "headcount": 20}),
        ("suggest_food", {"occasion": "birthday", "headcount": 20, "budget": 10000, "city": "Pune"}),
        ("suggest_games", {"occasion": "birthday", "audience": "friends"}),
        ("suggest_gifts", {"occasion": "birthday", "headcount": 20, "budget": 10000}),
        ("suggest_dress_code", {"occasion": "birthday"}),
        ("budget_breakdown", {"total": 10000, "occasion": "birthday", "headcount": 20}),
    ]:
        result = agent.tools.call(name, args, ctx)
        assert result["ok"], f"{name} failed: {result}"


def test_plan_lifecycle_and_invitation(agent):
    ctx = agent._context("u1", "s5", "Asia/Kolkata")
    date_str = (ctx.now + timedelta(days=10)).date().isoformat()
    created = agent.tools.call(
        "create_plan",
        {
            "occasion": "birthday",
            "date": date_str,
            "headcount": 20,
            "budget": 10000,
            "venue": "suggest",
            "city": "Pune",
        },
        ctx,
    )
    assert created["ok"]
    plan = created["plan"]
    assert plan["occasion"] == "birthday"
    assert plan["venue"] and plan["venue"] != "Virtual / video call"
    assert plan["budget_breakdown"]["categories"]
    assert plan["checklist"]
    assert plan["timeline"]
    assert plan["invitation"]["html"]
    assert created["event"]["title"].lower().find("birthday") >= 0

    fetched = agent.tools.call("get_plan", {"plan_id": plan["id"]}, ctx)
    assert fetched["ok"]

    updated = agent.tools.call("update_plan", {"plan_id": plan["id"], "budget": 15000, "theme": "Bollywood Retro"}, ctx)
    assert updated["ok"]
    assert updated["plan"]["budget"] == 15000
    assert updated["plan"]["theme"] == "Bollywood Retro"
    assert "Bollywood" in updated["plan"]["dress_code"]

    invitation = agent.tools.call("generate_invitation", {"plan_id": plan["id"]}, ctx)
    assert invitation["ok"]
    assert invitation["html"].startswith("<!doctype html>")

    plans = agent.tools.call("list_plans", {}, ctx)
    assert plans["count"] == 1

    deleted = agent.tools.call("delete_plan", {"plan_id": plan["id"], "confirm": True}, ctx)
    assert deleted["ok"]
    assert agent.tools.call("get_plan", {"plan_id": plan["id"]}, ctx)["ok"] is False


def test_reminder_and_parse_event_tools(agent):
    ctx = agent._context("u1", "s6", "Asia/Kolkata")
    event = agent.tools.call(
        "create_event",
        {"title": "Dentist", "start": iso(ctx.now + timedelta(days=2))},
        ctx,
    )
    assert event["ok"]
    reminder = agent.tools.call("create_reminder", {"event_id": event["event"]["id"], "minutes_before": 30}, ctx)
    assert reminder["ok"]
    reminders = agent.tools.call("list_reminders", {}, ctx)
    assert reminders["count"] == 1

    parsed = agent.tools.call("parse_event_text", {"text": "Dinner on 20 Dec at 8 pm at Home"}, ctx)
    assert parsed["ok"]
    assert parsed["draft"]["title"] == "Dinner"
