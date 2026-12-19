from __future__ import annotations

import json
import logging
import os
import uuid
from typing import Any

from .config import Settings, get_settings

logger = logging.getLogger("festi_agent.aws")
_configured_singleton = False


def _ensure_logging() -> None:
    global _configured_singleton
    if _configured_singleton:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    if not logger.handlers:
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    _configured_singleton = True


def boto_client(service: str, region: str | None = None):
    """Return a boto3 client (or an error string) without raising."""
    return _boto_client(service, region)


def _boto_client(service: str, region: str | None = None):
    try:
        import boto3  # type: ignore
    except ImportError as exc:
        return None, f"boto3 is not installed: {exc}"
    try:
        return boto3.client(service, region_name=region), None
    except Exception as exc:
        return None, f"Could not create AWS {service} client: {exc}"


def emit_observability(event: str, payload: dict[str, Any] | None = None, *, session_id: str | None = None, user_id: str | None = None) -> None:
    """Emit a structured JSON log line compatible with CloudWatch / AgentCore Observability."""
    _ensure_logging()
    record = {
        "timestamp": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "service": "festi-agent",
        "event": event,
        "session_id": session_id,
        "user_id": user_id,
        "trace_id": os.getenv("AGENT_TRACE_ID") or getattr(emit_observability, "_trace_id", None) or _new_trace_id(),
        "payload": payload or {},
    }
    logger.info(json.dumps(record, ensure_ascii=False, default=str))


def _new_trace_id() -> str:
    trace = uuid.uuid4().hex
    emit_observability._trace_id = trace  # type: ignore[attr-defined]
    return trace


