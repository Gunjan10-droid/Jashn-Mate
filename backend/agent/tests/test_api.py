from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient


def make_client():
    import app as app_module

    return TestClient(app_module.app)


def test_health_tools_and_root():
    client = make_client()
    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["service"] == "FestiSync AI Agent"

    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["ok"] is True
    assert body["active_provider"] == "heuristic"
    assert body["tool_count"] >= 28

    tools = client.get("/agent/tools")
    assert tools.status_code == 200
    assert tools.json()["count"] == 67


def test_chat_events_reminders_and_extract():
    client = make_client()
    user = "api_user_1"

    response = client.post(
        "/agent/chat",
        json={"user_id": user, "session_id": "api_session_1", "message": "Add dentist appointment on 20 Dec at 5 pm"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["tool_calls"][0]["name"] == "create_event"
    assert [action["type"] for action in payload["actions"]] == ["event"]

    events = client.get("/agent/events", params={"user_id": user})
    assert events.status_code == 200
    assert events.json()["count"] == 1
    event_id = events.json()["events"][0]["id"]

    patched = client.patch(f"/agent/events/{event_id}", json={"user_id": user, "title": "Dentist checkup"})
    assert patched.status_code == 200
    assert patched.json()["event"]["title"] == "Dentist checkup"

    reminder = client.post(
        "/agent/chat",
        json={"user_id": user, "session_id": "api_session_1", "message": "remind me 1 hour before dentist checkup"},
    )
    assert reminder.status_code == 200
    assert reminder.json()["tool_calls"][0]["name"] == "create_reminder"

    reminders = client.get("/agent/reminders", params={"user_id": user})
    assert reminders.status_code == 200
    assert reminders.json()["count"] == 1

    extracted = client.post(
        "/agent/extract",
        files={"file": ("invite.txt", b"Diwali party on 10 Nov at 7 pm at Taj Hotel", "text/plain")},
        data={"hint": "event invite"},
    )
    assert extracted.status_code == 200
    draft = extracted.json()["draft"]
    assert draft["title"] == "Diwali party"
    assert draft["start"].endswith("T19:00+05:30")

    empty = client.post("/agent/extract", files={"file": ("empty.txt", b"", "text/plain")})
    assert empty.status_code == 400

    session = client.get("/agent/sessions/api_session_1", params={"user_id": user})
    assert session.status_code == 200
    assert len(session.json()["messages"]) >= 2

    deleted = client.delete(f"/agent/events/{event_id}", params={"user_id": user})
    assert deleted.status_code == 200
    assert deleted.json()["ok"] is True

    reset = client.delete("/agent/sessions/api_session_1", params={"user_id": user})
    assert reset.status_code == 200
    missing = client.get("/agent/sessions/api_session_1", params={"user_id": user})
    assert missing.status_code == 404


def test_chat_plan_and_plan_endpoints():
    client = make_client()
    user = "api_user_2"
    session = "api_session_2"

    first = client.post(
        "/agent/chat",
        json={"user_id": user, "session_id": session, "message": "Plan a birthday party for 20 people with budget 10000 on 25 Dec in Pune"},
    )
    assert first.status_code == 200
    assert first.json()["tool_calls"] == []

    created = client.post("/agent/chat", json={"user_id": user, "session_id": session, "message": "suggest a place"})
    assert created.status_code == 200
    assert created.json()["tool_calls"][0]["name"] == "create_plan"
    assert "plan" in [action["type"] for action in created.json()["actions"]]

    plans = client.get("/agent/plans", params={"user_id": user})
    assert plans.status_code == 200
    assert plans.json()["count"] == 1
    plan_id = plans.json()["plans"][0]["id"]

    plan = client.get(f"/agent/plans/{plan_id}", params={"user_id": user})
    assert plan.status_code == 200
    assert plan.json()["plan"]["occasion"] == "birthday"

    festivals = client.get("/agent/festivals", params={"days": 365})
    assert festivals.status_code == 200
    assert festivals.json()["festivals"]
    target = date(2027, 10, 29).isoformat()
    assert isinstance(target, str)


def test_extended_feature_endpoints_and_fail_open_aws():
    client = make_client()
    user = "api_user_ext"
    created = client.post(
        "/agent/chat",
        json={"user_id": user, "session_id": "api_ext_session", "message": "Plan a Diwali party for 20 people with budget 20000 on 20 Dec 2026 at Home"},
    )
    assert created.status_code == 200
    plans = client.get("/agent/plans", params={"user_id": user})
    plan_id = plans.json()["plans"][0]["id"]

    guest = client.post("/agent/guests", json={"user_id": user, "plan_id": plan_id, "name": "Asha", "email": "asha@example.com"})
    assert guest.status_code == 200
    rsvp = client.post("/agent/guests/rsvp", json={"user_id": user, "plan_id": plan_id, "name": "Asha", "status": "accepted"})
    assert rsvp.status_code == 200 and rsvp.json()["guest"]["status"] == "accepted"
    task = client.post("/agent/tasks", json={"user_id": user, "plan_id": plan_id, "title": "Order mithai", "due_date": "2026-12-19"})
    assert task.status_code == 200
    tasks = client.get("/agent/tasks", params={"user_id": user, "plan_id": plan_id})
    assert tasks.json()["count"] == 1

    shopping = client.post("/agent/shopping", json={"user_id": user, "plan_id": plan_id, "item_name": "Diyas", "quantity": 6, "estimated_cost": 100})
    assert shopping.status_code == 200
    expense = client.post("/agent/expenses", json={"user_id": user, "plan_id": plan_id, "category": "food", "description": "Sweets", "actual_cost": 450, "paid": True})
    assert expense.status_code == 200
    budget = client.get("/agent/budget/summary", params={"user_id": user, "plan_id": plan_id})
    assert budget.status_code == 200 and budget.json()["actual_total"] == 450

    guide = client.get("/agent/festival-guide", params={"name": "Diwali", "year": 2026})
    assert guide.status_code == 200 and guide.json()["traditions"]
    ics = client.get("/agent/calendar/ics", params={"user_id": user})
    assert ics.status_code == 200 and "BEGIN:VCALENDAR" in ics.json()["content"]
    status = client.get("/agent/aws/status")
    assert status.status_code == 200 and status.json()["agentcore"]["enabled"] is False
    missing = client.post("/agent/aws/operation", json={"user_id": user, "operation": "calendar"})
    assert missing.status_code == 503



def test_legacy_api_binds_verified_subject(monkeypatch):
    from fastapi.testclient import TestClient
    import app as legacy

    monkeypatch.setattr(legacy.settings, "cognito_user_pool_id", "test-pool")
    monkeypatch.setattr(legacy.settings, "cognito_app_client_id", "test-client")
    monkeypatch.setattr(legacy.CognitoAuthenticator, "verify", lambda self, header: {"sub": "alice"})
    client = TestClient(legacy.app)
    assert client.get("/agent/events", params={"user_id": "bob"}).status_code == 403
    assert client.post("/agent/events", json={"user_id": "bob"}).status_code == 403
    assert client.post("/agent/chat", json={"user_id": "bob", "message": "Hi"}).status_code == 403
    assert client.get("/agent/events").status_code == 200
