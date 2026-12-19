from __future__ import annotations

import datetime as dt
import json
import logging
import os
import uuid
from typing import Any

logger = logging.getLogger("festi_ops_worker")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())


def _response(status: int, body: dict[str, Any]) -> dict[str, Any]:
    return {"statusCode": status, "headers": {"Content-Type": "application/json"}, "body": json.dumps(body, default=str)}


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _ses_client(region: str | None):
    try:
        import boto3  # type: ignore

        return boto3.client("ses", region_name=region or os.getenv("AWS_REGION") or os.getenv("AGENT_AWS_REGION") or "ap-south-1")
    except Exception as exc:
        return None


def _send_email(payload: dict[str, Any]) -> dict[str, Any]:
    sender = str(payload.get("sender") or os.getenv("OPS_SES_SENDER") or os.getenv("AGENT_SES_SENDER") or "").strip()
    recipients = payload.get("to") or payload.get("recipients") or []
    if isinstance(recipients, str):
        recipients = [item.strip() for item in recipients.split(",") if item.strip()]
    recipients = [str(item).strip() for item in recipients if str(item).strip()]
    subject = str(payload.get("subject") or "FestiSync update")
    body_text = str(payload.get("body") or payload.get("text") or "").strip()
    if not sender:
        return {"ok": False, "configured": False, "sent": False, "error": "OPS_SES_SENDER is not configured."}
    if not recipients:
        return {"ok": False, "configured": True, "sent": False, "error": "No recipients supplied."}
    client = _ses_client(payload.get("region"))
    if client is None:
        return {"ok": False, "configured": False, "sent": False, "error": "boto3 SES client is unavailable."}
    body: dict[str, Any] = {"Text": {"Data": body_text, "Charset": "UTF-8"}}
    if payload.get("html"):
        body["Html"] = {"Data": str(payload["html"]), "Charset": "UTF-8"}
    response = client.send_email(
        Source=sender,
        Destination={"ToAddresses": recipients},
        Message={"Subject": {"Data": subject[:200], "Charset": "UTF-8"}, "Body": body},
    )
    return {"ok": True, "configured": True, "sent": True, "message_id": response.get("MessageId"), "to": recipients}


def _ics_escape(value: Any) -> str:
    return str(value or "").replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


def _calendar(payload: dict[str, Any]) -> dict[str, Any]:
    events = payload.get("events") if isinstance(payload.get("events"), list) else []
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//FestiSync//Ops Worker//EN", "CALSCALE:GREGORIAN"]
    for event in events:
        if not isinstance(event, dict) or not event.get("start"):
            continue
        uid = str(event.get("id") or uuid.uuid4().hex)
        start = str(event.get("start")).replace("-", "").replace(":", "")
        end = str(event.get("end") or event.get("start")).replace("-", "").replace(":", "")
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}@festsync",
            f"DTSTAMP:{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART:{start[:15]}",
            f"DTEND:{end[:15]}",
            f"SUMMARY:{_ics_escape(event.get('title') or 'Event')}",
            f"LOCATION:{_ics_escape(event.get('location') or '')}",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    ics = "\r\n".join(lines) + "\r\n"
    result: dict[str, Any] = {"ok": True, "count": len(events), "filename": str(payload.get("filename") or "festsync-calendar.ics"), "ics": ics}
    bucket = str(os.getenv("OPS_EXPORT_BUCKET") or payload.get("bucket") or "").strip()
    if bucket:
        try:
            import boto3  # type: ignore

            key = str(payload.get("key") or f"calendar/{result['filename']}")
            boto3.client("s3").put_object(Bucket=bucket, Key=key, Body=ics.encode("utf-8"), ContentType="text/calendar")
            result["s3_uri"] = f"s3://{bucket}/{key}"
        except Exception as exc:
            result["storage_error"] = str(exc)
    return result


def _budget(payload: dict[str, Any]) -> dict[str, Any]:
    expenses = payload.get("expenses") if isinstance(payload.get("expenses"), list) else []
    budget = float(payload.get("budget") or 0)
    actual = 0.0
    paid = 0.0
    for item in expenses:
        if not isinstance(item, dict):
            continue
        cost = float(item.get("actual_cost") or item.get("estimated_cost") or item.get("amount") or 0)
        actual += cost
        if item.get("paid"):
            paid += cost
    return {"ok": True, "budget": budget, "actual_total": round(actual, 2), "paid_total": round(paid, 2), "remaining": round(budget - actual, 2) if budget else None, "expense_count": len(expenses)}


def _gifts(payload: dict[str, Any]) -> dict[str, Any]:
    gifts = payload.get("gifts") if isinstance(payload.get("gifts"), list) else []
    total = 0.0
    pending = 0
    for item in gifts:
        if not isinstance(item, dict):
            continue
        total += float(item.get("price_estimate") or item.get("actual_cost") or item.get("budget") or 0)
        if str(item.get("status") or "planned").lower() not in {"purchased", "wrapped", "given"}:
            pending += 1
    return {"ok": True, "gift_count": len(gifts), "pending_count": pending, "estimated_total": round(total, 2)}


def _event(payload: dict[str, Any]) -> dict[str, Any]:
    event = payload.get("event") if isinstance(payload.get("event"), dict) else payload
    missing = [key for key in ("title", "start") if not event.get(key)]
    return {"ok": not missing, "accepted": not missing, "missing_fields": missing, "event": {"title": event.get("title"), "start": event.get("start"), "end": event.get("end"), "location": event.get("location")}, "job_id": uuid.uuid4().hex}


def _handlers() -> dict[str, Any]:
    return {
        "health": lambda payload: {"ok": True, "service": "festi-ops-worker", "time": _now()},
        "ping": lambda payload: {"ok": True, "pong": True, "time": _now()},
        "calendar": _calendar,
        "gift": _gifts,
        "gifts": _gifts,
        "event": _event,
        "budget": _budget,
        "reminder": lambda payload: {"ok": bool(payload.get("trigger_at") or payload.get("minutes_before") is not None), "scheduled": bool(payload.get("trigger_at") or payload.get("minutes_before") is not None), "reminder": payload.get("reminder") or payload, "job_id": uuid.uuid4().hex},
        "send_email": _send_email,
        "email": _send_email,
        "notification": _send_email,
    }


def lambda_handler(event: dict[str, Any] | None, context: Any = None) -> dict[str, Any]:
    event = event or {}
    operation = str(event.get("operation") or "health").strip().lower()
    payload = event.get("payload") if isinstance(event.get("payload"), dict) else {}
    handler = _handlers().get(operation)
    if handler is None:
        result = {"ok": False, "error": f"Unsupported operation '{operation}'.", "supported": sorted(_handlers())}
        status = 400
    else:
        try:
            result = handler(payload)
            status = 200 if result.get("ok", True) else 422
        except Exception as exc:
            result = {"ok": False, "error": str(exc)}
            status = 500
    logger.info(json.dumps({"timestamp": _now(), "service": "festi-ops-worker", "operation": operation, "status": status, "ok": result.get("ok"), "request_id": getattr(context, "aws_request_id", None)}, default=str))
    return _response(status, result)