def send_email(
    to: str | list[str],
    subject: str,
    body: str,
    html: str | None = None,
    *,
    sender: str | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    source = sender or settings.ses_sender
    recipients = [to] if isinstance(to, str) else list(to)
    recipients = [item.strip() for item in recipients if item and item.strip()]
    if not recipients:
        return {"ok": False, "sent": False, "configured": bool(source), "provider": "ses", "error": "No recipient email address."}
    if not source:
        return {
            "ok": False,
            "sent": False,
            "configured": False,
            "provider": "ses",
            "error": "Amazon SES sender is not configured (AGENT_SES_SENDER).",
        }
    client, error = _boto_client("ses", settings.ses_region or settings.aws_region)
    if client is None:
        return {"ok": False, "sent": False, "configured": False, "provider": "ses", "error": error}
    body_payload: dict[str, Any] = {"Text": {"Data": body, "Charset": "UTF-8"}}
    if html:
        body_payload["Html"] = {"Data": html, "Charset": "UTF-8"}
    try:
        response = client.send_email(
            Source=source,
            Destination={"ToAddresses": recipients},
            Message={
                "Subject": {"Data": subject[:200], "Charset": "UTF-8"},
                "Body": body_payload,
            },
        )
        return {
            "ok": True,
            "sent": True,
            "configured": True,
            "provider": "ses",
            "message_id": response.get("MessageId"),
            "to": recipients,
        }
    except Exception as exc:
        return {"ok": False, "sent": False, "configured": True, "provider": "ses", "error": str(exc)}


def invoke_ops_lambda(operation: str, payload: dict[str, Any] | None = None, *, settings: Settings | None = None, asynchronous: bool = False) -> dict[str, Any]:
    settings = settings or get_settings()
    function_name = settings.ops_lambda_name
    if not function_name:
        return {"ok": False, "configured": False, "provider": "lambda", "error": "AGENT_OPS_LAMBDA_NAME is not configured."}
    client, error = _boto_client("lambda", settings.ops_lambda_region or settings.aws_region)
    if client is None:
        return {"ok": False, "configured": False, "provider": "lambda", "error": error}
    event = {"operation": operation, "payload": payload or {}}
    try:
        response = client.invoke(
            FunctionName=function_name,
            InvocationType="Event" if asynchronous else "RequestResponse",
            Payload=json.dumps(event, default=str).encode("utf-8"),
        )
        raw = response.get("Payload")
        parsed: Any = None
        if raw is not None:
            data = raw.read() if hasattr(raw, "read") else raw
            if isinstance(data, bytes):
                data = data.decode("utf-8", errors="replace")
            try:
                parsed = json.loads(data) if data else None
            except (ValueError, TypeError):
                parsed = data
        if response.get("FunctionError"):
            return {"ok": False, "configured": True, "provider": "lambda", "function_error": response["FunctionError"], "response": parsed}
        return {"ok": True, "configured": True, "provider": "lambda", "status": response.get("StatusCode"), "response": parsed}
    except Exception as exc:
        return {"ok": False, "configured": True, "provider": "lambda", "error": str(exc)}


class AgentCoreAdapter:
    """Optional adapter for Amazon Bedrock AgentCore runtime, memory and observability.

    All calls are fail-open: when AgentCore is not configured the local JSON/memory
    store and in-process agent remain fully functional.
    """

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    @property
    def configured(self) -> bool:
        return bool(self.settings.agentcore_enabled or self.settings.agentcore_memory_id or self.settings.agentcore_gateway_url or self.settings.agentcore_runtime_arn)

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.settings.agentcore_enabled,
            "configured": self.configured,
            "memory_id": bool(self.settings.agentcore_memory_id),
            "runtime_arn": bool(self.settings.agentcore_runtime_arn),
            "gateway_url": bool(self.settings.agentcore_gateway_url),
            "runtime": "configured" if (self.settings.agentcore_runtime_arn or self.settings.agentcore_gateway_url) else "local",
            "tool_connectivity": "gateway" if self.settings.agentcore_gateway_url else "in-process",
            "memory": "agentcore" if self.settings.agentcore_memory_id else "local",
            "observability": "structured-json-logs",
        }

    def _memory_client(self):
        return _boto_client("bedrock-agentcore", self.settings.agentcore_region or self.settings.aws_region)

    def recall_memories(self, user_id: str, query: str, session_id: str | None = None, limit: int = 8) -> dict[str, Any]:
        if not self.settings.agentcore_memory_id:
            return {"ok": True, "configured": False, "records": [], "note": "AgentCore memory is not configured."}
        client, error = self._memory_client()
        if client is None:
            return {"ok": False, "configured": False, "records": [], "error": error}
        memory_id = self.settings.agentcore_memory_id
        namespace = f"users/{user_id}/sessions/{session_id or 'default'}"
        try:
            if hasattr(client, "retrieve_memory_records"):
                response = client.retrieve_memory_records(
                    memoryId=memory_id,
                    namespace=namespace,
                    searchCriteria={"searchQuery": query} if query else {},
                    maxResults=max(1, int(limit)),
                )
            else:
                response = client.list_memory_records(memoryId=memory_id, namespace=namespace, maxResults=max(1, int(limit)))
            records = response.get("memoryRecordSummaries") or response.get("memoryRecords") or response.get("records") or []
            return {"ok": True, "configured": True, "records": records[:limit], "namespace": namespace}
        except Exception as exc:
            return {"ok": False, "configured": True, "records": [], "error": str(exc)}

    def save_memory(self, user_id: str, session_id: str, messages: list[dict[str, Any]]) -> dict[str, Any]:
        if not self.settings.agentcore_memory_id:
            return {"ok": True, "configured": False, "saved": 0}
        client, error = self._memory_client()
        if client is None:
            return {"ok": False, "configured": False, "saved": 0, "error": error}
        memory_id = self.settings.agentcore_memory_id
        namespace = f"users/{user_id}/sessions/{session_id}"
        try:
            payload = [
                {"conversational": {"role": str(item.get("role") or "user"), "content": {"text": str(item.get("content") or "")}}}
                for item in messages
                if item.get("content")
            ]
            response = client.create_event(
                memoryId=memory_id,
                actorId=user_id,
                sessionId=session_id,
                eventTimestamp=__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
                payload=payload,
                metadata={"namespace": namespace, "source": "festi-agent"},
            )
            return {"ok": True, "configured": True, "saved": len(payload), "event_id": response.get("eventId"), "namespace": namespace}
        except Exception as exc:
            return {"ok": False, "configured": True, "saved": 0, "error": str(exc)}

    def invoke_runtime(self, payload: dict[str, Any], session_id: str | None = None, user_id: str | None = None) -> dict[str, Any]:
        """Invoke an AgentCore runtime/gateway endpoint if configured. Fails open."""
        if self.settings.agentcore_gateway_url:
            try:
                import httpx

                response = httpx.post(
                    self.settings.agentcore_gateway_url,
                    json={"payload": payload, "session_id": session_id, "user_id": user_id},
                    timeout=30.0,
                )
                response.raise_for_status()
                try:
                    body = response.json()
                except ValueError:
                    body = {"text": response.text}
                return {"ok": True, "configured": True, "transport": "gateway", "response": body}
            except Exception as exc:
                return {"ok": False, "configured": True, "transport": "gateway", "error": str(exc)}
        if self.settings.agentcore_runtime_arn:
            client, error = _boto_client("bedrock-agentcore", self.settings.agentcore_region or self.settings.aws_region)
            if client is None:
                return {"ok": False, "configured": False, "transport": "runtime", "error": error}
            try:
                response = client.invoke_agent_runtime(
                    agentRuntimeArn=self.settings.agentcore_runtime_arn,
                    sessionId=session_id or uuid.uuid4().hex,
                    payload=json.dumps(payload, default=str).encode("utf-8"),
                )
                return {"ok": True, "configured": True, "transport": "runtime", "response": response if isinstance(response, dict) else {"raw": str(response)}}
            except Exception as exc:
                return {"ok": False, "configured": True, "transport": "runtime", "error": str(exc)}
        return {"ok": False, "configured": False, "transport": "none", "error": "AgentCore runtime/gateway is not configured."}


