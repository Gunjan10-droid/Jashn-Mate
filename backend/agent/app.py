from __future__ import annotations

from contextvars import ContextVar
from typing import Any

import base64
import os

from fastapi import Body, Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from festi_agent import FestiAgent, __version__, get_settings
from festi_agent.aws_services import S3ArtifactStore, SageMakerAdapter
from festi_agent.cognito import CognitoAuthError, CognitoAuthenticator
from festi_agent.models import ChatRequest, ChatResponse, ExtractResponse
from festi_agent.utils import human_dt, iso, now_in

settings = get_settings()
agent = FestiAgent(settings)
verified_subject: ContextVar[str | None] = ContextVar("verified_agent_subject", default=None)

app = FastAPI(
    title="FestiSync AI Agent",
    version=__version__,
    description=(
        "Event and festival planning agent for FestiSync. Chat with the agent, extract events "
        "from text/PDF/images/audio, and manage the calendar, plans and reminders."
    ),
)

_origins = settings.cors_origin_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def cognito_auth_middleware(request: Request, call_next):
    """Optional Amazon Cognito protection for all /agent routes."""
    path = request.url.path
    # Browser CORS preflights never carry credentials; let CORSMiddleware answer them.
    if request.method == "OPTIONS" and request.headers.get("access-control-request-method"):
        return await call_next(request)
    if path.startswith("/agent"):
        if settings.cognito_enabled:
            if path.startswith("/agent/aws/"):
                return JSONResponse(status_code=404, content={"error": "not_found"})
            header = request.headers.get("authorization") or request.headers.get("Authorization") or ""
            try:
                claims = CognitoAuthenticator(settings).verify(header)
            except CognitoAuthError as exc:
                return JSONResponse(
                    status_code=401,
                    content={"ok": False, "error": "unauthorized", "detail": str(exc)},
                    headers={"WWW-Authenticate": "Bearer"},
                )
            request.state.cognito_claims = claims
            token = verified_subject.set(claims["sub"])
            try:
                return await call_next(request)
            finally:
                verified_subject.reset(token)
        elif settings.cognito_required or not settings.local_demo or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
            return JSONResponse(
                status_code=503,
                content={"ok": False, "error": "cognito_not_configured", "detail": "Cognito authentication is required but AGENT_COGNITO_USER_POOL_ID / AGENT_COGNITO_APP_CLIENT_ID are not configured."},
            )
    return await call_next(request)


def owned_subject(asserted: str | None = None) -> str:
    subject = verified_subject.get()
    if subject:
        if asserted and asserted != subject:
            raise HTTPException(status_code=403, detail="Account identity does not match the authenticated user.")
        return subject
    if not asserted:
        raise HTTPException(status_code=400, detail="user_id is required in offline development mode.")
    return asserted


def query_subject(user_id: str | None = Query(None)) -> str:
    return owned_subject(user_id)


@app.get("/")
def root() -> dict[str, Any]:
    return {
        "service": "FestiSync AI Agent",
        "version": __version__,
        "docs": "/docs",
        "status": "/health",
        "provider": agent.status().get("active_provider"),
    }


@app.get("/health")
def health() -> dict[str, Any]:
    status = agent.status()
    return {
        "ok": True,
        "service": "festi-agent",
        "version": __version__,
        "time": iso(now_in(settings.timezone)),
        **status,
    }


@app.get("/agent/tools")
def list_tools() -> dict[str, Any]:
    tools = []
    for name in agent.tools.names():
        tool = agent.tools.get(name)
        if tool:
            tools.append(
                {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                    "required": tool.required,
                }
            )
    return {"count": len(tools), "tools": tools}


@app.post("/agent/chat", response_model=ChatResponse)
def chat(request: Request, body: ChatRequest) -> ChatResponse:
    claims = getattr(request.state, "cognito_claims", None)
    if claims:
        body = body.model_copy(update={"user_id": owned_subject(body.user_id)})
    return agent.chat(body)


@app.post("/agent/extract", response_model=ExtractResponse)
async def extract(
    file: UploadFile = File(...),
    hint: str = Form(""),
    timezone: str | None = Form(None),
) -> ExtractResponse:
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File is larger than the {settings.max_upload_mb} MB limit.",
        )
    result = agent.extract(
        filename=file.filename or "attachment",
        mime_type=file.content_type,
        data=data,
        hint=hint,
        timezone=timezone,
    )
    return result


