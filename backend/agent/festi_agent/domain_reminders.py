from __future__ import annotations

from datetime import timedelta
from typing import Any

from .aws_services import AgentCoreAdapter, aws_status, emit_observability, invoke_ops_lambda
from .domain_common import ToolContext, as_list, event_plan_details, iso, parse_bool, parse_datetime, require
from .utils import as_int, human_dt

REPEAT_VALUES = {"none", "daily", "weekly", "monthly", "yearly"}
REMINDER_STATUSES = {"scheduled", "done", "dismissed", "snoozed", "cancelled"}


def schedule_reminders(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    event, plan = event_plan_details(ctx, args) if (args.get("event_id") or args.get("plan_id")) else (None, None)
    if event is None and plan is not None and plan.get("event_id"):
        event = ctx.store.get_event(ctx.user_id, str(plan["event_id"]))
    if event is None:
        raise ValueError("event_id is required (or link a plan with a calendar event).")
    start = parse_datetime(event.get("start"), ctx.timezone)
    if not start:
        raise ValueError("Event has no valid start time.")
    channels = [str(item).lower() for item in as_list(args.get("channels") or args.get("channel") or "in_app")]
    repeat = str(args.get("repeat") or "none").strip().lower()
    if repeat not in REPEAT_VALUES:
        repeat = "none"
    raw_offsets = args.get("minutes_before")
    offsets: list[int] = []
    if isinstance(raw_offsets, list):
        offsets = [max(0, as_int(item, 0) or 0) for item in raw_offsets]
    elif raw_offsets is not None:
        offsets = [max(0, as_int(raw_offsets, 0) or 0)]
    if raw_offsets is None:
        offsets = [1440, 120]
    created = []
    custom_reminders = args.get("reminders") if isinstance(args.get("reminders"), list) else []
    for offset in offsets:
        trigger = start - timedelta(minutes=offset)
        title = str(args.get("title") or f"{event.get('title')} reminder")
        note = str(args.get("note") or f"{event.get('title')} starts at {human_dt(start, ctx.timezone)}")
        created.append(
            ctx.store.create_reminder(
                ctx.user_id,
                {
                    "event_id": event["id"], "plan_id": (plan or {}).get("id") or event.get("plan_id"),
                    "title": title, "trigger_at": iso(trigger), "minutes_before": offset,
                    "note": note, "channel": channels[0], "channels": channels, "repeat": repeat,
                },
            )
        )
    for item in custom_reminders:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or args.get("title") or f"{event.get('title')} reminder")
        trigger_dt = parse_datetime(item.get("trigger_at"), ctx.timezone, now=ctx.now) if item.get("trigger_at") else None
        minutes = as_int(item.get("minutes_before"))
        if trigger_dt is None and minutes is not None:
            trigger_dt = start - timedelta(minutes=max(0, minutes))
        if trigger_dt is None:
            trigger_dt = start - timedelta(minutes=60)
        item_channels = [str(ch).lower() for ch in as_list(item.get("channels") or item.get("channel") or channels)]
        item_repeat = str(item.get("repeat") or repeat).lower()
        created.append(
            ctx.store.create_reminder(
                ctx.user_id,
                {
                    "event_id": event["id"], "plan_id": (plan or {}).get("id") or event.get("plan_id"),
                    "title": title, "trigger_at": iso(trigger_dt), "minutes_before": minutes,
                    "note": str(item.get("note") or args.get("note") or ""), "channel": item_channels[0],
                    "channels": item_channels, "repeat": item_repeat if item_repeat in REPEAT_VALUES else "none",
                },
            )
        )
    created.sort(key=lambda item: item.get("trigger_at") or "")
    return {
        "ok": True,
        "event_id": event["id"],
        "plan_id": (plan or {}).get("id") or event.get("plan_id"),
        "count": len(created),
        "reminders": created,
        "reminder": created[0] if len(created) == 1 else None,
        "channels": channels,
        "repeat": repeat,
        "message": f"Scheduled {len(created)} reminder(s) for {event.get('title')} across {', '.join(channels)}.",
    }