class S3ArtifactStore:
    """Optional S3 artifact store for exports, uploads, reports and receipts."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    @property
    def configured(self) -> bool:
        return bool(self.settings.s3_bucket)

    def _user_prefix(self, user_id: str) -> str:
        import re

        user = re.sub(r"[^A-Za-z0-9._-]+", "_", str(user_id or "anonymous")).strip("._") or "anonymous"
        prefix = (self.settings.s3_prefix or "agent").strip("/")
        return "/".join(part for part in (prefix, user) if part)

    def _key(self, user_id: str, key: str) -> str:
        import re

        parts = [part for part in str(key or "").replace("\\", "/").split("/") if part and part not in {".", ".."}]
        clean_key = "/".join(re.sub(r"[^A-Za-z0-9._ -]+", "_", part) for part in parts)
        if not clean_key:
            raise ValueError("S3 artifact key is required.")
        return f"{self._user_prefix(user_id)}/{clean_key}"

    def _client(self):
        if not self.configured:
            return None, "AGENT_S3_BUCKET is not configured."
        return boto_client("s3", self.settings.s3_region or self.settings.aws_region)

    def put_bytes(
        self,
        user_id: str,
        key: str,
        data: bytes,
        *,
        content_type: str = "application/octet-stream",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not self.configured:
            return {"ok": False, "configured": False, "provider": "s3", "error": "Amazon S3 artifacts are not configured (AGENT_S3_BUCKET)."}
        client, error = self._client()
        if client is None:
            return {"ok": False, "configured": False, "provider": "s3", "error": error}
        try:
            s3_key = self._key(user_id, key)
            payload: dict[str, Any] = {
                "Bucket": self.settings.s3_bucket,
                "Key": s3_key,
                "Body": data,
                "ContentType": content_type,
            }
            if metadata:
                payload["Metadata"] = {str(k): str(v)[:1024] for k, v in metadata.items()}
            response = client.put_object(**payload)
            return {
                "ok": True,
                "configured": True,
                "provider": "s3",
                "bucket": self.settings.s3_bucket,
                "key": s3_key,
                "size": len(data),
                "etag": str(response.get("ETag") or "").strip('"'),
            }
        except Exception as exc:
            return {"ok": False, "configured": True, "provider": "s3", "error": str(exc)}

    def put_text(self, user_id: str, key: str, text: str, *, content_type: str = "text/plain; charset=utf-8", metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.put_bytes(user_id, key, str(text).encode("utf-8"), content_type=content_type, metadata=metadata)

    def put_json(self, user_id: str, key: str, value: Any, *, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.put_text(user_id, key, json.dumps(value, ensure_ascii=False, default=str), content_type="application/json", metadata=metadata)

    def get_bytes(self, user_id: str, key: str) -> dict[str, Any]:
        if not self.configured:
            return {"ok": False, "configured": False, "provider": "s3", "error": "Amazon S3 artifacts are not configured (AGENT_S3_BUCKET)."}
        client, error = self._client()
        if client is None:
            return {"ok": False, "configured": False, "provider": "s3", "error": error}
        try:
            s3_key = self._key(user_id, key)
            response = client.get_object(Bucket=self.settings.s3_bucket, Key=s3_key)
            data = response.get("Body").read() if response.get("Body") is not None else b""
            return {
                "ok": True,
                "configured": True,
                "provider": "s3",
                "bucket": self.settings.s3_bucket,
                "key": s3_key,
                "content_type": response.get("ContentType"),
                "size": len(data),
                "data": data,
            }
        except Exception as exc:
            return {"ok": False, "configured": True, "provider": "s3", "error": str(exc)}

    def list_objects(self, user_id: str, prefix: str = "", limit: int = 100) -> dict[str, Any]:
        if not self.configured:
            return {"ok": False, "configured": False, "provider": "s3", "error": "Amazon S3 artifacts are not configured (AGENT_S3_BUCKET)."}
        client, error = self._client()
        if client is None:
            return {"ok": False, "configured": False, "provider": "s3", "error": error}
        try:
            base = self._user_prefix(user_id)
            if prefix:
                base = self._key(user_id, prefix.strip("/"))
            response = client.list_objects_v2(Bucket=self.settings.s3_bucket, Prefix=base, MaxKeys=max(1, min(int(limit), 1000)))
            objects = [
                {
                    "key": item.get("Key"),
                    "size": item.get("Size"),
                    "last_modified": item.get("LastModified"),
                    "etag": str(item.get("ETag") or "").strip('"'),
                }
                for item in (response.get("Contents") or [])
            ]
            return {"ok": True, "configured": True, "provider": "s3", "bucket": self.settings.s3_bucket, "prefix": base, "objects": objects, "count": len(objects)}
        except Exception as exc:
            return {"ok": False, "configured": True, "provider": "s3", "error": str(exc)}

    def presign_get(self, user_id: str, key: str, expires_in: int | None = None) -> dict[str, Any]:
        if not self.configured:
            return {"ok": False, "configured": False, "provider": "s3", "error": "Amazon S3 artifacts are not configured (AGENT_S3_BUCKET)."}
        client, error = self._client()
        if client is None:
            return {"ok": False, "configured": False, "provider": "s3", "error": error}
        try:
            s3_key = self._key(user_id, key)
            seconds = int(expires_in or self.settings.s3_presign_seconds)
            url = client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.settings.s3_bucket, "Key": s3_key},
                ExpiresIn=max(60, min(seconds, 604800)),
            )
            return {"ok": True, "configured": True, "provider": "s3", "bucket": self.settings.s3_bucket, "key": s3_key, "url": url, "expires_in": seconds}
        except Exception as exc:
            return {"ok": False, "configured": True, "provider": "s3", "error": str(exc)}

    def delete(self, user_id: str, key: str) -> dict[str, Any]:
        if not self.configured:
            return {"ok": False, "configured": False, "provider": "s3", "error": "Amazon S3 artifacts are not configured (AGENT_S3_BUCKET)."}
        client, error = self._client()
        if client is None:
            return {"ok": False, "configured": False, "provider": "s3", "error": error}
        try:
            s3_key = self._key(user_id, key)
            client.delete_object(Bucket=self.settings.s3_bucket, Key=s3_key)
            return {"ok": True, "configured": True, "provider": "s3", "bucket": self.settings.s3_bucket, "key": s3_key, "deleted": True}
        except Exception as exc:
            return {"ok": False, "configured": True, "provider": "s3", "error": str(exc)}


class SageMakerAdapter:
    """Optional Amazon SageMaker AI real-time inference adapter (fail-open)."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    @property
    def configured(self) -> bool:
        return bool(self.settings.sagemaker_endpoint_name)

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.configured,
            "configured": self.configured,
            "endpoint_name": self.settings.sagemaker_endpoint_name or None,
            "region": self.settings.sagemaker_region or self.settings.aws_region,
            "note": "Set AGENT_SAGEMAKER_ENDPOINT_NAME to enable optional SageMaker AI inference.",
        }

    def predict(self, payload: Any, *, content_type: str = "application/json", accept: str = "application/json") -> dict[str, Any]:
        if not self.configured:
            return {"ok": False, "configured": False, "provider": "sagemaker", "error": "AGENT_SAGEMAKER_ENDPOINT_NAME is not configured."}
        client, error = _boto_client("sagemaker-runtime", self.settings.sagemaker_region or self.settings.aws_region)
        if client is None:
            return {"ok": False, "configured": False, "provider": "sagemaker", "error": error}
        try:
            body = payload if isinstance(payload, (bytes, bytearray)) else json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
            response = client.invoke_endpoint(
                EndpointName=self.settings.sagemaker_endpoint_name,
                ContentType=content_type,
                Accept=accept,
                Body=body,
            )
            raw = response.get("Body")
            raw_data = raw.read() if hasattr(raw, "read") else raw
            if isinstance(raw_data, bytes):
                raw_data = raw_data.decode("utf-8", errors="replace")
            try:
                prediction: Any = json.loads(raw_data) if raw_data else None
            except (ValueError, TypeError):
                prediction = raw_data
            return {
                "ok": True,
                "configured": True,
                "provider": "sagemaker",
                "endpoint_name": self.settings.sagemaker_endpoint_name,
                "prediction": prediction,
                "content_type": response.get("ContentType"),
                "invoked_production_variant": response.get("InvokedProductionVariant"),
            }
        except Exception as exc:
            return {"ok": False, "configured": True, "provider": "sagemaker", "error": str(exc)}


