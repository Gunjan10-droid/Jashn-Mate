from __future__ import annotations

import base64
import re
import uuid
from datetime import datetime, time, timedelta
from typing import Any
from urllib.parse import quote_plus

from . import suggestions
from .domain_common import (
    ToolContext,
    as_list,
    clean_fields,
    date_label,
    dt_label,
    event_end,
    event_plan_details,
    event_start,
    find_by_text,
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
from .travel import estimate_travel
from .utils import as_float, as_int, format_currency, parse_budget, parse_headcount, to_date

# ------------------------------------------------------------------------ facilities
VENUE_FACILITIES = {
    "home": ["kitchen or caterer access", "washroom", "parking on street", "backup indoor space"],
    "rooftop": ["open-air deck", "fairy-light points", "lift or stairs access", "noise curfew check"],
    "restaurant": ["private room", "fixed menu", "service staff", "parking", "cake-cutting slot"],
    "banquet": ["hall capacity", "parking", "power backup", "in-house catering", "decor permissions"],
    "resort": ["stay rooms", "lawn or hall", "in-house catering", "parking", "music curfew"],
    "community": ["flexible vendors", "kitchen access", "parking", "lift", "cleaning deposit"],
    "outdoor": ["open lawn", "canopy required", "washroom access", "weather backup needed"],
    "office": ["event room", "projector or AV", "kitchenette", "building access rules"],
    "virtual": ["video link", "breakout rooms", "screen sharing", "recording option"],
    "venue": ["confirm capacity", "parking", "catering policy", "power backup"],
}


def _facilities(kind: str) -> list[str]:
    return list(VENUE_FACILITIES.get(str(kind or "venue"), VENUE_FACILITIES["venue"]))


# ---------------------------------------------------------------------------- guests
GUEST_STATUSES = {"pending", "accepted", "declined", "maybe", "waitlist"}
GUEST_CATEGORIES = {"family", "friend", "colleague", "vip", "kids", "neighbor", "other"}


def _new_checkin_code() -> str:
    return uuid.uuid4().hex[:10]


def _normalize_guest_fields(args: dict[str, Any]) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for key in ("name", "contact", "email", "phone", "notes", "dietary"):
        if args.get(key) not in (None, ""):
            fields[key] = str(args[key]).strip()
    if args.get("status") is not None:
        status = str(args["status"]).strip().lower()
        fields["status"] = status if status in GUEST_STATUSES else "pending"
    if args.get("category") is not None:
        category = str(args["category"]).strip().lower()
        fields["category"] = category if category in GUEST_CATEGORIES else "other"
    if args.get("plus_one") is not None:
        plus = args["plus_one"]
        fields["plus_one"] = parse_bool(plus) if isinstance(plus, (bool, str)) else max(0, as_int(plus, 0) or 0)
    if args.get("dietary") is not None:
        fields["dietary"] = str(args["dietary"]).strip()
    return fields


def manage_guests(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or ("list" if args.get("list") else "add")).strip().lower()
    event, plan = event_plan_details(ctx, args) if (args.get("event_id") or args.get("plan_id")) else (None, None)
    event_id = (event or {}).get("id") or args.get("event_id")
    plan_id = (plan or {}).get("id") or args.get("plan_id")
    if action in {"list", "show"}:
        filters: dict[str, Any] = {}
        if event_id:
            filters["event_id"] = event_id
        if plan_id and not event_id:
            filters["plan_id"] = plan_id
        if args.get("status"):
            filters["status"] = str(args["status"]).strip().lower()
        if args.get("category"):
            filters["category"] = str(args["category"]).strip().lower()
        guests = ctx.store.list_records("guests", ctx.user_id, filters=filters or None, limit=500, sort_key="name")
        query = str(args.get("query") or "").strip().lower()
        if query:
            guests = [guest for guest in guests if query in " ".join(str(guest.get(key) or "") for key in ("name", "contact", "email", "phone", "notes")).lower()]
        return {"ok": True, "guests": guests, "summary": guest_summary(guests), "count": len(guests)}
    if action in {"add", "add_guest", "import", "invite"}:
        if not (event_id or plan_id):
            raise ValueError("event_id or plan_id is required.")
        rows = args.get("guests") if isinstance(args.get("guests"), list) else [args]
        created: list[dict[str, Any]] = []
        updated: list[dict[str, Any]] = []
        skipped: list[dict[str, Any]] = []
        existing_filters: dict[str, Any] = {}
        if event_id:
            existing_filters["event_id"] = event_id
        if plan_id and not event_id:
            existing_filters["plan_id"] = plan_id
        existing = ctx.store.list_records("guests", ctx.user_id, filters=existing_filters, limit=500)
        for raw in rows:
            if not isinstance(raw, dict):
                skipped.append({"reason": "Guest must be an object."})
                continue
            row = {**args, **raw}
            fields = _normalize_guest_fields(row)
            if not fields.get("name"):
                skipped.append({"reason": "name is required", "row": raw})
                continue
            match = next(
                (
                    guest for guest in existing
                    if str(guest.get("name") or "").strip().lower() == fields["name"].lower()
                    or (fields.get("contact") and guest.get("contact") == fields.get("contact"))
                    or (fields.get("email") and str(guest.get("email") or "").lower() == fields["email"].lower())
                ),
                None,
            )
            if match:
                changed = ctx.store.update_record("guests", ctx.user_id, match["id"], fields)
                if changed:
                    updated.append(changed)
                    existing = [changed if guest["id"] == match["id"] else guest for guest in existing]
                continue
            guest_fields = {
                **fields,
                "event_id": event_id,
                "plan_id": plan_id,
                "checkin_code": _new_checkin_code(),
                "checked_in": False,
                "invited": False,
            }
            guest_fields["checkin_url"] = f"/agent/guests/checkin/{guest_fields['checkin_code']}"
            guest = ctx.store.create_record("guests", ctx.user_id, guest_fields)
            created.append(guest)
            existing.append(guest)
        all_guests = ctx.store.list_records("guests", ctx.user_id, filters=existing_filters, limit=500)
        if event:
            names = [guest["name"] for guest in all_guests]
            ctx.store.update_event(ctx.user_id, event["id"], {"attendees": names})
        result: dict[str, Any] = {
            "ok": True,
            "event_id": event_id,
            "created": created,
            "updated": updated,
            "skipped": skipped,
            "guests": all_guests,
            "summary": guest_summary(all_guests),
            "message": f"Added {len(created)} guest(s)" + (f" and updated {len(updated)}." if updated else "."),
        }
        if len(created) + len(updated) == 1 and len(rows) == 1:
            result["guest"] = (created or updated)[0]
        return result
    if action in {"update", "rsvp"}:
        guest = _find_guest(ctx, args)
        if not guest:
            raise ValueError("Guest not found. Provide guest_id or name within the event.")
        fields = _normalize_guest_fields(args)
        if args.get("checked_in") is not None:
            fields["checked_in"] = parse_bool(args.get("checked_in"))
        updated = ctx.store.update_record("guests", ctx.user_id, guest["id"], fields)
        return {"ok": True, "guest": updated, "message": f"Updated {updated['name']} ({updated.get('status', 'pending')})."}
    if action in {"remove", "delete"}:
        guest = _find_guest(ctx, args)
        if not guest:
            raise ValueError("Guest not found.")
        ctx.store.delete_record("guests", ctx.user_id, guest["id"])
        return {"ok": True, "deleted": True, "guest_id": guest["id"], "name": guest.get("name"), "message": f"Removed {guest.get('name')} from the guest list."}
    if action in {"summary", "stats"}:
        filters = {"event_id": event_id} if event_id else None
        guests = ctx.store.list_records("guests", ctx.user_id, filters=filters, limit=1000)
        return {"ok": True, "summary": guest_summary(guests), "count": len(guests)}
    raise ValueError("action must be add, list, update, rsvp, remove or summary.")


def _find_guest(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any] | None:
    guest_id = args.get("guest_id")
    if guest_id:
        guest = ctx.store.get_record("guests", ctx.user_id, str(guest_id))
        if not guest:
            raise ValueError("Guest not found.")
        return guest
    code = args.get("checkin_code") or args.get("code")
    filters: dict[str, Any] = {}
    if args.get("event_id"):
        filters["event_id"] = args["event_id"]
    guests = ctx.store.list_records("guests", ctx.user_id, filters=filters or None, limit=1000)
    if code:
        for guest in guests:
            if guest.get("checkin_code") == code:
                return guest
    if args.get("name"):
        found = find_by_text(guests, str(args["name"]), fields=("name", "contact", "email", "phone"))
        if found:
            return found
        all_guests = ctx.store.list_records("guests", ctx.user_id, limit=1000)
        return find_by_text(all_guests, str(args["name"]), fields=("name", "contact", "email", "phone"))
    return None


def update_rsvp(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    guest = _find_guest(ctx, args)
    if not guest:
        raise ValueError("Guest not found. Provide guest_id or the guest's name.")
    status = str(args.get("status") or "accepted").strip().lower()
    if status not in GUEST_STATUSES:
        raise ValueError("status must be accepted, declined, pending, maybe or waitlist.")
    fields: dict[str, Any] = {"status": status, "rsvp_at": iso(ctx.now)}
    if args.get("plus_one") is not None:
        fields["plus_one"] = parse_bool(args["plus_one"]) if isinstance(args["plus_one"], (bool, str)) else max(0, as_int(args["plus_one"], 0) or 0)
    if args.get("notes"):
        fields["notes"] = str(args["notes"])
    if status == "accepted":
        fields["invited"] = True
    updated = ctx.store.update_record("guests", ctx.user_id, guest["id"], fields)
    summary_filters = {"event_id": guest.get("event_id")} if guest.get("event_id") else ({"plan_id": guest.get("plan_id")} if guest.get("plan_id") else None)
    guests = ctx.store.list_records("guests", ctx.user_id, filters=summary_filters, limit=1000)
    return {
        "ok": True,
        "guest": updated,
        "summary": guest_summary(guests),
        "message": f"RSVP for {updated['name']}: {status}" + ("." if status != "accepted" else f" — {1 + int(updated.get('plus_one') or 0)} seat(s) reserved."),
    }


def checkin_guest(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    guest = _find_guest(ctx, args)
    if not guest:
        raise ValueError("Guest not found. Scan the check-in code or provide guest_id/name.")
    if guest.get("status") == "declined":
        raise ValueError("This guest declined the invitation; update their RSVP before check-in.")
    event = ctx.store.get_event(ctx.user_id, str(guest.get("event_id"))) if guest.get("event_id") else None
    undo = parse_bool(args.get("undo"), False)
    if undo:
        updated = ctx.store.update_record(
            "guests", ctx.user_id, guest["id"],
            {"checked_in": False, "checkin_at": "", "checked_in_by": ""},
        )
    elif not guest.get("checked_in"):
        updated = ctx.store.update_record(
            "guests", ctx.user_id, guest["id"],
            {"checked_in": True, "checkin_at": iso(ctx.now), "checked_in_by": str(args.get("checked_in_by") or "agent")},
        )
    else:
        updated = guest
    guests = ctx.store.list_records("guests", ctx.user_id, filters={"event_id": guest.get("event_id")}, limit=1000)
    if undo:
        message = f"Undid check-in for {updated['name']}."
    else:
        message = f"{updated['name']} checked in" if not guest.get("checked_in") else f"{updated['name']} was already checked in."
    return {
        "ok": True,
        "guest": updated,
        "already_checked_in": bool(guest.get("checked_in")) and not undo,
        "summary": guest_summary(guests),
        "event": {"id": event.get("id"), "title": event.get("title")} if event else None,
        "message": message,
    }


def _event_invitation_details(ctx: ToolContext, event: dict[str, Any] | None, plan: dict[str, Any] | None) -> dict[str, Any]:
    event = event or {}
    plan = plan or {}
    start = event_start(event, ctx) if event else None
    occasion = plan.get("occasion") or event.get("title") or "Celebration"
    date_text = plan.get("date_display") or (human_date(start, ctx.timezone) if start else "Date to be confirmed")
    time_text = plan.get("time_display") or (start.strftime("%I:%M %p").lstrip("0") if start else "")
    venue = location_name(event.get("location")) or plan.get("venue") or "Venue to be confirmed"
    return {
        "occasion": occasion,
        "date": date_text,
        "time": time_text,
        "venue": venue,
        "host": ctx.host_name or "",
        "theme": plan.get("theme") or "",
        "dress_code": plan.get("dress_code") or "",
        "plan_id": plan.get("id"),
        "event_id": event.get("id"),
    }


def _qr_data_uri(payload: str) -> tuple[str | None, str | None]:
    try:
        import io
        import qrcode
        import qrcode.image.svg
    except Exception:
        return None, "Install optional 'qrcode' package to render QR images; check-in code and URL are still valid."
    try:
        image = qrcode.make(payload, image_factory=qrcode.image.svg.SvgPathImage)
        buffer = io.BytesIO()
        image.save(buffer)
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        return f"data:image/svg+xml;base64,{encoded}", None
    except Exception as exc:
        return None, f"Could not render QR image: {exc}"


def generate_guest_invitations(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    event, plan = event_plan_details(ctx, args)
    details = _event_invitation_details(ctx, event, plan)
    guest_ids = as_list(args.get("guest_ids")) if args.get("guest_ids") else []
    guest_names = as_list(args.get("guest_names")) if args.get("guest_names") else []
    guests = ctx.store.list_records("guests", ctx.user_id, filters={"event_id": details.get("event_id")} if details.get("event_id") else None, limit=1000)
    if guest_ids:
        guests = [guest for guest in guests if guest.get("id") in {str(item) for item in guest_ids}]
    elif guest_names:
        names = {str(item).strip().lower() for item in guest_names}
        guests = [guest for guest in guests if str(guest.get("name") or "").strip().lower() in names]
    elif not guests and event:
        guests = [
            {"id": None, "name": name, "checkin_code": _new_checkin_code(), "status": "pending"}
            for name in (event.get("attendees") or [])
            if str(name).strip()
        ]
    if not guests:
        raise ValueError("No guests found. Add guests to the event first or pass guest_names.")
    template = str(args.get("template") or "").strip()
    base_message = str(args.get("message") or "").strip()
    host = str(args.get("host") or details.get("host") or "")
    rsvp = str(args.get("rsvp") or "Please RSVP by replying to this invitation.")
    include_qr = parse_bool(args.get("include_qr"), True)
    invitations: list[dict[str, Any]] = []
    qr_warning = None
    for guest in guests:
        code = str(guest.get("checkin_code") or _new_checkin_code())
        if guest.get("id") and not guest.get("checkin_code"):
            guest = ctx.store.update_record("guests", ctx.user_id, guest["id"], {"checkin_code": code, "checkin_url": f"/agent/guests/checkin/{code}"}) or guest
        url = guest.get("checkin_url") or f"/agent/guests/checkin/{code}"
        message = base_message.replace("{name}", str(guest.get("name") or "Guest")).strip()
        if not message:
            message = f"Dear {guest.get('name') or 'Guest'}, you're invited to celebrate {details['occasion']} with us!"
        card = suggestions.generate_invitation(
            occasion=details["occasion"],
            date=details["date"],
            time=details["time"],
            venue=details["venue"],
            host=host,
            theme=details["theme"],
            dress_code=details["dress_code"],
            message=message,
            rsvp=rsvp,
            template=template,
        )
        html = card.get("html") or ""
        qr_data = None
        if include_qr:
            qr_data, qr_message = _qr_data_uri(url)
            if qr_message:
                qr_warning = qr_message
        invitation = {
            "guest_id": guest.get("id"),
            "guest_name": guest.get("name"),
            "email": guest.get("email"),
            "checkin_code": code,
            "checkin_url": url,
            "qr_data_uri": qr_data,
            "text": card.get("text"),
            "html": html,
            "template": card.get("template"),
            "message": message,
        }
        invitations.append(invitation)
    return {
        "ok": True,
        "event_id": details.get("event_id"),
        "plan_id": details.get("plan_id"),
        "count": len(invitations),
        "invitations": invitations,
        "warnings": [qr_warning] if qr_warning else [],
        "note": "Each invitation is personalised and carries the guest's check-in code. QR images are added when the optional qrcode package is installed.",
    }


def send_invitations(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    event, plan = event_plan_details(ctx, args)
    details = _event_invitation_details(ctx, event, plan)
    channel = str(args.get("channel") or "email").strip().lower()
    guest_ids = as_list(args.get("guest_ids")) if args.get("guest_ids") else []
    guests = ctx.store.list_records("guests", ctx.user_id, filters={"event_id": details.get("event_id")} if details.get("event_id") else None, limit=1000)
    if guest_ids:
        guests = [guest for guest in guests if guest.get("id") in {str(item) for item in guest_ids}]
    if channel == "email":
        guests = [guest for guest in guests if guest.get("email")]
    if not guests:
        raise ValueError("No guests with a contact for that channel. Add email addresses to guests first.")
    confirm = parse_bool(args.get("confirm"), False)
    subject = str(args.get("subject") or f"You're invited: {details['occasion']}")
    base_message = str(args.get("message") or "")
    previews = []
    for guest in guests:
        message = base_message.replace("{name}", str(guest.get("name") or "Guest")).strip() or (
            f"Dear {guest.get('name') or 'Guest'}, you're invited to {details['occasion']} on {details['date']} at {details['time']}. Venue: {details['venue']}."
        )
        invitation = suggestions.generate_invitation(
            occasion=details["occasion"], date=details["date"], time=details["time"], venue=details["venue"],
            host=args.get("host") or details.get("host") or "", theme=details["theme"], dress_code=details["dress_code"],
            message=message, rsvp=str(args.get("rsvp") or "Please RSVP."), template=str(args.get("template") or ""),
        )
        previews.append({"guest": guest, "subject": subject, "text": invitation.get("text"), "html": invitation.get("html"), "email": guest.get("email")})
    if not confirm:
        return {
            "ok": True,
            "needs_confirmation": True,
            "channel": channel,
            "count": len(previews),
            "preview": [{"guest_name": item["guest"].get("name"), "email": item["email"], "subject": item["subject"], "text": item["text"]} for item in previews],
            "message": f"Ready to send {len(previews)} invitation(s) via {channel}. Confirm with confirm=true to send.",
        }
    if channel != "email":
        return {
            "ok": True,
            "channel": channel,
            "count": len(previews),
            "results": [{"guest": item["guest"].get("name"), "status": "not_supported", "reason": "Only email delivery is implemented; in-app messages are available through reminders."} for item in previews],
            "note": "Use channel=email with SES configured, or render the invitation in-app.",
        }
    from .aws_services import send_email

    results = []
    for item in previews:
        outcome = send_email(item["email"], item["subject"], item["text"], html=item["html"])
        status = "sent" if outcome.get("sent") else ("not_configured" if outcome.get("configured") is False else "failed")
        update = {"invitation_sent_at": iso(ctx.now) if status == "sent" else None, "delivery_status": status}
        if item["guest"].get("id"):
            ctx.store.update_record("guests", ctx.user_id, item["guest"]["id"], update)
        results.append({
            "guest_id": item["guest"].get("id"), "guest_name": item["guest"].get("name"), "email": item["email"],
            "status": status, "provider": outcome.get("provider"), "message_id": outcome.get("message_id"), "error": outcome.get("error"),
        })
    sent = sum(1 for item in results if item["status"] == "sent")
    return {
        "ok": True,
        "channel": "email",
        "count": len(results),
        "sent": sent,
        "results": results,
        "note": "Email delivery uses Amazon SES when AGENT_SES_SENDER and AWS credentials are configured; otherwise messages remain unsent.",
    }


# ----------------------------------------------------------------------------- tasks
TASK_PHASES = {"before", "during", "after", "day_of"}
TASK_STATUSES = {"todo", "in_progress", "done", "blocked"}


def manage_tasks(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or ("list" if args.get("list") else "add")).strip().lower()
    event, plan = event_plan_details(ctx, args) if (args.get("event_id") or args.get("plan_id")) else (None, None)
    event_id = (event or {}).get("id") or args.get("event_id")
    plan_id = (plan or {}).get("id") or args.get("plan_id")
    filters = None
    if event_id:
        filters = {"event_id": event_id}
    elif plan_id:
        filters = {"plan_id": plan_id}
    if action in {"list", "show"}:
        tasks = ctx.store.list_records("tasks", ctx.user_id, filters=filters, limit=500, sort_key="due")
        if args.get("phase"):
            tasks = [task for task in tasks if task.get("phase") == args["phase"]]
        if args.get("status"):
            tasks = [task for task in tasks if task.get("status") == args["status"]]
        return {"ok": True, "tasks": tasks, "count": len(tasks), "summary": _task_summary(tasks)}
    if action in {"summary", "stats"}:
        tasks = ctx.store.list_records("tasks", ctx.user_id, filters=filters, limit=500)
        return {"ok": True, "summary": _task_summary(tasks), "count": len(tasks)}
    if action == "seed":
        if not plan:
            raise ValueError("plan_id is required to seed tasks from a plan.")
        existing = ctx.store.list_records("tasks", ctx.user_id, filters={"plan_id": plan_id}, limit=500)
        existing_titles = {str(task.get("title") or "").lower() for task in existing}
        seeds: list[dict[str, Any]] = []
        for label in plan.get("checklist") or []:
            title = label.get("task") if isinstance(label, dict) else str(label)
            if title and title.lower() not in existing_titles:
                seeds.append({"title": title, "phase": "before", "priority": "medium"})
        for block in plan.get("timeline") or []:
            when = str(block.get("when") or "before")
            phase = "during" if "day of" in when.lower() or "during" in when.lower() else ("after" if "after" in when.lower() else "before")
            for title in block.get("items") or []:
                if str(title).lower() not in existing_titles and not any(str(seed["title"]).lower() == str(title).lower() for seed in seeds):
                    seeds.append({"title": str(title), "phase": phase, "priority": "medium", "due_hint": when})
        created = [ctx.store.create_record("tasks", ctx.user_id, {"event_id": event_id, "plan_id": plan_id, "status": "todo", "assignee": "", "notes": "", **seed}) for seed in seeds]
        all_tasks = ctx.store.list_records("tasks", ctx.user_id, filters={"plan_id": plan_id}, limit=500)
        return {"ok": True, "created": created, "tasks": all_tasks, "summary": _task_summary(all_tasks), "message": f"Added {len(created)} tasks from the plan."}
    if action in {"add", "add_task"}:
        require(args, "title")
        if not event_id and not plan_id:
            raise ValueError("Provide event_id or plan_id so the task belongs to an event.")
        fields = {
            "event_id": event_id,
            "plan_id": plan_id,
            "title": str(args["title"]).strip(),
            "phase": str(args.get("phase") or "before").strip().lower(),
            "assignee": str(args.get("assignee") or "").strip(),
            "due": args.get("due") or args.get("due_date"),
            "priority": str(args.get("priority") or "medium").strip().lower(),
            "status": str(args.get("status") or "todo").strip().lower(),
            "notes": str(args.get("notes") or ""),
        }
        if fields["phase"] not in TASK_PHASES:
            fields["phase"] = "before"
        if fields["status"] not in TASK_STATUSES:
            fields["status"] = "todo"
        if fields.get("due"):
            parsed_due = parse_datetime(fields["due"], ctx.timezone, now=ctx.now)
            if parsed_due:
                fields["due"] = iso(parsed_due)
        task = ctx.store.create_record("tasks", ctx.user_id, fields)
        return {"ok": True, "task": task, "message": f"Task added: {task['title']} ({task['phase']})."}
    if action in {"update", "complete", "done", "status"}:
        task = _find_task(ctx, args, filters)
        if not task:
            raise ValueError("Task not found. Provide task_id or title.")
        fields: dict[str, Any] = {}
        for key in ("title", "phase", "assignee", "due", "priority", "notes", "status"):
            if args.get(key) not in (None, ""):
                fields[key] = str(args[key])
        if action in {"complete", "done"}:
            fields["status"] = "done"
            fields["completed_at"] = iso(ctx.now)
        elif fields.get("status") in TASK_STATUSES and fields["status"] == "done":
            fields["completed_at"] = iso(ctx.now)
        if fields.get("phase") and fields["phase"] not in TASK_PHASES:
            fields["phase"] = "before"
        if args.get("due") or args.get("due_date"):
            parsed_due = parse_datetime(args["due"] or args.get("due_date"), ctx.timezone, now=ctx.now)
            if parsed_due:
                fields["due"] = iso(parsed_due)
        updated = ctx.store.update_record("tasks", ctx.user_id, task["id"], fields)
        return {"ok": True, "task": updated, "message": f"Task updated: {updated['title']} ({updated.get('status')})."}
    if action in {"delete", "remove"}:
        task = _find_task(ctx, args, filters)
        if not task:
            raise ValueError("Task not found.")
        if not parse_bool(args.get("confirm"), False):
            return {"ok": True, "needs_confirmation": True, "task": task, "message": f"Confirm deleting task '{task['title']}' by calling again with confirm=true."}
        ctx.store.delete_record("tasks", ctx.user_id, task["id"])
        return {"ok": True, "deleted": True, "task_id": task["id"], "message": f"Deleted task '{task['title']}'."}
    raise ValueError("action must be add, list, summary, seed, update, complete or delete.")


def _find_task(ctx: ToolContext, args: dict[str, Any], filters: dict[str, Any] | None) -> dict[str, Any] | None:
    if args.get("task_id"):
        task = ctx.store.get_record("tasks", ctx.user_id, str(args["task_id"]))
        if not task:
            raise ValueError("Task not found.")
        return task
    tasks = ctx.store.list_records("tasks", ctx.user_id, filters=filters, limit=500)
    return find_by_text(tasks, str(args.get("title") or args.get("query") or ""), fields=("title", "notes", "assignee"))


def _task_summary(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    now = iso(datetime.now().astimezone())
    done = sum(1 for task in tasks if task.get("status") == "done")
    overdue = sum(1 for task in tasks if task.get("status") != "done" and task.get("due") and str(task["due"]) < now)
    by_phase: dict[str, int] = {}
    for task in tasks:
        phase = str(task.get("phase") or "before")
        by_phase[phase] = by_phase.get(phase, 0) + 1
    return {"total": len(tasks), "done": done, "pending": len(tasks) - done, "overdue": overdue, "by_phase": by_phase, "progress_percent": round(100 * done / len(tasks)) if tasks else 0}


# ----------------------------------------------------------------------- venue compare
def compare_venues(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    plan = None
    if args.get("plan_id"):
        plan = ctx.store.get_plan(ctx.user_id, str(args["plan_id"]))
        if not plan:
            raise ValueError("Plan not found.")
    headcount = as_int(args.get("headcount")) or as_int((plan or {}).get("headcount"), 20) or 20
    budget = as_int(args.get("budget")) or as_int((plan or {}).get("budget"))
    occasion = str(args.get("occasion") or (plan or {}).get("occasion") or "")
    city = str(args.get("city") or (plan or {}).get("city") or "")
    origin = str(args.get("origin") or "").strip()
    indoor_raw = args.get("indoor")
    indoor = parse_bool(indoor_raw) if indoor_raw is not None else None
    online = parse_bool(args.get("online")) if args.get("online") is not None else None
    candidates_raw = args.get("candidates") if isinstance(args.get("candidates"), list) else []
    suggested = suggestions.suggest_venues(city=city, headcount=headcount, budget=budget, occasion=occasion, indoor=indoor, online=online).get("options") or []
    known = {item["name"].lower(): item for item in suggestions.VENUES}
    candidates: list[dict[str, Any]] = []
    for option in suggested:
        candidates.append({
            "name": option["name"], "kind": option["kind"], "vibe": option.get("vibe", ""),
            "estimated_cost": option.get("estimated_cost"), "min_people": known.get(option["name"].lower(), {}).get("min_people"),
            "max_people": known.get(option["name"].lower(), {}).get("max_people"),
            "matches_occasion": option.get("matches_occasion", False), "tips": option.get("tips", ""),
        })
    for raw in candidates_raw:
        if isinstance(raw, str):
            raw = {"name": raw}
        if not isinstance(raw, dict) or not raw.get("name"):
            continue
        name = str(raw["name"]).strip()
        base = known.get(name.lower())
        if base:
            candidates.append({
                "name": base["name"], "kind": base["kind"], "vibe": base.get("vibe", ""),
                "estimated_cost": int(base.get("cost_per_head", 0) * headcount),
                "facilities": list(raw.get("facilities") or []), "min_people": base.get("min_people"),
                "max_people": base.get("max_people"), "matches_occasion": suggestions._occasions_match(base.get("occasions", []), occasion),
                "tips": base.get("tips", ""), "custom": True,
            })
        else:
            cost_per_head = as_float(raw.get("cost_per_head")) or as_float(raw.get("estimated_cost"))
            estimated = int(cost_per_head * headcount) if raw.get("cost_per_head") else int(cost_per_head or 0)
            candidates.append({
                "name": name, "kind": str(raw.get("kind") or "venue"), "vibe": str(raw.get("vibe") or "custom venue"),
                "estimated_cost": estimated, "facilities": list(raw.get("facilities") or []),
                "min_people": raw.get("min_people"), "max_people": raw.get("max_people"),
                "matches_occasion": True, "tips": str(raw.get("tips") or "Confirm capacity, inclusions and cancellation terms."), "custom": True,
            })
    if not candidates:
        raise ValueError("No venues to compare. Provide candidates or relax filters.")
    ranked = []
    for item in candidates[:12]:
        capacities = _facilities(item.get("kind", "venue"))
        if item.get("facilities"):
            capacities = list(dict.fromkeys(capacities + list(item["facilities"])))
        cost = int(item.get("estimated_cost") or 0)
        max_people = item.get("max_people")
        min_people = item.get("min_people")
        capacity_ok = (not max_people or headcount <= max_people) and (not min_people or headcount >= min_people)
        score = 0
        reasons: list[str] = []
        if capacity_ok:
            score += 25
            reasons.append(f"fits {headcount} guests")
        elif max_people and headcount > max_people:
            score += 5
            reasons.append(f"tight for {headcount} (max {max_people})")
        if budget:
            if cost == 0:
                score += 20
                reasons.append("no venue hire estimate")
            elif cost <= budget * 0.45:
                score += 30
                reasons.append("comfortably within budget")
            elif cost <= budget * 0.60:
                score += 20
                reasons.append("within budget if other costs are trimmed")
            else:
                score += 5
                reasons.append("likely over budget for venue alone")
        else:
            score += 15
        if item.get("matches_occasion"):
            score += 15
            reasons.append("matches the occasion")
        travel_minutes = None
        if origin:
            leg = estimate_travel(origin, item["name"], mode=str(args.get("mode") or "cab"), tz_name=ctx.timezone, osrm_base_url=ctx.osrm_base_url, now=ctx.now)
            travel_minutes = leg.get("travel_minutes")
            if travel_minutes is not None:
                if travel_minutes <= 20:
                    score += 15
                    reasons.append("short trip from origin")
                elif travel_minutes <= 40:
                    score += 8
                else:
                    score += 2
                    reasons.append("longer travel time")
        score += min(10, len(capacities))
        ranked.append({
            **item,
            "facilities": capacities,
            "capacity_ok": capacity_ok,
            "estimated_cost": cost,
            "estimated_cost_label": money(cost, ctx.currency),
            "per_head_label": money(cost / max(1, headcount), ctx.currency) if cost else "—",
            "travel_minutes_from_origin": travel_minutes,
            "score": score,
            "reasons": reasons,
            "tradeoffs": [tip for tip in [item.get("tips")] if tip],
        })
    ranked.sort(key=lambda item: (-item["score"], item["estimated_cost"]))
    winner = ranked[0]
    return {
        "ok": True,
        "headcount": headcount,
        "budget": budget,
        "occasion": occasion,
        "city": city,
        "ranked": ranked,
        "recommendation": winner,
        "note": "Scores are based on estimated costs, capacity fit, occasion match, amenities and travel time—not live quotes or availability.",
    }


# ------------------------------------------------------------------------- food plan
FOOD_RULES: list[tuple[tuple[str, ...], float, str, str, float]] = [
    (("rice", "biryani", "pulao", "pulav", "fried rice"), 120, "g", "Rice / biryani", 90),
    (("roti", "chapati", "naan", "kulcha", "paratha", "poori", "puri"), 3, "pcs", "Breads", 15),
    (("dal", "daal", "sambar", "rasam"), 70, "g", "Dal / sambar", 70),
    (("paneer",), 120, "g", "Paneer", 320),
    (("chicken", "mutton", "fish", "prawn", "kebab", "kabab", "tikka"), 150, "g", "Non-veg main", 420),
    (("sabzi", "sabji", "curry", "thoran", "avial", "vegetable", "veg"), 150, "g", "Vegetable main", 80),
    (("sweet", "mithai", "laddoo", "laddu", "halwa", "kheer", "payasam", "gulab", "cake", "dessert", "modak", "gujiya"), 60, "g", "Sweets / dessert", 350),
    (("snack", "samosa", "pakora", "chaat", "starter", "namkeen", "chips"), 100, "g", "Snacks / starters", 200),
    (("water", "drink", "juice", "soda", "thandai", "shake"), 500, "ml", "Beverages", 40),
]


def plan_food(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    headcount = as_int(args.get("headcount"))
    if not headcount or headcount < 1:
        plan = ctx.store.get_plan(ctx.user_id, str(args["plan_id"])) if args.get("plan_id") else None
        headcount = as_int((plan or {}).get("headcount"), 20) or 20
    headcount = max(1, min(5000, headcount))
    budget = as_int(args.get("budget"))
    cuisine = str(args.get("cuisine") or "").strip()
    dietary = str(args.get("dietary") or "").strip()
    occasion = str(args.get("occasion") or "").strip()
    meal_type = str(args.get("meal_type") or "dinner").strip().lower()
    catering_mode = str(args.get("catering_mode") or "mixed").strip().lower()
    if catering_mode not in {"homemade", "catering", "mixed", "restaurant"}:
        catering_mode = "mixed"
    suggested = suggestions.suggest_food(headcount=headcount, budget=budget, cuisine=cuisine, dietary=dietary, occasion=occasion)
    option = (suggested.get("options") or [{}])[0]
    menu_items = [str(item) for item in (args.get("menu") or option.get("menu") or []) if str(item).strip()]
    if not menu_items:
        menu_items = ["Welcome drink", "Seasonal starter", "Main course", "Rice or breads", "Dessert"]
    courses = {"starters": [], "mains": [], "sides": [], "desserts": [], "beverages": []}
    for item in menu_items:
        lower = item.lower()
        if any(word in lower for word in ("drink", "juice", "water", "soda", "thandai", "shake", "tea", "coffee")):
            courses["beverages"].append(item)
        elif any(word in lower for word in ("sweet", "dessert", "cake", "halwa", "kheer", "laddoo", "laddu", "modak", "gujiya", "rasmalai", "gulab", "payasam")):
            courses["desserts"].append(item)
        elif any(word in lower for word in ("starter", "snack", "samosa", "pakora", "chaat", "tikka", "kebab", "kabab", "welcome")):
            courses["starters"].append(item)
        elif any(word in lower for word in ("rice", "roti", "naan", "bread", "pulao", "biryani", "dal", "daal")):
            courses["sides"].append(item)
        else:
            courses["mains"].append(item)
    grocery: list[dict[str, Any]] = []
    total_cost = 0
    for item in menu_items:
        lower = item.lower()
        rule = next((rule for rule in FOOD_RULES if any(keyword in lower for keyword in rule[0])), None)
        if rule:
            per_person, unit, category, pack_price = rule[1], rule[2], rule[3], rule[4]
            total_qty = per_person * headcount
            if unit == "pcs":
                display = f"{int(total_qty)} pcs"
            elif total_qty >= 1000:
                display = f"{total_qty / 1000:.1f} kg" if unit == "g" else f"{total_qty / 1000:.1f} L"
            else:
                display = f"{int(total_qty)} {unit}"
            estimated = round(total_qty * (pack_price / (1000 if unit in {"g", "ml"} else 1)))
        else:
            display = f"{headcount} servings"
            category = "Other"
            estimated = round(headcount * 60)
        total_cost += estimated
        grocery.append({"item": item, "category": category, "per_person": f"{per_person} {unit}" if rule else "1 serving", "total_quantity": display, "estimated_cost": estimated, "estimated_cost_label": money(estimated, ctx.currency)})
    suggested_total = int(option.get("total_estimate") or total_cost)
    estimated_total = suggested_total or total_cost
    if catering_mode == "homemade":
        estimated_total = int(estimated_total * 0.78)
    elif catering_mode == "restaurant":
        estimated_total = int(estimated_total * 1.15)
    dietary_lower = dietary.lower()
    allergens: list[str] = []
    for keyword, allergen in (("paneer", "dairy"), ("milk", "dairy"), ("ghee", "dairy"), ("cake", "gluten, dairy, egg"), ("roti", "gluten"), ("naan", "gluten"), ("bread", "gluten"), ("peanut", "peanuts"), ("dry fruit", "tree nuts"), ("fish", "fish"), ("prawn", "shellfish"), ("egg", "egg")):
        if keyword in " ".join(menu_items).lower() and allergen not in allergens:
            allergens.append(allergen)
    extra_allergies = as_list(args.get("allergies"))
    prep_schedule = [
        {"when": "2 days before", "tasks": ["Finalise final headcount", "Buy dry groceries and non-perishables", "Confirm catering/kitchen help"]},
        {"when": "1 day before", "tasks": ["Prep masalas, marinades and desserts", "Wash and chop vegetables", "Chill beverages"]},
        {"when": "4-6 hours before", "tasks": ["Start slow dishes and rice", "Set serving dishes and labels for veg/Jain/allergens"]},
        {"when": "1 hour before", "tasks": ["Fry hot starters", "Warm breads and mains", "Set dessert and beverage station"]},
    ]
    labels = ["Vegetarian", "Non-vegetarian", "Jain where possible", "Contains dairy", "Contains nuts"]
    return {
        "ok": True,
        "headcount": headcount,
        "meal_type": meal_type,
        "cuisine": cuisine or option.get("name") or "Mixed",
        "dietary": dietary,
        "catering_mode": catering_mode,
        "menu": {"items": menu_items, "courses": courses},
        "quantities": grocery,
        "grocery_list": grocery,
        "allergens": allergens,
        "extra_allergies": extra_allergies,
        "prep_schedule": prep_schedule,
        "label_plan": labels,
        "estimated_cost": estimated_total,
        "estimated_cost_label": money(estimated_total, ctx.currency),
        "estimated_per_head": round(estimated_total / headcount),
        "estimated_per_head_label": money(estimated_total / headcount, ctx.currency),
        "suggested_option": option,
        "note": "Quantities are planning estimates; adjust for appetite, leftovers and vendor minimums. Keep clearly labelled veg/Jain and allergen cards.",
    }


# ----------------------------------------------------------------- entertainment/theme
def plan_entertainment(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    occasion = str(args.get("occasion") or "celebration")
    audience = str(args.get("audience") or "friends and family")
    venue = str(args.get("venue") or "")
    headcount = max(1, as_int(args.get("headcount") or args.get("guests"), 20) or 20)
    theme = str(args.get("theme") or "")
    duration = max(30, min(480, as_int(args.get("duration_minutes"), 180) or 180))
    kids = max(0, as_int(args.get("kids_count"), 0) or 0)
    lower_aud = audience.lower()
    if kids == 0 and any(word in lower_aud for word in ("kid", "child")):
        kids = max(1, headcount // 3)
    games_result = suggestions.suggest_games(occasion=occasion, audience=audience, venue=venue, headcount=headcount)
    games = games_result.get("options") or []
    kids_games = [game for game in games if "kids" in game.get("for", [])][:3]
    adult_games = [game for game in games if "kids" not in game.get("for", [])][:4]
    if kids and not kids_games:
        kids_games = [
            {"name": "Musical chairs or freeze dance", "minutes": 15, "group": "all ages", "desc": "Simple music game with small prizes.", "for": ["kids", "family"], "venue": "indoor"},
            {"name": "Craft or sticker station", "minutes": 20, "group": "kids", "desc": "Low-mess craft table with helpers.", "for": ["kids"], "venue": "indoor"},
        ]
    theme_name = theme or ((suggestions.suggest_themes(occasion=occasion, audience=audience).get("options") or [{}])[0].get("name") or "Classic")
    music_blocks = [
        {"slot": "Arrival", "duration_minutes": max(15, duration // 6), "style": "Warm instrumental / acoustic covers"},
        {"slot": "Snacks and mingling", "duration_minutes": max(20, duration // 4), "style": "Upbeat Bollywood or pop throwbacks"},
        {"slot": "Games and activities", "duration_minutes": max(20, duration // 4), "style": "High-energy dance tracks and game cues"},
        {"slot": "Cake / main moment", "duration_minutes": max(10, duration // 10), "style": "Celebration anthem and favourite song"},
        {"slot": "Dinner and wind-down", "duration_minutes": max(20, duration // 5), "style": "Lounge, lo-fi or soft retro"},
    ]
    playlist = [
        "Soft instrumental or acoustic opener",
        "Upbeat family-friendly Bollywood / pop",
        "Nostalgia dance block",
        "Game-time cues and drumroll",
        "Cake-cutting anthem",
        "Dinner lounge set",
        "Last-dance favourite",
    ]
    if theme.lower().startswith("winter"):
        playlist[:2] = ["Christmas classics and carols", "Acoustic holiday covers"]
    elif "desi" in theme.lower() or any(word in occasion.lower() for word in ("diwali", "navratri", "holi", "festival")):
        playlist[:3] = ["Dhol or festive instrumental", "Garba / festive folk", "Bollywood festive dance"]
    schedule = []
    cursor = 0
    for block in music_blocks:
        block_end = min(duration, cursor + block["duration_minutes"])
        schedule.append({"from_minute": cursor, "to_minute": block_end, "slot": block["slot"], "music": block["style"]})
        cursor = block_end
    photo_ideas = ["Welcome sign + theme backdrop", "Candid group photo before cake", "Polaroid or QR photo wall", "Kids' activity corner action shot", "Short 10-second group video"]
    if "outdoor" in venue.lower() or "garden" in venue.lower():
        photo_ideas.insert(1, "Golden-hour outdoor group photo")
    budget = as_int(args.get("budget"))
    entertainment_budget = int(budget * 0.12) if budget else int(headcount * 100)
    return {
        "ok": True,
        "occasion": occasion,
        "theme": theme_name,
        "audience": audience,
        "headcount": headcount,
        "kids_count": kids,
        "games": {"for_adults": adult_games, "for_kids": kids_games, "icebreaker": games_result.get("icebreaker")},
        "playlist": playlist,
        "music_blocks": music_blocks,
        "schedule": schedule,
        "photo_ideas": photo_ideas,
        "props_and_rentals": ["Speaker and charged mic", "Game prizes", "Photo backdrop", "Extension board", "Name tags or team colours"],
        "estimated_budget": entertainment_budget,
        "estimated_budget_label": money(entertainment_budget, ctx.currency),
        "note": "Keep games short, assign one host per game and test music/AV at the venue beforehand.",
    }


def plan_theme(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    occasion = str(args.get("occasion") or "celebration")
    requested = str(args.get("theme") or "").strip()
    audience = str(args.get("audience") or "")
    venue = str(args.get("venue") or "")
    budget = as_int(args.get("budget"))
    result = suggestions.suggest_themes(occasion=occasion, audience=audience, budget=budget)
    options = result.get("options") or []
    chosen = next((item for item in options if requested.lower() == str(item.get("name") or "").lower()), None) if requested else None
    if chosen is None and requested:
        chosen = {
            "name": requested,
            "vibe": "custom concept",
            "palette": ["#2B2D42", "#EF233C", "#EDF2F4", "#D90429"],
            "decor": f"Build the {requested} theme around a focal backdrop, repeated colours, warm lighting and simple table styling.",
            "dress_code": f"Smart casual or festive outfits that complement {requested}.",
            "music": "Upbeat party playlist with a relaxed dinner set.",
        }
    chosen = chosen or (options[0] if options else {"name": "Classic", "palette": ["#FFFFFF", "#333333"], "decor": "Simple lights and flowers.", "dress_code": "Smart casual", "music": "Easy playlist"})
    palette = chosen.get("palette") or ["#FFFFFF", "#333333"]
    decor = chosen.get("decor") or "Simple lights and flowers."
    budget_decor = int(budget * 0.14) if budget else 2500
    return {
        "ok": True,
        "occasion": occasion,
        "theme": chosen.get("name"),
        "vibe": chosen.get("vibe"),
        "palette": palette,
        "decor": decor,
        "lighting": ["Warm fairy lights or festoons", "Two warm spotlights on the cake/backdrop", "Candles or LED candles on tables", "Avoid harsh white tube light during the main moment"],
        "diy_ideas": ["Paper lanterns or tassel garlands", "Hand-painted welcome sign", "Photo backdrop with streamers and fairy lights", "Mason-jar or mason-cup centrepieces", "Custom name banner"],
        "dress_code": chosen.get("dress_code") or "Smart casual",
        "music": chosen.get("music") or "Upbeat party playlist",
        "photo_corner": "Use a clean wall or drape, one focal light and a prop basket; place the sign at chest height.",
        "shopping_list": ["Fairy lights or festoons", "Backdrop cloth or paper", "Balloons or flowers", "Candles / LED candles", "Table linen and name cards", "Tape, pins and spare batteries"],
        "estimated_decor_budget": budget_decor,
        "estimated_decor_budget_label": money(budget_decor, ctx.currency),
        "alternatives": [{"name": item.get("name"), "vibe": item.get("vibe"), "palette": item.get("palette")} for item in options[:3]],
        "note": "Costs are planning estimates. Reuse household lights and fabric to stretch the decor budget.",
    }


# ------------------------------------------------------------------------------ gifts
GIFT_STATUSES = {"idea", "planned", "purchased", "wrapped", "distributed", "returned"}
GIFT_CATEGORIES = {"kids", "teen", "adult", "parents", "colleagues", "friends", "family", "couple", "other"}


def recommend_gifts(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    occasion = str(args.get("occasion") or "celebration")
    recipient = str(args.get("recipient_name") or args.get("recipient") or "the recipient")
    age = as_int(args.get("age"))
    interests = [str(item).strip().lower() for item in as_list(args.get("interests"))]
    relationship = str(args.get("relationship") or "").strip().lower()
    recipient_lower = recipient.lower()
    if not relationship:
        if recipient_lower in {"mom", "mother", "mum", "mummy", "dad", "father", "papa", "parents"}:
            relationship = "parent"
        elif recipient_lower in {"wife", "husband", "partner", "girlfriend", "boyfriend"}:
            relationship = "partner"
        elif recipient_lower in {"friend", "bestie"}:
            relationship = "friend"
        elif recipient_lower in {"colleague", "boss", "manager"}:
            relationship = "colleague"
    budget = as_int(args.get("budget"))
    headcount = max(1, as_int(args.get("headcount"), 1) or 1)
    is_return = parse_bool(args.get("is_return_gift"), False)
    audience = str(args.get("audience") or relationship or "")
    per_gift = budget // headcount if budget and headcount > 1 else budget
    base = suggestions.suggest_gifts(occasion=occasion, headcount=headcount, budget=budget, audience=audience)
    pool: list[dict[str, Any]] = []
    tag = ""
    if age is not None and age <= 12:
        tag = "kids"
    elif age is not None and age <= 19:
        tag = "teen"
    elif any(word in relationship for word in ("parent", "mother", "father", "mom", "dad")):
        tag = "parents"
    elif any(word in relationship for word in ("colleague", "office", "team", "boss")):
        tag = "colleagues"
    elif any(word in relationship for word in ("partner", "wife", "husband", "girlfriend", "boyfriend", "spouse")):
        tag = "couple"
    elif "friend" in relationship:
        tag = "friends"
    elif "family" in relationship or "relative" in relationship:
        tag = "family"
    else:
        tag = "adult"
    catalog = {
        "kids": [("STEM building kit", 400, 900), ("Personalised storybook", 350, 700), ("Art and craft hamper", 300, 800), ("Board game for kids", 450, 1000), ("Light-up water bottle", 250, 600)],
        "teen": [("Wireless earbuds", 900, 2500), ("Polaroid or instant camera", 1500, 4000), ("Personalised journal", 350, 900), ("Skincare or grooming kit", 500, 1500), ("Desk organiser with lamp", 700, 1800)],
        "adult": [("Scented candle set", 400, 1200), ("Gourmet snack hamper", 600, 1800), ("Personalised mug and coaster", 350, 800), ("Indoor plant with pot", 400, 1200), ("Board game or puzzle", 500, 1500)],
        "parents": [("Photo frame with family picture", 500, 1200), ("Comfortable shawl or bedsheet", 700, 2000), ("Dry fruits and sweets hamper", 800, 2500), ("Health-check or spa voucher", 1500, 5000), ("Personalised calendar", 350, 800)],
        "colleagues": [("Desk plant or succulent", 300, 800), ("Coffee or tea hamper", 500, 1500), ("Notebook and pen set", 300, 900), ("Personalised desk nameplate", 500, 1200), ("Sweets or chocolate box", 300, 800)],
        "friends": [("Personalised photo collage", 400, 1000), ("Scented candle or diffuser", 500, 1500), ("Gourmet chocolate box", 400, 1000), ("Experience voucher", 1000, 3000), ("Funny custom mug", 300, 600)],
        "family": [("Sweets and dry fruit hamper", 700, 2000), ("Personalised family photo frame", 500, 1500), ("Traditional decor piece", 600, 1800), ("Dinner voucher", 1000, 3000), ("Board game for game night", 500, 1500)],
        "couple": [("Personalised couple frame", 600, 1500), ("Date-night dinner voucher", 1500, 4000), ("Scented candle and decor set", 700, 2000), ("Custom star map", 700, 1800), ("Weekend getaway voucher", 3000, 8000)],
        "other": [("Personalised hamper", 500, 1800), ("Scented candle", 400, 1000), ("Gourmet snacks", 500, 1200), ("Notebook and pen set", 300, 800)],
    }
    interest_catalog = {
        "cook": [("Personalised apron and spice set", 600, 1800), ("Cookbook and gourmet spice hamper", 500, 1500), ("Stoneware serving bowl set", 800, 2200)],
        "cooking": [("Personalised apron and spice set", 600, 1800), ("Cookbook and gourmet spice hamper", 500, 1500), ("Stoneware serving bowl set", 800, 2200)],
        "kitchen": [("Personalised apron and spice set", 600, 1800), ("Cookbook and gourmet spice hamper", 500, 1500), ("Stoneware serving bowl set", 800, 2200)],
        "book": [("Personalised bookmarks and reading light", 300, 900), ("Bookshop gift card", 500, 2000), ("Hardcover edition from their wishlist", 500, 1500)],
        "read": [("Personalised bookmarks and reading light", 300, 900), ("Bookshop gift card", 500, 2000), ("Hardcover edition from their wishlist", 500, 1500)],
        "travel": [("Travel organiser and passport cover", 500, 1500), ("Packable duffel or packing cubes", 700, 2000), ("Personalised scratch map", 500, 1500)],
        "fitness": [("Insulated gym bottle and towel set", 500, 1500), ("Fitness tracker band", 1500, 4000), ("Resistance band and yoga mat set", 700, 2000)],
        "coffee": [("Coffee brewing kit and mug", 700, 2200), ("Gourmet coffee sampler", 500, 1500), ("Personalised travel tumbler", 500, 1400)],
        "tea": [("Tea sampler and infuser set", 500, 1500), ("Personalised ceramic mug and tray", 400, 1200), ("Gourmet tea hamper", 700, 2000)],
        "garden": [("Indoor plant with personalised pot", 500, 1500), ("Gardening tool kit", 600, 1800), ("Succulent trio", 450, 1200)],
        "music": [("Bluetooth speaker", 1200, 3500), ("Personalised playlist card and earbuds", 800, 2500), ("Vinyl-style photo frame", 500, 1400)],
        "art": [("Art supplies or sketch kit", 600, 1800), ("Personalised illustrated portrait", 800, 2500), ("Museum gift shop voucher", 500, 2000)],
        "tech": [("Smart desk lamp with charger", 800, 2500), ("Cable organiser and power bank", 700, 2200), ("Wireless charging stand", 900, 2500)],
        "fashion": [("Personalised jewellery or accessory box", 500, 1800), ("Stylish scarf or stole", 700, 2000), ("Fashion gift card", 1000, 3000)],
    }
    for interest in interests:
        for word, items in interest_catalog.items():
            if word in interest or interest in word:
                for name, low, high in items:
                    pool.append({
                        "name": name, "price_min": low, "price_max": high,
                        "price_range": f"{money(low, ctx.currency)}-{money(high, ctx.currency)}",
                        "category": "interest", "why": f"Matches their interest in {interest}.",
                        "within_budget": (not per_gift) or low <= per_gift,
                        "search_links": {"amazon_in": f"https://www.amazon.in/s?k={quote_plus(name)}", "flipkart": f"https://www.flipkart.com/search?q={quote_plus(name)}"},
                        "score": 30 + ((10) if per_gift and low <= per_gift <= high else 0),
                    })
    for name, low, high in catalog.get(tag, catalog["other"]):
        name_lower = name.lower()
        interest_match = [word for word in interests if any(part in name_lower for part in word.split()) or word in name_lower]
        if interest_match:
            score = 20 + len(interest_match) * 4
        elif tag in name_lower:
            score = 12
        else:
            score = 5
        if per_gift:
            if low <= per_gift <= high:
                score += 10
            elif low <= per_gift:
                score += 6
            else:
                score += 1
        if is_return and low <= 500:
            score += 3
        pool.append({
            "name": name,
            "price_min": low,
            "price_max": high,
            "price_range": f"{money(low, ctx.currency)}-{money(high, ctx.currency)}",
            "category": tag,
            "why": ("Matches their interests." if interest_match else f"Reliable choice for {tag}."),
            "within_budget": (not per_gift) or low <= per_gift,
            "search_links": {
                "amazon_in": f"https://www.amazon.in/s?k={quote_plus(name)}",
                "flipkart": f"https://www.flipkart.com/search?q={quote_plus(name)}",
            },
            "score": score,
        })
    seen: set[tuple[str, int, int]] = set()
    unique_pool: list[dict[str, Any]] = []
    for item in pool:
        key = (str(item.get("name") or "").lower(), int(item.get("price_min") or 0), int(item.get("price_max") or 0))
        if key in seen:
            continue
        seen.add(key)
        unique_pool.append(item)
    pool = unique_pool
    pool.sort(key=lambda item: (-item["score"], item["price_min"]))
    picked = pool[:3]
    diy_ideas = [
        f"Personalised photo frame or scrapbook for {recipient}",
        "Handwritten note with a favourite sweet or snack",
        "DIY candle or planter with a name tag",
        "Curated playlist or memory jar",
    ]
    for item in picked:
        item.pop("score", None)
    return {
        "ok": True,
        "occasion": occasion,
        "recipient_name": recipient,
        "recipient_group": tag,
        "age": age,
        "interests": interests,
        "relationship": relationship or None,
        "budget_total": budget,
        "budget_per_gift": per_gift,
        "budget_per_gift_label": money(per_gift, ctx.currency) if per_gift else None,
        "is_return_gift": is_return,
        "recommendations": picked,
        "alternatives": [
            {"name": item["name"], "price_range": item["price_range"]} for item in pool[3:7]
        ],
        "diy_ideas": diy_ideas,
        "base_suggestions": base,
        "note": "Prices are typical planning ranges in INR, not live product prices. Links are search links; verify seller, delivery and returns before buying.",
    }


def manage_gifts(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or ("list" if args.get("list") else "add")).strip().lower()
    if action in {"list", "show"}:
        filters: dict[str, Any] = {}
        for key in ("event_id", "plan_id", "status", "occasion", "recipient_name"):
            if args.get(key):
                filters[key] = str(args[key]).strip()
        gifts = ctx.store.list_records("gifts", ctx.user_id, filters=filters or None, limit=1000, sort_key="created_at")
        return {"ok": True, "gifts": gifts, "count": len(gifts), "summary": _gift_summary(gifts)}
    if action in {"summary", "stats"}:
        filters: dict[str, Any] = {}
        for key in ("event_id", "plan_id", "status", "occasion", "recipient_name"):
            if args.get(key):
                filters[key] = str(args[key]).strip()
        gifts = ctx.store.list_records("gifts", ctx.user_id, filters=filters or None, limit=1000)
        return {"ok": True, "summary": _gift_summary(gifts), "count": len(gifts)}
    if action in {"add", "add_gift", "bulk_add"}:
        rows = args.get("gifts") if isinstance(args.get("gifts"), list) else [args]
        created = []
        skipped = []
        for raw in rows:
            if not isinstance(raw, dict):
                continue
            row = {**args, **raw}
            if not row.get("recipient_name") and not row.get("name"):
                skipped.append({"reason": "recipient_name is required"})
                continue
            fields = {
                "recipient_name": str(row.get("recipient_name") or row.get("name") or "Recipient").strip(),
                "occasion": str(row.get("occasion") or "celebration").strip(),
                "event_id": row.get("event_id"),
                "plan_id": row.get("plan_id"),
                "relationship": str(row.get("relationship") or ""),
                "age": as_int(row.get("age")),
                "interests": as_list(row.get("interests")),
                "budget": as_float(row.get("budget")),
                "category": str(row.get("category") or "other"),
                "product_name": str(row.get("product_name") or row.get("gift_name") or ""),
                "price_estimate": as_float(row.get("price_estimate") or row.get("price") or row.get("actual_price")),
                "product_url": row.get("product_url") or row.get("link"),
                "status": str(row.get("status") or "idea").strip().lower(),
                "is_return_gift": parse_bool(row.get("is_return_gift"), False),
                "diy": str(row.get("diy") or ""),
                "notes": str(row.get("notes") or ""),
                "message": str(row.get("message") or ""),
                "quantity": max(1, as_int(row.get("quantity"), 1) or 1),
            }
            if fields["status"] not in GIFT_STATUSES:
                fields["status"] = "idea"
            gift = ctx.store.create_record("gifts", ctx.user_id, fields)
            created.append(gift)
        return {"ok": True, "created": created, "gifts": created, "skipped": skipped, "count": len(created), "message": f"Added {len(created)} gift record(s).", "gift": created[0] if len(created) == 1 else None}
    if action in {"update", "edit", "mark_purchased", "purchase", "mark_distributed", "distribute", "wrap"}:
        gift = _find_gift(ctx, args)
        if not gift:
            raise ValueError("Gift not found. Provide gift_id or recipient name.")
        fields: dict[str, Any] = {}
        for key in ("recipient_name", "occasion", "relationship", "category", "product_name", "product_url", "diy", "notes", "message"):
            if args.get(key) not in (None, ""):
                fields[key] = args[key] if key not in {"recipient_name", "occasion", "relationship", "category", "product_name", "product_url", "diy", "notes", "message"} else str(args[key])
        if args.get("interests") is not None:
            fields["interests"] = as_list(args["interests"])
        for key in ("age", "quantity"):
            if args.get(key) is not None:
                fields[key] = as_int(args[key])
        for key in ("budget", "price_estimate"):
            if args.get(key) is not None:
                fields[key] = as_float(args[key])
        if args.get("status") in GIFT_STATUSES:
            fields["status"] = args["status"]
        if action in {"mark_purchased", "purchase"}:
            fields["status"] = "purchased"
            fields["purchased_at"] = iso(ctx.now)
            if args.get("actual_price") is not None:
                fields["price_estimate"] = as_float(args["actual_price"])
        elif action in {"mark_distributed", "distribute"}:
            fields["status"] = "distributed"
            fields["distributed_at"] = iso(ctx.now)
        elif action == "wrap":
            fields["status"] = "wrapped"
        updated = ctx.store.update_record("gifts", ctx.user_id, gift["id"], fields)
        return {"ok": True, "gift": updated, "message": f"Updated gift for {updated['recipient_name']} ({updated.get('status')})."}
    if action in {"delete", "remove"}:
        gift = _find_gift(ctx, args)
        if not gift:
            raise ValueError("Gift not found.")
        ctx.store.delete_record("gifts", ctx.user_id, gift["id"])
        return {"ok": True, "deleted": True, "gift_id": gift["id"], "message": f"Deleted gift record for {gift.get('recipient_name')}."}
    raise ValueError("action must be add, list, update, mark_purchased, mark_distributed, wrap or delete.")


def _find_gift(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any] | None:
    if args.get("gift_id"):
        gift = ctx.store.get_record("gifts", ctx.user_id, str(args["gift_id"]))
        if not gift:
            raise ValueError("Gift not found.")
        return gift
    gifts = ctx.store.list_records("gifts", ctx.user_id, limit=1000)
    return find_by_text(gifts, str(args.get("recipient_name") or args.get("query") or ""), fields=("recipient_name", "product_name", "occasion"))


def _gift_summary(gifts: list[dict[str, Any]]) -> dict[str, Any]:
    total_budget = sum(float(item.get("budget") or 0) for item in gifts)
    spent = sum(float(item.get("price_estimate") or 0) for item in gifts if item.get("status") in {"purchased", "wrapped", "distributed", "returned"})
    pending = [item for item in gifts if item.get("status") not in {"purchased", "wrapped", "distributed", "returned"}]
    by_status: dict[str, int] = {}
    for gift in gifts:
        status = str(gift.get("status") or "idea")
        by_status[status] = by_status.get(status, 0) + 1
    return {
        "total": len(gifts),
        "by_status": by_status,
        "total_budget": round(total_budget, 2),
        "spent": round(spent, 2),
        "pending": len(pending),
        "pending_purchase": [gift.get("recipient_name") for gift in pending],
        "pending_distribution": [gift.get("recipient_name") for gift in gifts if gift.get("status") in {"purchased", "wrapped"}],
    }


def gift_summary(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    filters: dict[str, Any] = {}
    for key in ("event_id", "status", "occasion"):
        if args.get(key):
            filters[key] = str(args[key]).strip()
    gifts = ctx.store.list_records("gifts", ctx.user_id, filters=filters or None, limit=1000)
    summary = _gift_summary(gifts)
    return {"ok": True, **summary, "gifts": gifts, "budget_label": money(summary["total_budget"], ctx.currency), "spent_label": money(summary["spent"], ctx.currency)}


# -------------------------------------------------------------------------- shopping
SHOPPING_CATEGORIES = {"decor", "clothing", "food", "ingredients", "gifts", "stationery", "entertainment", "other"}
SHOPPING_STATUSES = {"pending", "purchased", "ordered", "returned", "cancelled"}
SHOPPING_PRIORITIES = {"high", "medium", "low"}


def _shopping_fields(args: dict[str, Any]) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for key in ("item_name", "name", "category", "unit", "deadline", "platform", "store", "product_url", "notes", "event_id", "plan_id", "occasion"):
        if args.get(key) not in (None, ""):
            target = "item_name" if key == "name" else ("platform" if key == "store" else key)
            fields[target] = str(args[key]).strip()
    if "category" in fields:
        fields["category"] = fields["category"].lower() if fields["category"].lower() in SHOPPING_CATEGORIES else "other"
    if args.get("quantity") is not None:
        fields["quantity"] = max(1, as_int(args["quantity"], 1) or 1)
    for key in ("estimated_cost", "actual_cost", "price"):
        if args.get(key) is not None:
            target = "estimated_cost" if key == "price" else key
            fields[target] = as_float(args[key])
    if args.get("priority") is not None:
        priority = str(args["priority"]).lower()
        fields["priority"] = priority if priority in SHOPPING_PRIORITIES else "medium"
    if args.get("status") is not None:
        status = str(args["status"]).lower()
        fields["status"] = status if status in SHOPPING_STATUSES else "pending"
    return fields


def manage_shopping(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or ("list" if args.get("list") else "add")).strip().lower()
    if action in {"list", "show"}:
        filters: dict[str, Any] = {}
        for key in ("event_id", "plan_id", "occasion", "category", "status", "priority"):
            if args.get(key):
                filters[key] = str(args[key]).strip()
        items = ctx.store.list_records("shopping_items", ctx.user_id, filters=filters or None, limit=2000, sort_key="deadline")
        query = str(args.get("query") or "").strip().lower()
        if query:
            items = [item for item in items if query in " ".join(str(item.get(key) or "") for key in ("item_name", "category", "platform", "notes")).lower()]
        return {"ok": True, "items": items, "count": len(items), "summary": _shopping_summary(items)}
    if action in {"summary", "stats"}:
        filters: dict[str, Any] = {}
        for key in ("event_id", "plan_id", "occasion", "category", "status", "priority"):
            if args.get(key):
                filters[key] = str(args[key]).strip()
        items = ctx.store.list_records("shopping_items", ctx.user_id, filters=filters or None, limit=2000)
        return {"ok": True, "summary": _shopping_summary(items), "count": len(items)}
    if action in {"add", "add_item", "bulk_add", "import"}:
        rows = args.get("items") if isinstance(args.get("items"), list) else [args]
        created = []
        skipped = []
        for raw in rows:
            if not isinstance(raw, dict):
                continue
            row = {**args, **raw}
            fields = _shopping_fields(row)
            if not fields.get("item_name"):
                skipped.append({"reason": "item_name is required"})
                continue
            fields.setdefault("quantity", 1)
            fields.setdefault("category", "other")
            fields.setdefault("priority", "medium")
            fields.setdefault("status", "pending")
            if fields.get("deadline"):
                parsed_deadline = parse_datetime(fields["deadline"], ctx.timezone, now=ctx.now)
                fields["deadline"] = iso(parsed_deadline) if parsed_deadline else fields["deadline"]
            item = ctx.store.create_record("shopping_items", ctx.user_id, fields)
            created.append(item)
        return {"ok": True, "created": created, "items": created, "skipped": skipped, "count": len(created), "message": f"Added {len(created)} shopping item(s).", "item": created[0] if len(created) == 1 else None}
    if action in {"update", "edit", "purchase", "mark_purchased", "mark_pending", "delete", "remove"}:
        item = _find_shopping(ctx, args)
        if not item:
            raise ValueError("Shopping item not found. Provide item_id or item_name.")
        if action in {"delete", "remove"}:
            ctx.store.delete_record("shopping_items", ctx.user_id, item["id"])
            return {"ok": True, "deleted": True, "item_id": item["id"], "message": f"Deleted shopping item '{item.get('item_name')}'."}
        fields: dict[str, Any] = {}
        for key in ("item_name", "category", "unit", "deadline", "platform", "product_url", "notes", "occasion", "event_id", "priority", "status"):
            if args.get(key) not in (None, ""):
                fields[key] = args[key]
        if args.get("quantity") is not None:
            fields["quantity"] = max(1, as_int(args["quantity"], 1) or 1)
        for key in ("estimated_cost", "actual_cost"):
            if args.get(key) is not None:
                fields[key] = as_float(args[key])
        if action in {"purchase", "mark_purchased"}:
            fields["status"] = "purchased"
            fields["purchased_at"] = iso(ctx.now)
            if args.get("actual_cost") is None and args.get("price") is not None:
                fields["actual_cost"] = as_float(args["price"])
        elif action == "mark_pending":
            fields["status"] = "pending"
        if args.get("deadline"):
            parsed = parse_datetime(args["deadline"], ctx.timezone, now=ctx.now)
            if parsed:
                fields["deadline"] = iso(parsed)
        if fields.get("category"):
            fields["category"] = str(fields["category"]).lower() if str(fields["category"]).lower() in SHOPPING_CATEGORIES else "other"
        if fields.get("priority"):
            fields["priority"] = str(fields["priority"]).lower() if str(fields["priority"]).lower() in SHOPPING_PRIORITIES else "medium"
        updated = ctx.store.update_record("shopping_items", ctx.user_id, item["id"], fields)
        return {"ok": True, "item": updated, "message": f"Updated '{updated.get('item_name')}' ({updated.get('status')})."}
    if action in {"seed", "seed_from_plan"}:
        plan_id = args.get("plan_id")
        plan = ctx.store.get_plan(ctx.user_id, str(plan_id)) if plan_id else None
        if not plan:
            raise ValueError("plan_id is required to seed shopping items.")
        existing = ctx.store.list_records("shopping_items", ctx.user_id, filters={"plan_id": plan["id"]}, limit=1000)
        existing_names = {str(item.get("item_name") or "").lower() for item in existing}
        seeds = []
        for name in ("Decor and lights", "Invitation cards or printing", "Return gifts and wrapping", "Cake or dessert"):
            if name.lower() not in existing_names:
                seeds.append({"item_name": name, "category": "decor" if "Decor" in name else ("gifts" if "gifts" in name else ("food" if "Cake" in name else "stationery")), "priority": "high", "estimated_cost": 0})
        for menu_item in (plan.get("menu") or [])[:8]:
            name = f"Ingredients for {menu_item}"
            if name.lower() not in existing_names:
                seeds.append({"item_name": name, "category": "ingredients", "priority": "medium", "estimated_cost": 0})
        created = [
            ctx.store.create_record("shopping_items", ctx.user_id, {
                "plan_id": plan["id"], "event_id": plan.get("event_id"), "occasion": plan.get("occasion"),
                "status": "pending", **seed,
            }) for seed in seeds
        ]
        return {"ok": True, "created": created, "count": len(created), "items": ctx.store.list_records("shopping_items", ctx.user_id, filters={"plan_id": plan["id"]}, limit=1000), "message": f"Added {len(created)} shopping items from the plan."}
    raise ValueError("action must be add, list, update, purchase, delete or seed.")


def _find_shopping(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any] | None:
    if args.get("item_id"):
        item = ctx.store.get_record("shopping_items", ctx.user_id, str(args["item_id"]))
        if not item:
            raise ValueError("Shopping item not found.")
        return item
    items = ctx.store.list_records("shopping_items", ctx.user_id, limit=2000)
    return find_by_text(items, str(args.get("item_name") or args.get("name") or args.get("query") or ""), fields=("item_name", "category", "notes"))


def _shopping_summary(items: list[dict[str, Any]]) -> dict[str, Any]:
    estimated = sum(float(item.get("estimated_cost") or 0) * int(item.get("quantity") or 1) for item in items)
    actual = sum(float(item.get("actual_cost") or 0) for item in items if item.get("status") == "purchased")
    purchased = [item for item in items if item.get("status") == "purchased"]
    pending = [item for item in items if item.get("status") in {"pending", "ordered"}]
    by_category: dict[str, dict[str, Any]] = {}
    for item in items:
        category = str(item.get("category") or "other")
        bucket = by_category.setdefault(category, {"count": 0, "estimated": 0.0, "actual": 0.0, "pending": 0})
        bucket["count"] += 1
        bucket["estimated"] += float(item.get("estimated_cost") or 0) * int(item.get("quantity") or 1)
        bucket["actual"] += float(item.get("actual_cost") or 0) if item.get("status") == "purchased" else 0
        bucket["pending"] += 1 if item.get("status") in {"pending", "ordered"} else 0
    pending_sorted = sorted(pending, key=lambda item: (str(item.get("deadline") or "9999"), {"high": 0, "medium": 1, "low": 2}.get(str(item.get("priority")), 1)))
    return {
        "total_items": len(items),
        "purchased": len(purchased),
        "pending": len(pending),
        "estimated_total": round(estimated, 2),
        "actual_total": round(actual, 2),
        "by_category": by_category,
        "priority_pending": [item.get("item_name") for item in pending_sorted if item.get("priority") == "high"][:10],
        "next_to_buy": [item.get("item_name") for item in pending_sorted[:5]],
    }


def shopping_summary(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    filters: dict[str, Any] = {}
    for key in ("event_id", "plan_id", "occasion", "category", "status"):
        if args.get(key):
            filters[key] = str(args[key]).strip()
    items = ctx.store.list_records("shopping_items", ctx.user_id, filters=filters or None, limit=2000, sort_key="deadline")
    summary = _shopping_summary(items)
    summary["estimated_total_label"] = money(summary["estimated_total"], ctx.currency)
    summary["actual_total_label"] = money(summary["actual_total"], ctx.currency)
    by_occasion: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        key = str(item.get("occasion") or "unspecified")
        by_occasion.setdefault(key, []).append(item)
    return {
        "ok": True,
        **summary,
        "occasion_lists": {key: {"count": len(value), "items": value} for key, value in by_occasion.items()},
        "items": items,
        "note": "Each occasion keeps its own list; use occasion or event_id to filter.",
    }


__all__ = [
    "manage_guests", "update_rsvp", "checkin_guest", "generate_guest_invitations", "send_invitations",
    "manage_tasks", "compare_venues", "plan_food", "plan_entertainment", "plan_theme",
    "recommend_gifts", "manage_gifts", "gift_summary", "manage_shopping", "shopping_summary",
]
