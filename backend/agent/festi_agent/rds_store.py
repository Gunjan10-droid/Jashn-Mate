from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from .store import DOMAIN_COLLECTIONS, Store

logger = logging.getLogger("festi_agent.rds")


class RDSDataStore(Store):
    """Optional Amazon RDS (Aurora PostgreSQL) persistence through the RDS Data API.

    State is stored as one JSON document in ``agent_state`` so all existing tools
    and domain code continue to work unchanged. If the Data API is unavailable,
    the process keeps working with its in-memory copy and exposes the failure via
    ``backend_status()`` (fail-open).
    """

    def __init__(self, cluster_arn: str, secret_arn: str, database: str = "festsync", *, region: str = "ap-south-1", state_key: str = "STATE"):
        self.cluster_arn = cluster_arn
        self.secret_arn = secret_arn
        self.database = database or "festsync"
        self.region = region
        self.state_key = state_key or "STATE"
        self._client = None
        self._init_error: str | None = None
        self._last_save_error: str | None = None
        self._schema_ready = False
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
            self._client = boto3.client("rds-data", region_name=self.region)
            return self._client, None
        except Exception as exc:  # pragma: no cover - depends on AWS environment
            return None, f"Could not create AWS rds-data client: {exc}"

    def _execute(self, sql: str, parameters: list[dict[str, Any]] | None = None):
        client, error = self._get_client()
        if client is None:
            raise RuntimeError(error)
        kwargs: dict[str, Any] = {
            "resourceArn": self.cluster_arn,
            "secretArn": self.secret_arn,
            "database": self.database,
            "sql": sql,
        }
        if parameters:
            kwargs["parameters"] = parameters
        return client.execute_statement(**kwargs)

    def _ensure_schema(self) -> None:
        if self._schema_ready:
            return
        try:
            self._execute(
                "CREATE TABLE IF NOT EXISTS agent_state (id VARCHAR(128) PRIMARY KEY, payload TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"
            )
            self._schema_ready = True
        except Exception:
            # Some deployments provision the table out-of-band; save still works then.
            pass

    def _load(self) -> None:
        self._data = self._empty()
        try:
            response = self._execute(
                "SELECT payload FROM agent_state WHERE id = :id",
                [{"name": "id", "value": {"stringValue": self.state_key}}],
            )
            records = response.get("records") or []
            if records:
                cell = records[0][0] if records[0] else None
                payload = cell.get("stringValue") if isinstance(cell, dict) else None
                if payload:
                    raw = json.loads(payload)
                    for key in self._data:
                        if isinstance(raw.get(key), dict):
                            self._data[key] = raw[key]
            self._init_error = None
        except Exception as exc:
            self._init_error = str(exc)
            logger.warning("RDS Data API load failed; using in-memory state: %s", exc)

    def _save(self) -> None:
        payload = json.dumps(self._data, ensure_ascii=False, default=str)
        self._ensure_schema()
        try:
            self._execute(
                "INSERT INTO agent_state (id, payload, updated_at) VALUES (:id, :payload, NOW()) "
                "ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload, updated_at = NOW()",
                [
                    {"name": "id", "value": {"stringValue": self.state_key}},
                    {"name": "payload", "value": {"stringValue": payload}},
                ],
            )
            self._last_save_error = None
        except Exception as exc:
            self._last_save_error = str(exc)
            logger.warning("RDS Data API save failed; data remains in-process: %s", exc)

    def backend_status(self) -> dict[str, Any]:
        return {
            "backend": "rds",
            "configured": True,
            "cluster_arn": self.cluster_arn,
            "secret_arn_configured": bool(self.secret_arn),
            "database": self.database,
            "region": self.region,
            "state_key": self.state_key,
            "loaded": self._init_error is None,
            "load_error": self._init_error,
            "last_save_error": self._last_save_error,
            "service": "rds-data",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