def aws_status(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    adapter = AgentCoreAdapter(settings)
    s3 = S3ArtifactStore(settings)
    sagemaker = SageMakerAdapter(settings)
    cognito_configured = bool(settings.cognito_user_pool_id and settings.cognito_app_client_id)
    return {
        "ok": True,
        "region": settings.aws_region,
        "bedrock": {
            "region": settings.bedrock_region,
            "model_id": settings.bedrock_model_id,
            "enabled": settings.bedrock_enabled,
            "provider_active": (settings.provider or "auto").lower() in {"auto", "bedrock"} and bool(settings.bedrock_enabled or settings.provider == "bedrock"),
        },
        "agentcore": adapter.status(),
        "lambda": {"ops_function_configured": bool(settings.ops_lambda_name), "region": settings.ops_lambda_region or settings.aws_region},
        "api_gateway": {"exposure": "AWS Lambda handler (Mangum) for API Gateway HTTP API", "handler": "handler.handler"},
        "ses": {"sender_configured": bool(settings.ses_sender), "region": settings.ses_region or settings.aws_region},
        "dynamodb": {
            "backend": settings.resolved_store_backend,
            "configured": bool(settings.dynamodb_table),
            "table": settings.dynamodb_table or None,
            "region": settings.dynamodb_region or settings.aws_region,
            "state_key": settings.dynamodb_state_key,
        },
        "rds": {
            "configured": bool(settings.rds_cluster_arn and settings.rds_secret_arn),
            "cluster_arn_configured": bool(settings.rds_cluster_arn),
            "secret_arn_configured": bool(settings.rds_secret_arn),
            "database": settings.rds_database,
            "region": settings.rds_region or settings.aws_region,
            "api": "rds-data",
        },
        "s3": {
            "configured": s3.configured,
            "bucket": settings.s3_bucket or None,
            "region": settings.s3_region or settings.aws_region,
            "prefix": settings.s3_prefix,
        },
        "cognito": {
            "configured": cognito_configured,
            "required": bool(settings.cognito_required),
            "region": settings.cognito_region or settings.aws_region,
            "user_pool_id": settings.cognito_user_pool_id or None,
            "app_client_id": settings.cognito_app_client_id or None,
        },
        "sagemaker": sagemaker.status(),
        "cloudwatch": {"observability": "structured-json-logs", "log_group": os.getenv("AWS_LAMBDA_LOG_GROUP_NAME") or None},
        "boto3_available": _boto_client("sts", settings.aws_region)[0] is not None,
        "credentials_present": bool(os.getenv("AWS_ACCESS_KEY_ID") or os.getenv("AWS_PROFILE") or os.getenv("AWS_CONTAINER_CREDENTIALS_RELATIVE_URI") or os.getenv("AWS_WEB_IDENTITY_TOKEN_FILE") or os.getenv("AWS_LAMBDA_FUNCTION_NAME")),
        "note": "All AWS integrations are optional and fail open; local heuristic mode remains available. The SAM template provisions API Gateway, Lambda, DynamoDB, S3, SES/IAM, and optional Bedrock/AgentCore/SageMaker/Cognito configuration.",
    }


__all__ = ["AgentCoreAdapter", "S3ArtifactStore", "SageMakerAdapter", "aws_status", "boto_client", "emit_observability", "invoke_ops_lambda", "send_email"]