@app.get("/agent/sessions/{session_id}")
def get_session(session_id: str, user_id: str = Depends(query_subject)) -> dict[str, Any]:
    session = agent.get_session(session_id, user_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {
        "session_id": session_id,
        "user_id": user_id,
        "messages": session.get("messages", []),
        "updated_at": session.get("updated_at") or session.get("created_at"),
    }


@app.delete("/agent/sessions/{session_id}")
def reset_session(session_id: str, user_id: str = Depends(query_subject)) -> dict[str, Any]:
    deleted = agent.reset_session(session_id, user_id)
    return {"ok": deleted, "session_id": session_id}


# --------------------------------------------------------------- convenience REST
# The chat agent is the main interface. These endpoints reuse the same tools so the
# calendar/reminders pages can read and write the same store.


@app.get("/agent/events")
def get_events(
    user_id: str = Depends(query_subject),
    from_date: str | None = Query(None, alias="from"),
    to_date: str | None = Query(None, alias="to"),
    category: str | None = None,
    q: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    ctx = agent._context(user_id, "api", None)
    args: dict[str, Any] = {"limit": limit}
    if from_date:
        args["from"] = from_date
    if to_date:
        args["to"] = to_date
    if category:
        args["category"] = category
    if q:
        args["query"] = q
    if not from_date and not to_date:
        args["include_past"] = True
    result = agent.tools.call("list_events", args, ctx)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@app.post("/agent/events")
def post_event(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id = owned_subject(str(payload.get("user_id") or "").strip())
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required.")
    body = {key: value for key, value in payload.items() if key != "user_id"}
    ctx = agent._context(user_id, "api", payload.get("timezone"))
    result = agent.tools.call("create_event", body, ctx)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@app.patch("/agent/events/{event_id}")
def patch_event(event_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id = owned_subject(str(payload.get("user_id") or "").strip())
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required.")
    body = {key: value for key, value in payload.items() if key not in {"user_id", "timezone"}}
    body["event_id"] = event_id
    ctx = agent._context(user_id, "api", payload.get("timezone"))
    result = agent.tools.call("update_event", body, ctx)
    if not result.get("ok"):
        status = 404 if "not found" in str(result.get("error", "")).lower() else 400
        raise HTTPException(status_code=status, detail=result.get("error"))
    return result


@app.delete("/agent/events/{event_id}")
def delete_event_endpoint(event_id: str, user_id: str = Depends(query_subject)) -> dict[str, Any]:
    ctx = agent._context(user_id, "api", None)
    result = agent.tools.call("delete_event", {"event_id": event_id, "confirm": True}, ctx)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@app.get("/agent/plans")
def get_plans(user_id: str = Depends(query_subject)) -> dict[str, Any]:
    ctx = agent._context(user_id, "api", None)
    result = agent.tools.call("list_plans", {}, ctx)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@app.get("/agent/plans/{plan_id}")
def get_plan_endpoint(plan_id: str, user_id: str = Depends(query_subject)) -> dict[str, Any]:
    ctx = agent._context(user_id, "api", None)
    result = agent.tools.call("get_plan", {"plan_id": plan_id}, ctx)
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error"))
    return result


@app.get("/agent/reminders")
def get_reminders(user_id: str = Depends(query_subject), include_past: bool = False) -> dict[str, Any]:
    ctx = agent._context(user_id, "api", None)
    result = agent.tools.call("list_reminders", {"include_past": include_past}, ctx)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@app.get("/agent/festivals")
def get_festivals(days: int = 365) -> dict[str, Any]:
    ctx = agent._context("api", "api", None)
    result = agent.tools.call("list_festivals", {"days": days}, ctx)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


# ============================================================ extended feature APIs
def _ctx(user_id: str, session_id: str = "api", timezone: str | None = None):
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required.")
    return agent._context(user_id, session_id, timezone)


def _run_tool(name: str, args: dict[str, Any], user_id: str, timezone: str | None = None, session_id: str = "api", not_found_status: int = 400) -> dict[str, Any]:
    result = agent.tools.call(name, args, _ctx(user_id, session_id, timezone))
    if not result.get("ok"):
        error = str(result.get("error") or "Tool call failed.")
        status = not_found_status if ("not found" in error.lower() or "missing required" in error.lower()) else 400
        raise HTTPException(status_code=status, detail=error)
    return result


def _payload_user(payload: dict[str, Any]) -> tuple[str, str | None, dict[str, Any]]:
    user_id = owned_subject(str(payload.get("user_id") or "").strip())
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required.")
    timezone = payload.get("timezone")
    body = {key: value for key, value in payload.items() if key not in {"user_id", "timezone"}}
    return user_id, timezone, body


@app.get("/agent/festival-guide")
def festival_guide_endpoint(name: str, year: int | None = None, country: str | None = None, region: str | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {"name": name}
    if year:
        args["year"] = year
    if country:
        args["country"] = country
    if region:
        args["region"] = region
    return _run_tool("festival_guide", args, "api")


@app.post("/agent/calendar/recurring")
def create_recurring_event_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("create_recurring_event", body, user_id, timezone)


@app.patch("/agent/calendar/recurring/{series_id}")
def manage_recurring_series_endpoint(series_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body["series_id"] = series_id
    body.setdefault("action", "list")
    return _run_tool("manage_recurring_series", body, user_id, timezone)


@app.get("/agent/calendar/alternatives")
def alternative_slots_endpoint(user_id: str = Depends(query_subject), event_id: str | None = None, duration_minutes: int | None = None, date: str | None = None, days: int = 7, limit: int = 5) -> dict[str, Any]:
    args: dict[str, Any] = {"days": days, "limit": limit}
    if event_id:
        args["event_id"] = event_id
    if duration_minutes:
        args["duration_minutes"] = duration_minutes
    if date:
        args["date"] = date
    return _run_tool("find_alternative_slots", args, user_id)


@app.get("/agent/calendar/summary")
def schedule_summary_endpoint(user_id: str = Depends(query_subject), period: str = "week", date: str | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {"period": period}
    if date:
        args["date"] = date
    return _run_tool("schedule_summary", args, user_id)


@app.get("/agent/calendar/duplicates")
def duplicate_events_endpoint(user_id: str = Depends(query_subject)) -> dict[str, Any]:
    return _run_tool("detect_duplicate_events", {"action": "scan"}, user_id)


@app.get("/agent/calendar/ics")
def export_calendar_ics_endpoint(user_id: str = Depends(query_subject), start: str | None = None, end: str | None = None, category: str | None = None, event_id: str | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {}
    for key, value in (("start", start), ("end", end), ("category", category), ("event_id", event_id)):
        if value:
            args[key] = value
    return _run_tool("export_calendar_ics", args, user_id)


@app.post("/agent/calendar/bulk")
def bulk_create_events_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("bulk_create_events", body, user_id, timezone)


@app.post("/agent/invitations/analyze")
def analyze_invitations_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("analyze_invitations", body, user_id, timezone)


@app.post("/agent/extract-multiple")
def extract_multiple_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    if not body.get("text"):
        raise HTTPException(status_code=400, detail="text is required.")
    return _run_tool("extract_multiple_events", body, user_id, timezone)


@app.get("/agent/guests")
def list_guests_endpoint(user_id: str = Depends(query_subject), event_id: str | None = None, plan_id: str | None = None, status: str | None = None, q: str | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {"action": "list"}
    for key, value in (("event_id", event_id), ("plan_id", plan_id), ("status", status), ("query", q)):
        if value:
            args[key] = value
    return _run_tool("manage_guests", args, user_id)


@app.post("/agent/guests")
def add_guests_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body.setdefault("action", "add")
    return _run_tool("manage_guests", body, user_id, timezone)


@app.patch("/agent/guests/{guest_id}")
def update_guest_endpoint(guest_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body["guest_id"] = guest_id
    if body.get("status"):
        return _run_tool("update_rsvp", body, user_id, timezone)
    body.setdefault("action", "update")
    return _run_tool("manage_guests", body, user_id, timezone)


@app.post("/agent/guests/rsvp")
def rsvp_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("update_rsvp", body, user_id, timezone)


@app.post("/agent/guests/checkin")
def checkin_guest_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("checkin_guest", body, user_id, timezone)


@app.get("/agent/guests/checkin/{code}")
def checkin_guest_by_code(code: str, user_id: str = Depends(query_subject)) -> dict[str, Any]:
    return _run_tool("checkin_guest", {"checkin_code": code}, user_id)


@app.post("/agent/guests/invitations")
def guest_invitations_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    if body.get("send"):
        body.pop("send", None)
        return _run_tool("send_invitations", body, user_id, timezone)
    for key in ("confirm", "dry_run"):
        body.pop(key, None)
    return _run_tool("generate_guest_invitations", body, user_id, timezone)


@app.post("/agent/guests/invitations/send")
def send_invitations_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("send_invitations", body, user_id, timezone)


@app.get("/agent/tasks")
def list_tasks_endpoint(user_id: str = Depends(query_subject), event_id: str | None = None, plan_id: str | None = None, status: str | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {"action": "list"}
    for key, value in (("event_id", event_id), ("plan_id", plan_id), ("status", status)):
        if value:
            args[key] = value
    return _run_tool("manage_tasks", args, user_id)


@app.post("/agent/tasks")
def add_task_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body.setdefault("action", "add")
    return _run_tool("manage_tasks", body, user_id, timezone)


@app.patch("/agent/tasks/{task_id}")
def update_task_endpoint(task_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body["task_id"] = task_id
    body.setdefault("action", "update")
    return _run_tool("manage_tasks", body, user_id, timezone)


@app.delete("/agent/tasks/{task_id}")
def delete_task_endpoint(task_id: str, user_id: str = Depends(query_subject)) -> dict[str, Any]:
    return _run_tool("manage_tasks", {"task_id": task_id, "action": "delete"}, user_id)


@app.post("/agent/venues/compare")
def compare_venues_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("compare_venues", body, user_id, timezone)


@app.post("/agent/food/plan")
def plan_food_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("plan_food", body, user_id, timezone)


@app.post("/agent/entertainment/plan")
def plan_entertainment_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("plan_entertainment", body, user_id, timezone)


@app.post("/agent/theme/plan")
def plan_theme_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("plan_theme", body, user_id, timezone)


@app.post("/agent/gifts/recommend")
def recommend_gifts_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("recommend_gifts", body, user_id, timezone)


@app.get("/agent/gifts")
def list_gifts_endpoint(user_id: str = Depends(query_subject), event_id: str | None = None, plan_id: str | None = None, status: str | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {"action": "list"}
    for key, value in (("event_id", event_id), ("plan_id", plan_id), ("status", status)):
        if value:
            args[key] = value
    return _run_tool("manage_gifts", args, user_id)


@app.post("/agent/gifts")
def add_gift_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body.setdefault("action", "add")
    return _run_tool("manage_gifts", body, user_id, timezone)


@app.patch("/agent/gifts/{gift_id}")
def update_gift_endpoint(gift_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body["gift_id"] = gift_id
    body.setdefault("action", "update")
    return _run_tool("manage_gifts", body, user_id, timezone)


@app.get("/agent/gifts/summary")
def gift_summary_endpoint(user_id: str = Depends(query_subject), event_id: str | None = None, plan_id: str | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {}
    if event_id:
        args["event_id"] = event_id
    if plan_id:
        args["plan_id"] = plan_id
    return _run_tool("gift_summary", args, user_id)


@app.get("/agent/shopping")
def list_shopping_endpoint(user_id: str = Depends(query_subject), event_id: str | None = None, plan_id: str | None = None, status: str | None = None, category: str | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {"action": "list"}
    for key, value in (("event_id", event_id), ("plan_id", plan_id), ("status", status), ("category", category)):
        if value:
            args[key] = value
    return _run_tool("manage_shopping", args, user_id)


@app.post("/agent/shopping")
def add_shopping_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body.setdefault("action", "add")
    return _run_tool("manage_shopping", body, user_id, timezone)


@app.patch("/agent/shopping/{item_id}")
def update_shopping_endpoint(item_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body["item_id"] = item_id
    body.setdefault("action", "update")
    return _run_tool("manage_shopping", body, user_id, timezone)


@app.get("/agent/shopping/summary")
def shopping_summary_endpoint(user_id: str = Depends(query_subject), event_id: str | None = None, plan_id: str | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {}
    if event_id:
        args["event_id"] = event_id
    if plan_id:
        args["plan_id"] = plan_id
    return _run_tool("shopping_summary", args, user_id)


@app.get("/agent/expenses")
def list_expenses_endpoint(user_id: str = Depends(query_subject), event_id: str | None = None, plan_id: str | None = None, category: str | None = None, paid: bool | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {"action": "list"}
    for key, value in (("event_id", event_id), ("plan_id", plan_id), ("category", category), ("paid", paid)):
        if value is not None:
            args[key] = value
    return _run_tool("manage_expenses", args, user_id)


@app.post("/agent/expenses")
def add_expense_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body.setdefault("action", "add")
    return _run_tool("manage_expenses", body, user_id, timezone)


@app.patch("/agent/expenses/{expense_id}")
def update_expense_endpoint(expense_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body["expense_id"] = expense_id
    body.setdefault("action", "update")
    return _run_tool("manage_expenses", body, user_id, timezone)


@app.get("/agent/budget/summary")
def budget_summary_endpoint(user_id: str = Depends(query_subject), event_id: str | None = None, plan_id: str | None = None, occasion: str | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {}
    for key, value in (("event_id", event_id), ("plan_id", plan_id), ("occasion", occasion)):
        if value:
            args[key] = value
    return _run_tool("budget_summary", args, user_id)


@app.post("/agent/expenses/split")
def split_expenses_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("split_expenses", body, user_id, timezone)


@app.get("/agent/preferences")
def get_preferences_endpoint(user_id: str = Depends(query_subject)) -> dict[str, Any]:
    return _run_tool("manage_preferences", {"action": "get"}, user_id)


@app.put("/agent/preferences")
def update_preferences_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    pooled: dict[str, Any] = {"action": "update"}
    prefs = body.pop("preferences", None)
    if isinstance(prefs, dict):
        pooled.update(prefs)
    pooled.update(body)
    return _run_tool("manage_preferences", pooled, user_id, timezone)


@app.get("/agent/memories")
def list_memories_endpoint(user_id: str = Depends(query_subject), query: str | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {"action": "search" if query else "list"}
    if query:
        args["query"] = query
    return _run_tool("manage_memory", args, user_id)


@app.post("/agent/memories")
def add_memory_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body.setdefault("action", "add")
    return _run_tool("manage_memory", body, user_id, timezone)


@app.post("/agent/recommendations")
def recommendations_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("personalized_recommendations", body, user_id, timezone)


@app.get("/agent/brief")
def proactive_brief_endpoint(user_id: str = Depends(query_subject), days: int = 14) -> dict[str, Any]:
    return _run_tool("proactive_brief", {"days": days}, user_id)


@app.get("/agent/digest")
def notification_digest_endpoint(user_id: str = Depends(query_subject), period: str = "daily") -> dict[str, Any]:
    return _run_tool("notification_digest", {"period": period}, user_id)


@app.post("/agent/post-event")
def post_event_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("post_event_report", body, user_id, timezone)


@app.post("/agent/reminders/schedule")
def schedule_reminders_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    return _run_tool("schedule_reminders", body, user_id, timezone)


@app.patch("/agent/reminders/{reminder_id}")
def manage_reminder_endpoint(reminder_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    body["reminder_id"] = reminder_id
    body.setdefault("action", "update")
    return _run_tool("manage_reminder", body, user_id, timezone)


@app.get("/agent/aws/status")
def aws_status_endpoint() -> dict[str, Any]:
    ctx = agent._context("api", "api", None)
    return _run_tool("aws_integration_status", {}, "api")


@app.post("/agent/aws/operation")
def aws_operation_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, timezone, body = _payload_user(payload)
    result = agent.tools.call("cloud_operation", body, _ctx(user_id, "api", timezone))
    if not result.get("configured"):
        raise HTTPException(status_code=503, detail=result.get("note") or result.get("error") or "AWS operations worker is not configured.")
    if not result.get("ok"):
        raise HTTPException(status_code=502, detail=result.get("error") or "AWS operation failed.")
    return result


@app.post("/agent/aws/runtime")
def agentcore_runtime_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    from festi_agent.aws_services import AgentCoreAdapter

    user_id, timezone, body = _payload_user(payload)
    session_id = str(body.get("session_id") or "api")
    adapter = AgentCoreAdapter(settings)
    result = adapter.invoke_runtime({"message": body.get("message") or body, "user_id": user_id, "timezone": timezone, "session_id": session_id}, session_id=session_id, user_id=user_id)
    if not result.get("configured"):
        raise HTTPException(status_code=503, detail=result.get("error") or "AgentCore runtime/gateway is not configured.")
    if not result.get("ok"):
        raise HTTPException(status_code=502, detail=result.get("error") or "AgentCore runtime invocation failed.")
    return result


@app.get("/agent/aws/memory")
def agentcore_memory_recall_endpoint(user_id: str = Depends(query_subject), query: str = "", session_id: str = "api", limit: int = 8) -> dict[str, Any]:
    from festi_agent.aws_services import AgentCoreAdapter

    result = AgentCoreAdapter(settings).recall_memories(user_id, query, session_id=session_id, limit=limit)
    if not result.get("configured"):
        raise HTTPException(status_code=503, detail=result.get("note") or result.get("error") or "AgentCore memory is not configured.")
    if not result.get("ok"):
        raise HTTPException(status_code=502, detail=result.get("error"))
    return result


@app.post("/agent/aws/memory")
def agentcore_memory_save_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    from festi_agent.aws_services import AgentCoreAdapter

    user_id, _, body = _payload_user(payload)
    content = str(body.get("content") or "").strip()
    if not content:
        raise HTTPException(status_code=400, detail="content is required.")
    result = AgentCoreAdapter(settings).save_memory(user_id, str(body.get("session_id") or "api"), [{"role": "user", "content": content}])
    if not result.get("configured"):
        raise HTTPException(status_code=503, detail="AgentCore memory is not configured.")
    if not result.get("ok"):
        raise HTTPException(status_code=502, detail=result.get("error"))
    return result


# ---------------------------------------------------------- optional AWS services
@app.get("/agent/auth/me")
def cognito_me_endpoint(request: Request) -> dict[str, Any]:
    claims = getattr(request.state, "cognito_claims", None)
    return {
        "ok": True,
        "authenticated": bool(claims),
        "cognito": CognitoAuthenticator(settings).status(),
        "claims": claims or None,
    }


def _aws_service_unavailable(result: dict[str, Any]) -> HTTPException:
    if not result.get("configured"):
        return HTTPException(status_code=503, detail=result.get("error") or result.get("note") or "AWS service is not configured.")
    return HTTPException(status_code=502, detail=result.get("error") or "AWS service call failed.")


@app.post("/agent/aws/s3/artifacts")
def s3_upload_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, _, body = _payload_user(payload)
    key = str(body.get("key") or "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="key is required.")
    content_type = str(body.get("content_type") or "application/octet-stream")
    metadata = body.get("metadata") if isinstance(body.get("metadata"), dict) else None
    store = S3ArtifactStore(settings)
    if not store.configured:
        raise HTTPException(status_code=503, detail="Amazon S3 artifacts are not configured (AGENT_S3_BUCKET).")
    try:
        if body.get("content_base64") is not None:
            data = base64.b64decode(str(body["content_base64"]), validate=True)
        elif body.get("text") is not None:
            data = str(body["text"]).encode("utf-8")
        elif body.get("json") is not None:
            import json as _json
            data = _json.dumps(body["json"], ensure_ascii=False, default=str).encode("utf-8")
            content_type = content_type if content_type != "application/octet-stream" else "application/json"
        else:
            raise ValueError("Provide content_base64, text or json.")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid artifact content: {exc}") from exc
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"Artifact is larger than the {settings.max_upload_mb} MB limit.")
    result = store.put_bytes(user_id, key, data, content_type=content_type, metadata=metadata)
    if not result.get("ok"):
        raise _aws_service_unavailable(result)
    return result


@app.get("/agent/aws/s3/artifacts")
def s3_list_endpoint(user_id: str = Depends(query_subject), prefix: str = "", limit: int = 100) -> dict[str, Any]:
    result = S3ArtifactStore(settings).list_objects(user_id, prefix=prefix, limit=limit)
    if not result.get("ok"):
        raise _aws_service_unavailable(result)
    return result


@app.get("/agent/aws/s3/artifacts/{key:path}")
def s3_presign_endpoint(key: str, user_id: str = Depends(query_subject), expires_in: int | None = None) -> dict[str, Any]:
    result = S3ArtifactStore(settings).presign_get(user_id, key, expires_in=expires_in)
    if not result.get("ok"):
        raise _aws_service_unavailable(result)
    return result


@app.delete("/agent/aws/s3/artifacts/{key:path}")
def s3_delete_endpoint(key: str, user_id: str = Depends(query_subject)) -> dict[str, Any]:
    result = S3ArtifactStore(settings).delete(user_id, key)
    if not result.get("ok"):
        raise _aws_service_unavailable(result)
    return result


@app.post("/agent/aws/sagemaker/predict")
def sagemaker_predict_endpoint(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    user_id, _, body = _payload_user(payload)
    adapter = SageMakerAdapter(settings)
    if not adapter.configured:
        raise HTTPException(status_code=503, detail="AGENT_SAGEMAKER_ENDPOINT_NAME is not configured.")
    content_type = str(body.get("content_type") or "application/json")
    accept = str(body.get("accept") or "application/json")
    model_input = body.get("input", body.get("instances", body.get("payload", {})))
    if isinstance(model_input, dict):
        model_input = {**model_input, "user_id": user_id} if "user_id" not in model_input else model_input
    result = adapter.predict(model_input, content_type=content_type, accept=accept)
    if not result.get("ok"):
        raise _aws_service_unavailable(result)
    return result
