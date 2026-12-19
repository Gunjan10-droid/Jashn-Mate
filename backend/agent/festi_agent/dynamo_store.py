from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timezone
from typing import Any

from .config import Settings
from .store import DOMAIN_COLLECTIONS, Store
from .utils import iso, now_in

logger = logging.getLogger("festi_agent.dynamo")


class DynamoDBStore(Store):
    """Fail-open DynamoDB persistence for the agent state document.

    The store persists the same state document as the JSON store in a single
    DynamoDB item (pk=state_key, sk="v1"). This keeps all existing tool and
    domain code unchanged while providing a shared serverless backing store.
    If DynamoDB is unreachable the process falls back to the in-memory state
    and reports the backend error in ``backend_status()``.
    """

    def __init__(self, table_name: str, *, region: str = "ap-south-1", state_key: str = "STATE"):
        self.table_name = table_name
        self.region = region
        self.state_key = state_key or "STATE"
        self._client = None
        self._init_error: str | None = None
        self._last_save_error: str | None = None
        self._dynamo_lock = threading.RLock()
        self._data: dict[str, dict[str, Any]] = {}
        super().__init__(path=None)

    def _empty(self) -> dict[str, dict[str, Any]]:
        return {
            "events": {},
            "plans": {},
            "reminders": {},
            "sessions": {},
            **{name: {} for name in DOMAIN_COLLECTIONS},
        }

    def _get_client(self):
        if self._client is not None:
            return self._client, None
        try:
            import boto3  # type: ignore
        except ImportError as exc:
            return None, f"boto3 is not installed: {exc}"
        try:
            self._client = boto3.client("dynamodb", region_name=self.region)
            return self._client, None
        except Exception as exc:  # pragma: no cover - depends on AWS environment
            return None, f"Could not create AWS dynamodb client: {exc}"

    def _load(self) -> None:
        self._data = self._empty()
        client, error = self._get_client()
        if client is None:
            self._init_error = error
            return
        try:
            response = client.get_item(
                TableName=self.table_name,
                Key={"pk": {"S": self.state_key}, "sk": {"S": "v1"}},
                ConsistentRead=True,
            )
            item = response.get("Item") or {}
            payload = item.get("payload", {}).get("S") if isinstance(item, dict) else None
            if payload:
                raw = json.loads(payload)
                for key in self._data:
                    if isinstance(raw.get(key), dict):
                        self._data[key] = raw[key]
                self._init_error = None
        except Exception as exc:
            self._init_error = str(exc)
            logger.warning("DynamoDB load failed; using in-memory state: %s", exc)

    def _save(self) -> None:
        client, error = self._get_client()
        if client is None:
            self._last_save_error = error
            return
        payload = json.dumps(self._data, ensure_ascii=False, default=str)
        try:
            with self._dynamo_lock:
                client.put_item(
                    TableName=self.table_name,
                    Item={
                        "pk": {"S": self.state_key},
                        "sk": {"S": "v1"},
                        "payload": {"S": payload},
                        "updated_at": {"S": datetime.now(timezone.utc).isoformat()},
                    },
                )
            self._last_save_error = None
        except Exception as exc:
            self._last_save_error = str(exc)
            logger.warning("DynamoDB save failed; data remains in-process: %s", exc)

    def backend_status(self) -> dict[str, Any]:
        return {
            "backend": "dynamodb",
            "configured": True,
            "table": self.table_name,
            "region": self.region,
            "state_key": self.state_key,
            "loaded": self._init_error is None,
            "load_error": self._init_error,
            "last_save_error": self._last_save_error,
        }
