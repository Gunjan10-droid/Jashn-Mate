from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .utils import iso, now_in

EVENT_FIELDS = {
    "title", "description", "category", "status", "start", "end", "all_day",
    "location", "attendees", "tags", "source", "plan_id", "color", "notes",
    "recurrence", "recurrence_interval", "recurrence_until", "series_id",
    "reminder_minutes", "event_type", "visibility", "guest_ids",
}
PLAN_FIELDS = {
    "occasion", "date", "date_display", "start_time", "time_display", "headcount",
    "budget", "currency", "city", "venue", "venue_status", "venue_suggestions",
    "venue_kind", "theme", "theme_details", "theme_suggestions", "dress_code",
    "dress_options", "cuisine", "food", "dietary", "menu", "games", "return_gifts",
    "invitation", "timeline", "checklist", "budget_breakdown", "audience", "notes",
    "event_id", "status", "meal_type", "event_type", "recurrence", "tasks",
    "entertainment", "food_plan", "completed_at", "post_event_report",
}
DOMAIN_COLLECTIONS = (
    "guests",
    "gifts",
    "shopping_items",
    "expenses",
    "preferences",
    "tasks",
    "memories",
    "documents",
    "audit_events",
)


class Store:
    """Small JSON-backed store. Swap for DynamoDB by implementing the same methods."""

    def __init__(self, path: str | None = "data/agent_store.json"):
        self.path = Path(path) if path else None
        self._lock = threading.RLock()
        self._data: dict[str, dict[str, Any]] = {
            "events": {},
            "plans": {},
            "reminders": {},
            "sessions": {},
            **{name: {} for name in DOMAIN_COLLECTIONS},
        }
        self._load()

    # ------------------------------------------------------------------ storage
    def _load(self) -> None:
        if not self.path or not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            for key in self._data:
                if isinstance(raw.get(key), dict):
                    self._data[key] = raw[key]
        except (OSError, ValueError):
            # A corrupt store should not take the agent down.
            self._data = {
                "events": {}, "plans": {}, "reminders": {}, "sessions": {},
                **{name: {} for name in DOMAIN_COLLECTIONS},
            }

    def _save(self) -> None:
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self._data, ensure_ascii=False, indent=2, default=str)
        fd, temp_path = tempfile.mkstemp(dir=str(self.path.parent), prefix=".agent_store_")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.replace(temp_path, self.path)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    # ------------------------------------------------------------------- events
    def create_event(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            stamp = iso(now_in())
            event = {key: data[key] for key in EVENT_FIELDS if key in data}
            event.update(
                id=uuid.uuid4().hex,
                user_id=user_id,
                title=str(event.get("title") or "Untitled event"),
                description=str(event.get("description") or ""),
                category=str(event.get("category") or "custom"),
                status=str(event.get("status") or "confirmed"),
                all_day=bool(event.get("all_day", False)),
                location=event.get("location") or {},
                attendees=list(event.get("attendees") or []),
                tags=list(event.get("tags") or []),
                source=str(event.get("source") or "agent"),
                created_at=stamp,
                updated_at=stamp,
            )
            self._data["events"][event["id"]] = event
            self._save()
            return copy.deepcopy(event)

    def get_event(self, user_id: str, event_id: str) -> dict[str, Any] | None:
        event = self._data["events"].get(event_id)
        if not event or event.get("user_id") != user_id:
            return None
        return copy.deepcopy(event)

    def list_events(
        self,
        user_id: str,
        start: str | None = None,
        end: str | None = None,
        category: str | None = None,
        query: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        results = []
        needle = (query or "").strip().lower()
        for event in self._data["events"].values():
            if event.get("user_id") != user_id:
                continue
            if category and event.get("category") != category:
                continue
            if start and event.get("end", event.get("start")) <= start:
                continue
            if end and event.get("start") > end:
                continue
            if needle:
                location = event.get("location")
                if isinstance(location, dict):
                    location_text = str(location.get("name") or location.get("address") or "")
                else:
                    location_text = str(location or "")
                haystack = " ".join(
                    [
                        str(event.get("title", "")),
                        str(event.get("description", "")),
                        location_text,
                        " ".join(str(item) for item in (event.get("tags") or [])),
                        " ".join(str(item) for item in (event.get("attendees") or [])),
                    ]
                ).lower()
                if needle not in haystack:
                    continue
            results.append(copy.deepcopy(event))
        results.sort(key=lambda item: (item.get("start") or "", item.get("title") or ""))
        return results[: max(1, int(limit))]

    def update_event(self, user_id: str, event_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            event = self._data["events"].get(event_id)
            if not event or event.get("user_id") != user_id:
                return None
            for key, value in fields.items():
                if key in EVENT_FIELDS and value is not None:
                    event[key] = value
            event["updated_at"] = iso(now_in())
            self._save()
            return copy.deepcopy(event)

    def delete_event(self, user_id: str, event_id: str) -> bool:
        with self._lock:
            event = self._data["events"].get(event_id)
            if not event or event.get("user_id") != user_id:
                return False
            del self._data["events"][event_id]
            for reminder_id, reminder in list(self._data["reminders"].items()):
                if reminder.get("event_id") == event_id:
                    del self._data["reminders"][reminder_id]
            self._save()
            return True

    # -------------------------------------------------------------------- plans
    def create_plan(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            stamp = iso(now_in())
            plan = {key: data[key] for key in PLAN_FIELDS if key in data}
            plan.update(
                id=uuid.uuid4().hex,
                user_id=user_id,
                status=str(plan.get("status") or "draft"),
                created_at=stamp,
                updated_at=stamp,
            )
            self._data["plans"][plan["id"]] = plan
            self._save()
            return copy.deepcopy(plan)

    def get_plan(self, user_id: str, plan_id: str) -> dict[str, Any] | None:
        plan = self._data["plans"].get(plan_id)
        if not plan or plan.get("user_id") != user_id:
            return None
        return copy.deepcopy(plan)

    def list_plans(self, user_id: str, limit: int = 100) -> list[dict[str, Any]]:
        plans = [copy.deepcopy(plan) for plan in self._data["plans"].values() if plan.get("user_id") == user_id]
        plans.sort(key=lambda item: (item.get("date") or "", item.get("created_at") or ""))
        return plans[: max(1, int(limit))]

    def update_plan(self, user_id: str, plan_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            plan = self._data["plans"].get(plan_id)
            if not plan or plan.get("user_id") != user_id:
                return None
            for key, value in fields.items():
                if key in PLAN_FIELDS and value is not None:
                    plan[key] = value
            plan["updated_at"] = iso(now_in())
            self._save()
            return copy.deepcopy(plan)

    def delete_plan(self, user_id: str, plan_id: str) -> bool:
        with self._lock:
            plan = self._data["plans"].get(plan_id)
            if not plan or plan.get("user_id") != user_id:
                return False
            del self._data["plans"][plan_id]
            self._save()
            return True

    # ---------------------------------------------------------------- reminders
    def create_reminder(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            reminder = {
                "id": uuid.uuid4().hex,
                "user_id": user_id,
                "event_id": data.get("event_id"),
                "plan_id": data.get("plan_id"),
                "title": str(data.get("title") or "Reminder"),
                "trigger_at": data.get("trigger_at"),
                "minutes_before": data.get("minutes_before"),
                "note": str(data.get("note") or ""),
                "channel": str(data.get("channel") or "in_app"),
                "channels": list(data.get("channels") or [str(data.get("channel") or "in_app")]),
                "repeat": str(data.get("repeat") or "none"),
                "status": str(data.get("status") or "scheduled"),
                "snoozed_until": data.get("snoozed_until"),
                "created_at": iso(now_in()),
                "updated_at": iso(now_in()),
            }
            self._data["reminders"][reminder["id"]] = reminder
            self._save()
            return copy.deepcopy(reminder)

    def get_reminder(self, user_id: str, reminder_id: str) -> dict[str, Any] | None:
        reminder = self._data["reminders"].get(reminder_id)
        if not reminder or reminder.get("user_id") != user_id:
            return None
        return copy.deepcopy(reminder)

    def update_reminder(self, user_id: str, reminder_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            reminder = self._data["reminders"].get(reminder_id)
            if not reminder or reminder.get("user_id") != user_id:
                return None
            for key, value in fields.items():
                if key in {
                    "title", "trigger_at", "minutes_before", "note", "channel", "channels",
                    "repeat", "status", "snoozed_until", "event_id", "plan_id",
                } and value is not None:
                    reminder[key] = value
            reminder["updated_at"] = iso(now_in())
            self._save()
            return copy.deepcopy(reminder)

    def list_reminders(
        self,
        user_id: str,
        upcoming_only: bool = True,
        event_id: str | None = None,
        status: str | None = None,
        channel: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        now = iso(now_in())
        reminders = [
            copy.deepcopy(item)
            for item in self._data["reminders"].values()
            if item.get("user_id") == user_id
            and (not upcoming_only or (item.get("trigger_at") or "") >= now)
            and (not event_id or item.get("event_id") == event_id)
            and (not status or item.get("status") == status)
            and (not channel or item.get("channel") == channel or channel in (item.get("channels") or []))
        ]
        reminders.sort(key=lambda item: item.get("trigger_at") or "")
        return reminders[: max(1, int(limit))]

    def delete_reminder(self, user_id: str, reminder_id: str) -> bool:
        with self._lock:
            reminder = self._data["reminders"].get(reminder_id)
            if not reminder or reminder.get("user_id") != user_id:
                return False
            del self._data["reminders"][reminder_id]
            self._save()
            return True

    # ----------------------------------------------------------------- sessions
    def get_session(self, session_id: str, user_id: str | None = None) -> dict[str, Any] | None:
        session = self._data["sessions"].get(session_id)
        if not session:
            return None
        if user_id and session.get("user_id") != user_id:
            return None
        return copy.deepcopy(session)

    def get_session_messages(self, session_id: str, user_id: str | None = None) -> list[dict[str, Any]]:
        session = self.get_session(session_id, user_id)
        return list(session.get("messages", [])) if session else []

    def get_session_state(self, session_id: str, user_id: str) -> dict[str, Any]:
        session = self.get_session(session_id, user_id)
        return session.get("state", {}) if session else {}

    def set_session_state(self, session_id: str, user_id: str, state: dict[str, Any]) -> None:
        with self._lock:
            session = self._data["sessions"].setdefault(
                session_id,
                {"user_id": user_id, "messages": [], "state": {}, "created_at": iso(now_in())},
            )
            if session["user_id"] != user_id:
                return
            session["state"] = state
            session["updated_at"] = iso(now_in())
            self._save()

    def append_session_messages(self, session_id: str, user_id: str, messages: list[dict[str, Any]]) -> None:
        if not messages:
            return
        with self._lock:
            session = self._data["sessions"].setdefault(
                session_id,
                {"user_id": user_id, "messages": [], "state": {}, "created_at": iso(now_in())},
            )
            if session["user_id"] != user_id:
                return
            session["messages"].extend(copy.deepcopy(messages))
            session["messages"] = session["messages"][-80:]
            session["updated_at"] = iso(now_in())
            self._save()

    def reset_session(self, session_id: str, user_id: str | None = None) -> bool:
        with self._lock:
            session = self._data["sessions"].get(session_id)
            if not session:
                return False
            if user_id and session.get("user_id") != user_id:
                return False
            del self._data["sessions"][session_id]
            self._save()
            return True

    def prune_sessions(self, ttl_hours: int = 72) -> None:
        cutoff = iso(now_in() - timedelta(hours=ttl_hours))
        with self._lock:
            stale = [
                session_id
                for session_id, session in self._data["sessions"].items()
                if (session.get("updated_at") or session.get("created_at") or "") < cutoff
            ]
            for session_id in stale:
                del self._data["sessions"][session_id]
            if stale:
                self._save()


    # ----------------------------------------------------------- domain records
    def _collection(self, collection: str) -> dict[str, dict[str, Any]]:
        if collection not in self._data:
            self._data[collection] = {}
        return self._data[collection]

    def create_record(self, collection: str, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            stamp = iso(now_in())
            record = copy.deepcopy(data)
            record.update(
                id=str(record.get("id") or uuid.uuid4().hex),
                user_id=user_id,
                created_at=stamp,
                updated_at=stamp,
            )
            record.pop("user_id_override", None)
            self._collection(collection)[record["id"]] = record
            self._save()
            return copy.deepcopy(record)

    def get_record(self, collection: str, user_id: str, record_id: str) -> dict[str, Any] | None:
        record = self._collection(collection).get(record_id)
        if not record or record.get("user_id") != user_id:
            return None
        return copy.deepcopy(record)

    def list_records(
        self,
        collection: str,
        user_id: str,
        filters: dict[str, Any] | None = None,
        limit: int = 200,
        sort_key: str = "created_at",
        descending: bool = False,
    ) -> list[dict[str, Any]]:
        records = []
        for record in self._collection(collection).values():
            if record.get("user_id") != user_id:
                continue
            if filters and any(record.get(key) != value for key, value in filters.items() if value is not None):
                continue
            records.append(copy.deepcopy(record))
        records.sort(key=lambda item: str(item.get(sort_key) or ""), reverse=descending)
        return records[: max(1, int(limit))]

    def update_record(self, collection: str, user_id: str, record_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            record = self._collection(collection).get(record_id)
            if not record or record.get("user_id") != user_id:
                return None
            for key, value in fields.items():
                if key not in {"id", "user_id", "created_at"} and value is not None:
                    record[key] = copy.deepcopy(value)
            record["updated_at"] = iso(now_in())
            self._save()
            return copy.deepcopy(record)

    def delete_record(self, collection: str, user_id: str, record_id: str) -> bool:
        with self._lock:
            record = self._collection(collection).get(record_id)
            if not record or record.get("user_id") != user_id:
                return False
            del self._collection(collection)[record_id]
            self._save()
            return True

    def get_preferences(self, user_id: str) -> dict[str, Any]:
        existing = self.get_record("preferences", user_id, user_id)
        if existing:
            return existing
        return self.create_record("preferences", user_id, {"id": user_id, "currency": "INR", "timezone": "Asia/Kolkata", "notification_timings": []})

    def update_preferences(self, user_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        self.get_preferences(user_id)
        updated = self.update_record("preferences", user_id, user_id, fields)
        return updated or self.get_preferences(user_id)


def build_store(path: str | None, settings: Any = None) -> Store:
    """Build the configured store. DynamoDB is selected only when configured."""
    if settings is not None:
        backend = settings.resolved_store_backend
        if backend == "dynamodb":
            if not settings.dynamodb_table:
                raise ValueError("AGENT_DYNAMODB_TABLE is required when AGENT_STORE_BACKEND=dynamodb.")
            from .dynamo_store import DynamoDBStore

            return DynamoDBStore(
                settings.dynamodb_table,
                region=settings.dynamodb_region or settings.aws_region,
                state_key=settings.dynamodb_state_key,
            )
        if backend == "rds":
            if not (settings.rds_cluster_arn and settings.rds_secret_arn):
                raise ValueError("AGENT_RDS_CLUSTER_ARN and AGENT_RDS_SECRET_ARN are required when AGENT_STORE_BACKEND=rds.")
            from .rds_store import RDSDataStore

            return RDSDataStore(
                settings.rds_cluster_arn,
                settings.rds_secret_arn,
                settings.rds_database,
                region=settings.rds_region or settings.aws_region,
            )
        if backend == "memory" or not path:
            return Store(None)
    return Store(path)
