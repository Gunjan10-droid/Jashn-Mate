from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from festi_agent.models import ChatRequest
from festi_agent.tools import ToolContext


def make_ctx(agent, user="ext1", session="ext1"):
    now = datetime(2026, 12, 17, 10, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    return ToolContext(store=agent.store, user_id=user, session_id=session, timezone="Asia/Kolkata", now=now, currency="INR")


def call(agent, ctx, tool_name, /, **args):
    result = agent.tools.call(tool_name, args, ctx)
    assert result["ok"], f"{tool_name} failed: {result}"
    return result


def test_calendar_extensions_ics_recurrence_duplicates_and_alternatives(agent):
    ctx = make_ctx(agent)
    event = call(agent, ctx, "create_event", title="Diwali Dinner", start="2026-12-20T19:00", end="2026-12-20T23:00", location="Home", category="festival")["event"]
    guide = call(agent, ctx, "festival_guide", name="Diwali", year=2026)
    assert guide["traditions"] and guide["prep_checklist"]
    recurring = call(agent, ctx, "create_recurring_event", title="Weekly team call", start="2026-12-18T10:00", recurrence="weekly", count=3, reminder_minutes=30)
    assert recurring["count"] == 3
    assert recurring["events"][0]["series_id"]
    series = call(agent, ctx, "manage_recurring_series", series_id=recurring["series_id"], action="list")
    assert series["count"] == 3
    slots = call(agent, ctx, "find_alternative_slots", event_id=event["id"], days=2, limit=3)
    assert slots["candidates"]
    summary = call(agent, ctx, "schedule_summary", period="week", date="2026-12-17")
    assert summary["count"] >= 1 and summary["days"]
    scanned = call(agent, ctx, "detect_duplicate_events", action="scan")
    assert "groups" in scanned or "duplicates" in scanned
    ics = call(agent, ctx, "export_calendar_ics", event_id=event["id"])
    assert "BEGIN:VCALENDAR" in ics["content"] and "Diwali Dinner" in ics["content"]
    assert ics["count"] == 1
    bulk = call(agent, ctx, "bulk_create_events", events=[
        {"title": "Office Lunch", "start": "2026-12-21T12:00", "end": "2026-12-21T14:00", "location": "Office"},
        {"title": "Diwali Dinner", "start": "2026-12-20T19:00", "end": "2026-12-20T23:00", "location": "Home"},
    ], confirm=True)
    assert bulk["count"] == 1
    assert bulk["skipped"]


def test_multi_event_extraction_and_feasibility(agent):
    ctx = make_ctx(agent)
    result = call(agent, ctx, "extract_multiple_events", text="1. Diwali dinner on 20 Dec 2026 at 7 pm at Home. Host: Riya. Dress code: ethnic. Contact: 9876543210.\n2. Office lunch on 21 Dec 2026 at 12 pm at Office.")
    assert result["count"] == 2
    first = result["events"][0]
    assert first["host"] == "Riya"
    assert first["dress_code"].lower().startswith("ethnic")
    assert first["contact"] == "9876543210"
    assert not agent.store.list_events(ctx.user_id, limit=10)
    analysis = call(agent, ctx, "analyze_invitations", events=[
        {"title": "A", "start": "2026-12-20T10:00", "end": "2026-12-20T11:00", "location": "Home"},
        {"title": "B", "start": "2026-12-20T11:15", "end": "2026-12-20T12:00", "location": "Office"},
    ])
    assert analysis["events"]


def test_guests_tasks_shopping_gifts_and_expenses(agent):
    ctx = make_ctx(agent)
    event = call(agent, ctx, "create_event", title="Diwali Party", start="2026-12-20T19:00", end="2026-12-20T23:00", location="Home", category="festival")["event"]
    plan = call(agent, ctx, "create_plan", title="Diwali Party", event_id=event["id"], date="2026-12-20", headcount=20, budget=20000, occasion="Diwali")["plan"]
    guest = call(agent, ctx, "manage_guests", action="add", plan_id=plan["id"], name="Asha", email="asha@example.com", plus_one=1)["guest"]
    rsvp = call(agent, ctx, "update_rsvp", plan_id=plan["id"], name="Asha", status="accepted")
    assert rsvp["guest"]["status"] == "accepted"
    checkin = call(agent, ctx, "checkin_guest", checkin_code=guest["checkin_code"])
    assert checkin["guest"]["checked_in"] is True
    invitations = call(agent, ctx, "generate_guest_invitations", plan_id=plan["id"], guest_ids=[guest["id"]], include_qr=True, include_ics=True)
    assert invitations["count"] == 1
    dry = call(agent, ctx, "send_invitations", plan_id=plan["id"], guest_ids=[guest["id"]], dry_run=True)
    assert dry["ok"]
    task = call(agent, ctx, "manage_tasks", action="add", plan_id=plan["id"], title="Order mithai", due_date="2026-12-19", priority="high")["task"]
    listed_tasks = call(agent, ctx, "manage_tasks", action="list", plan_id=plan["id"])
    assert listed_tasks["count"] == 1
    done = call(agent, ctx, "manage_tasks", action="complete", task_id=task["id"])
    assert done["task"]["status"] == "done"
    item = call(agent, ctx, "manage_shopping", action="add", plan_id=plan["id"], item_name="Diyas", quantity=6, estimated_cost=600)["item"]
    shopping_summary = call(agent, ctx, "shopping_summary", plan_id=plan["id"])
    assert shopping_summary["estimated_total"] == 3600
    gift = call(agent, ctx, "manage_gifts", action="add", plan_id=plan["id"], recipient_name="Mom", product_name="Silk scarf", budget=3000, price_estimate=2500, status="purchased")["gift"]
    gift_summary = call(agent, ctx, "gift_summary", plan_id=plan["id"])
    assert gift_summary["total"] == 1
    expense = call(agent, ctx, "manage_expenses", action="add", plan_id=plan["id"], category="food", description="Sweets", estimated_cost=5000, actual_cost=4500, paid=True)["expense"]
    budget = call(agent, ctx, "budget_summary", plan_id=plan["id"])
    assert budget["actual_total"] == 4500 and budget["paid_total"] == 4500
    split = call(agent, ctx, "split_expenses", total=4500, people=["A", "B", "C"])
    assert len(split["shares"]) == 3
    assert item["id"] and gift["id"] and expense["id"]


def test_plans_preferences_memory_reports_and_reminders(agent):
    ctx = make_ctx(agent)
    event = call(agent, ctx, "create_event", title="Diwali Party", start="2026-12-20T19:00", end="2026-12-20T23:00", location="Home", category="festival")["event"]
    plan = call(agent, ctx, "create_plan", title="Diwali Party", event_id=event["id"], date="2026-12-20", headcount=20, budget=20000, occasion="Diwali")["plan"]
    venues = call(agent, ctx, "compare_venues", venues=["Home", "Royal Banquet"], headcount=20, budget=80000, origin="Office")
    assert venues["ranked"] or venues["venues"]
    food = call(agent, ctx, "plan_food", plan_id=plan["id"], headcount=20, cuisine="North Indian", dietary="veg", occasion="Diwali")
    assert food["quantities"] and food["grocery_list"]
    ent = call(agent, ctx, "plan_entertainment", plan_id=plan["id"], occasion="Diwali", guests=20, budget=5000)
    assert ent["schedule"] and ent["playlist"]
    theme = call(agent, ctx, "plan_theme", plan_id=plan["id"], occasion="Diwali", venue="Home", guests=20, budget=15000)
    assert theme["palette"] and theme["dress_code"]
    gifts = call(agent, ctx, "recommend_gifts", recipient_name="Mom", relationship="parent", occasion="Diwali", budget=3000, interests=["cooking"])
    assert len(gifts["recommendations"]) >= 3
    assert any("cook" in (item.get("why") or "").lower() or "cook" in (item.get("name") or "").lower() for item in gifts["recommendations"])
    prefs = call(agent, ctx, "manage_preferences", action="update", favorite_cuisines=["South Indian"], budget_max=50000, notification_channels=["email"])
    assert prefs["preferences"]["favorite_cuisines"] == ["South Indian"]
    memory = call(agent, ctx, "manage_memory", action="add", content="Mom loves silk scarves", category="person", subject="Mom")
    listed = call(agent, ctx, "manage_memory", action="list")
    assert listed["count"] == 1 and memory["memory"]["content"] == "Mom loves silk scarves"
    recs = call(agent, ctx, "personalized_recommendations", plan_id=plan["id"], occasion="Diwali")
    assert recs["recommendations"]
    brief = call(agent, ctx, "proactive_brief", days=30)
    assert "priorities" in brief and brief["summary"]["active_plans"] == 1
    digest = call(agent, ctx, "notification_digest", period="weekly")
    assert digest["text"]
    report = call(agent, ctx, "post_event_report", plan_id=plan["id"], notes="Went well")
    assert report["report"]["archived"] is True
    reminders = call(agent, ctx, "schedule_reminders", event_id=event["id"], minutes_before=[1440, 120], channels=["in_app", "email"])
    assert reminders["count"] == 2 and reminders["reminders"][0]["channels"] == ["in_app", "email"]
    first = reminders["reminders"][0]
    snoozed = call(agent, ctx, "manage_reminder", action="snooze", reminder_id=first["id"], minutes=15)
    assert snoozed["reminder"]["status"] == "snoozed"
    deleted = call(agent, ctx, "manage_reminder", action="delete", reminder_id=first["id"], confirm=True)
    assert deleted["deleted"] is True
    status = call(agent, ctx, "aws_integration_status")
    assert status["agentcore"]["enabled"] is False
    cloud = agent.tools.call("cloud_operation", {"operation": "calendar"}, ctx)
    assert cloud["configured"] is False
    memory_cloud = agent.tools.call("cloud_memory", {"action": "recall", "query": "Mom"}, ctx)
    assert memory_cloud["configured"] is False


def test_heuristic_extended_routing(agent):
    def chat(message, session="ext"):
        return agent.chat(ChatRequest(user_id="u1", session_id=session, message=message))

    added = chat("Add Diwali Party on 20 Dec 2026 at 7 pm at Home", "ext-add")
    assert [call.name for call in added.tool_calls] == ["create_event"]
    planned = chat("Plan a Diwali party for 20 people with ₹20,000 on 20 Dec 2026 at Home", "ext-add")
    assert [call.name for call in planned.tool_calls] == ["create_plan"]
    guest = chat("Add guest Asha with email asha@example.com to the Diwali party", "ext-add")
    assert [call.name for call in guest.tool_calls] == ["manage_guests"]
    rsvp = chat("RSVP accepted for Asha", "ext-add")
    assert [call.name for call in rsvp.tool_calls] == ["update_rsvp"]
    assert "accepted" in rsvp.reply.lower()
    task = chat("Add task order mithai due 19 Dec for Diwali party", "ext-add")
    assert [call.name for call in task.tool_calls] == ["manage_tasks"]
    listed = chat("Show my tasks", "ext-add")
    assert [call.name for call in listed.tool_calls] == ["manage_tasks"]
    assert "order mithai" in listed.reply
    multi = chat("Extract multiple events: 1. Dinner on 20 Dec 2026 at 7 pm at Home. 2. Lunch on 21 Dec 2026 at 12 pm at Office.", "ext-multi")
    assert [call.name for call in multi.tool_calls] == ["extract_multiple_events"]
    assert "2 event draft" in multi.reply
    kind = chat("Notify me about ...", "ext-kind")
    assert kind.reply


def test_plan_derived_budget_and_heuristic_regressions(agent):
    ctx = make_ctx(agent)
    event = call(agent, ctx, "create_event", title="Diwali Party", start="2026-12-20T19:00", end="2026-12-20T23:00", location="Home", category="festival")["event"]
    plan = call(agent, ctx, "create_plan", title="Diwali Party", event_id=event["id"], date="2026-12-20", headcount=20, budget=20000, occasion="Diwali", venue="Home")["plan"]
    breakdown = call(agent, ctx, "budget_breakdown", plan_id=plan["id"])
    assert breakdown["total"] == 20000
    assert breakdown["headcount"] == 20
    assert breakdown["per_head"] == 1000
    assert breakdown["categories"]

    def chat(message, session="ext-reg"):
        return agent.chat(ChatRequest(user_id="u1", session_id=session, message=message))

    recurring = chat("Schedule weekly team call for 5 weeks with a reminder 30 minutes before")
    assert [item.name for item in recurring.tool_calls] == ["create_recurring_event"]
    recurring_args = recurring.tool_calls[0].arguments
    assert recurring_args["title"] == "team call"
    assert recurring_args["recurrence"] == "weekly"
    assert recurring_args["count"] == 5
    assert recurring_args["reminder_minutes"] == 30
    assert "5 weekly occurrences" in recurring.reply

    split = chat("Split 4500 between A, B and C for Diwali party")
    assert [item.name for item in split.tool_calls] == ["split_expenses"]
    assert split.tool_calls[0].arguments["total"] == 4500
    assert split.tool_calls[0].arguments["people"] == ["A", "B", "C"]

    week = chat("Show my week schedule")
    assert [item.name for item in week.tool_calls] == ["schedule_summary"]

    call(agent, ctx, "manage_guests", action="add", plan_id=plan["id"], name="Asha")
    call(agent, ctx, "update_rsvp", plan_id=plan["id"], name="Asha", status="accepted")
    checked = chat("Check in Asha")
    assert [item.name for item in checked.tool_calls] == ["checkin_guest"]
    undone = call(agent, ctx, "checkin_guest", name="Asha", undo=True)
    assert undone["guest"]["checked_in"] is False
    assert "undid check-in" in undone["message"].lower()

    invitation = chat("Generate invitations for guests of Diwali party")
    assert [item.name for item in invitation.tool_calls] == ["generate_guest_invitations"]

    item = call(agent, ctx, "manage_shopping", action="add", plan_id=plan["id"], item_name="Diyas", quantity=6, estimated_cost=100)["item"]
    call(agent, ctx, "manage_shopping", action="purchase", item_id=item["id"], actual_cost=550, quantity=6)
    summary = call(agent, ctx, "shopping_summary", plan_id=plan["id"])
    assert summary["estimated_total"] == 600
    assert summary["actual_total"] == 550