def manage_reminder(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or ("list" if args.get("list") else "update")).strip().lower()
    if action in {"list", "show"}:
        reminders = ctx.store.list_reminders(
            ctx.user_id,
            upcoming_only=not parse_bool(args.get("include_past"), False),
            event_id=args.get("event_id"),
            status=args.get("status"),
            channel=args.get("channel"),
            limit=500,
        )
        return {"ok": True, "reminders": reminders, "count": len(reminders)}
    reminder = None
    if args.get("reminder_id"):
        reminder = ctx.store.get_reminder(ctx.user_id, str(args["reminder_id"]))
    if reminder is None and args.get("event_id"):
        candidates = ctx.store.list_reminders(ctx.user_id, upcoming_only=False, event_id=str(args["event_id"]), limit=500)
        if args.get("title"):
            needle = str(args["title"]).lower()
            reminder = next((item for item in candidates if needle in str(item.get("title") or "").lower()), None)
        if reminder is None and candidates:
            reminder = candidates[0]
    if reminder is None:
        raise ValueError("Reminder not found. Provide reminder_id or event_id/title.")
    if action in {"delete", "remove", "cancel"}:
        if not parse_bool(args.get("confirm"), False):
            return {
                "ok": True,
                "needs_confirmation": True,
                "reminder": reminder,
                "message": f"Confirm deleting reminder '{reminder.get('title')}' by calling manage_reminder again with confirm=true.",
            }
        ctx.store.delete_reminder(ctx.user_id, reminder["id"])
        return {"ok": True, "deleted": True, "reminder_id": reminder["id"], "message": f"Deleted reminder '{reminder.get('title')}'."}
    if action in {"update", "edit", "postpone", "snooze", "reschedule"}:
        fields: dict[str, Any] = {}
        for key in ("title", "note"):
            if args.get(key) not in (None, ""):
                fields[key] = str(args[key])
        if args.get("channels") is not None or args.get("channel") is not None:
            channels = [str(ch).lower() for ch in as_list(args.get("channels") or args.get("channel"))]
            fields["channels"] = channels
            fields["channel"] = channels[0]
        if args.get("repeat") is not None:
            repeat = str(args["repeat"]).lower()
            fields["repeat"] = repeat if repeat in REPEAT_VALUES else reminder.get("repeat", "none")
        if args.get("status") is not None:
            status = str(args["status"]).lower()
            fields["status"] = status if status in REMINDER_STATUSES else reminder.get("status", "scheduled")
        if args.get("minutes_before") is not None:
            minutes = max(0, as_int(args["minutes_before"], 0) or 0)
            fields["minutes_before"] = minutes
            if reminder.get("event_id"):
                event = ctx.store.get_event(ctx.user_id, str(reminder["event_id"]))
                start = parse_datetime(event.get("start"), ctx.timezone) if event else None
                if start:
                    fields["trigger_at"] = iso(start - timedelta(minutes=minutes))
        if args.get("trigger_at") is not None:
            parsed = parse_datetime(args["trigger_at"], ctx.timezone, now=ctx.now)
            if not parsed:
                raise ValueError("Could not understand trigger_at.")
            fields["trigger_at"] = iso(parsed)
        if action in {"postpone", "snooze"}:
            current = parse_datetime(reminder.get("trigger_at"), ctx.timezone) or ctx.now
            minutes = as_int(args.get("minutes") or args.get("delay_minutes") or args.get("snooze_minutes"))
            if minutes is None:
                minutes = 10 if action == "snooze" else 60
            fields["trigger_at"] = iso(current + timedelta(minutes=max(1, minutes)))
            fields["snoozed_until"] = fields["trigger_at"]
            fields["status"] = "snoozed" if action == "snooze" else "scheduled"
        elif action == "reschedule" and args.get("days"):
            current = parse_datetime(reminder.get("trigger_at"), ctx.timezone) or ctx.now
            fields["trigger_at"] = iso(current + timedelta(days=as_int(args["days"], 0) or 0))
        updated = ctx.store.update_reminder(ctx.user_id, reminder["id"], fields)
        return {"ok": True, "reminder": updated, "trigger_at_label": human_dt(updated.get("trigger_at"), ctx.timezone), "message": f"Reminder '{updated.get('title')}' updated to {human_dt(updated.get('trigger_at'), ctx.timezone)}."}
    if action in {"complete", "done", "dismiss"}:
        status = "done" if action in {"complete", "done"} else "dismissed"
        updated = ctx.store.update_reminder(ctx.user_id, reminder["id"], {"status": status, "completed_at": iso(ctx.now)})
        return {"ok": True, "reminder": updated, "message": f"Reminder marked {status}."}
    raise ValueError("action must be list, update, postpone, snooze, reschedule, complete or delete.")


def cloud_operation(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    require(args, "operation")
    operation = str(args["operation"]).strip().lower()
    payload = args.get("payload") if isinstance(args.get("payload"), dict) else {k: v for k, v in args.items() if k not in {"operation", "payload", "async", "confirm"}}
    if args.get("event_id") and "event_id" not in payload:
        payload["event_id"] = args["event_id"]
    if args.get("plan_id") and "plan_id" not in payload:
        payload["plan_id"] = args["plan_id"]
    result = invoke_ops_lambda(operation, payload, settings=ctx_settings(ctx), asynchronous=parse_bool(args.get("async"), False))
    emit_observability("cloud_operation", {"operation": operation, "configured": result.get("configured"), "ok": result.get("ok")}, session_id=ctx.session_id, user_id=ctx.user_id)
    if not result.get("configured"):
        result["note"] = "The AWS Lambda operations worker is not configured. The local tools remain available and fully functional."
    return result


def ctx_settings(ctx: ToolContext):
    from .config import get_settings
    return get_settings()


def aws_integration_status(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    status = aws_status(ctx_settings(ctx))
    adapter = AgentCoreAdapter(ctx_settings(ctx))
    status["agentcore"]["runtime_status"] = adapter.status()
    status["available_tools"] = ["create_recurring_event", "bulk_create_events", "schedule_reminders", "manage_gifts", "manage_shopping", "manage_expenses", "budget_summary", "notification_digest", "post_event_report"]
    status["note"] = "AWS integrations are fail-open. API Gateway + Lambda expose the agent; Bedrock handles optional LLM reasoning; AgentCore handles optional runtime/gateway, memory and observability; DynamoDB or RDS can persist state; S3 stores artifacts and exports; SES sends email; Cognito can protect /agent routes; SageMaker AI can serve optional inference endpoints. Use cloud_operation to invoke the Lambda operations worker for calendar, gift, event, budget or reminder operations when AGENT_OPS_LAMBDA_NAME is configured."
    return status


def cloud_memory(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or "recall").strip().lower()
    adapter = AgentCoreAdapter(ctx_settings(ctx))
    if action in {"recall", "search", "get"}:
        return adapter.recall_memories(ctx.user_id, str(args.get("query") or ""), session_id=ctx.session_id, limit=as_int(args.get("limit"), 8) or 8)
    if action in {"save", "remember", "add"}:
        content = str(args.get("content") or args.get("text") or "").strip()
        if not content:
            raise ValueError("content is required to save a memory.")
        return adapter.save_memory(ctx.user_id, ctx.session_id, [{"role": "user", "content": content}])
    raise ValueError("action must be recall or save.")


__all__ = ["schedule_reminders", "manage_reminder", "cloud_operation", "aws_integration_status", "cloud_memory"]
