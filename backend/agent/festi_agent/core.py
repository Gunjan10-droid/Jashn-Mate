from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .actions import collect_actions
from .aws_services import AgentCoreAdapter, aws_status, emit_observability
from .config import Settings, get_settings
from .extract import decode_base64, extract_text, structure_event
from .heuristic import HeuristicAgent
from .llm import LLMProvider, ProviderError, build_provider
from .models import Attachment, ChatRequest, ChatResponse, ExtractResponse, ToolCallTrace
from .prompt import build_extract_prompt, build_system_prompt
from .store import Store, build_store
from .tools import ToolContext, ToolRegistry
from .utils import ensure_aware, iso, now_in, safe_json_loads, truncate

MUTATING_TOOLS = {
    "create_event", "update_event", "delete_event", "create_recurring_event", "manage_recurring_series",
    "bulk_create_events", "create_plan", "update_plan", "delete_plan",
    "create_reminder", "schedule_reminders", "manage_reminder", "mark_festival",
    "manage_guests", "update_rsvp", "checkin_guest", "send_invitations",
    "manage_tasks", "manage_gifts", "manage_shopping", "manage_expenses",
    "manage_preferences", "manage_memory", "post_event_report",
}


@dataclass
class AgentResult:
    reply: str
    trace: list[dict[str, Any]]
    actions: list[dict[str, Any]]


class FestiAgent:
    """The FestiSync AI agent: tool-calling, sessions and attachment extraction."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.store: Store = build_store(self.settings.store_path or None, settings=self.settings)
        self.tools = ToolRegistry()
        self.provider: LLMProvider | None
        self.provider_error: str | None = None
        try:
            self.provider = build_provider(self.settings)
        except ProviderError as exc:
            # Keep the API usable: offline heuristic mode takes over and health reports why.
            self.provider = None
            self.provider_error = str(exc)

    # ------------------------------------------------------------------ helpers
    def _provider_name(self) -> str:
        return self.provider.name if self.provider else "heuristic"

    def _context(self, user_id: str, session_id: str, tz_name: str | None) -> ToolContext:
        tz = tz_name or self.settings.timezone
        return ToolContext(
            store=self.store,
            user_id=user_id,
            session_id=session_id,
            timezone=tz,
            now=now_in(tz),
            provider=self.provider,
            currency=self.settings.currency,
            osrm_base_url=self.settings.osrm_base_url,
        )

    def _process_attachments(self, attachments: list[Attachment]) -> tuple[str, list[dict[str, Any]]]:
        blocks: list[str] = []
        info: list[dict[str, Any]] = []
        for attachment in attachments:
            filename = attachment.filename or "attachment"
            try:
                data = decode_base64(attachment.data_base64)
            except Exception as exc:
                info.append({"filename": filename, "source": "error", "warnings": [f"Could not decode file: {exc}"], "chars": 0})
                blocks.append(f"[Attachment: {filename} could not be decoded: {exc}]")
                continue
            if len(data) > self.settings.max_upload_bytes:
                warning = f"File is larger than the {self.settings.max_upload_mb} MB limit."
                info.append({"filename": filename, "source": "error", "warnings": [warning], "chars": 0})
                blocks.append(f"[Attachment: {filename} skipped. {warning}]")
                continue
            extracted = extract_text(filename, attachment.mime_type, data, provider=self.provider)
            warnings = list(extracted.warnings)
            info.append({
                "filename": filename,
                "mime_type": attachment.mime_type,
                "source": extracted.source,
                "chars": len(extracted.text),
                "warnings": warnings,
            })
            if extracted.text:
                block = f"[Attachment: {filename} | type: {extracted.source}]\n{extracted.text}"
                if warnings:
                    block += "\n[Notes: " + " ".join(warnings) + "]"
                blocks.append(block)
            elif warnings:
                blocks.append(f"[Attachment: {filename} could not be read: {' '.join(warnings)}]")
            else:
                blocks.append(f"[Attachment: {filename} had no readable text.]")
        return "\n\n".join(blocks), info

    def _trim_history(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        limit = max(4, int(self.settings.history_limit))
        trimmed = messages[-limit:]
        while trimmed and trimmed[0].get("role") != "user":
            trimmed.pop(0)
        return trimmed

    # --------------------------------------------------------------------- chat
    def chat(self, request: ChatRequest) -> ChatResponse:
        session_id = request.session_id or uuid.uuid4().hex
        tz_name = request.timezone or self.settings.timezone
        ctx = self._context(request.user_id, session_id, tz_name)
        attachment_block, attachment_info = self._process_attachments(request.attachments)
        message = (request.message or "").strip()
        parts = []
        if message:
            parts.append(message)
        if attachment_block:
            parts.append(attachment_block)
        content = "\n\n".join(parts).strip()
        if not content:
            return ChatResponse(
                session_id=session_id,
                reply="Send me a message or attach an invitation (text, PDF, image or audio) and I'll take it from there.",
                tool_calls=[],
                actions=[],
                attachments=attachment_info,
            )
        if not message and attachment_info and not any(info.get("chars") for info in attachment_info):
            notes = []
            for info in attachment_info:
                for warning in info.get("warnings") or []:
                    notes.append(f"{info.get('filename')}: {warning}")
            reply = "\n".join(notes) or "I couldn't read that attachment. Paste the details as text and I'll add them."
            return ChatResponse(session_id=session_id, reply=reply, tool_calls=[], actions=[], attachments=attachment_info)

        user_message = {"role": "user", "content": truncate(content, 24000)}
        self.store.append_session_messages(session_id, request.user_id, [user_message])
        adapter = AgentCoreAdapter(self.settings)
        memory_result = adapter.recall_memories(request.user_id, message or content, session_id=session_id, limit=6) if adapter.configured else {"ok": True, "configured": False, "records": []}
        memory_records = memory_result.get("records") if isinstance(memory_result, dict) and memory_result.get("ok") else []
        emit_observability("chat_start", {"provider": self._provider_name(), "has_attachments": bool(request.attachments), "agentcore_memory": bool(memory_result.get("configured"))}, session_id=session_id, user_id=request.user_id)

        result: AgentResult
        if self.provider is None:
            result = HeuristicAgent(self.store, self.tools, self.settings).run(
                ctx, truncate(content, 24000), typed_message=message, has_attachments=bool(request.attachments)
            )
        else:
            try:
                result = self._run_tool_loop(ctx, session_id, request.user_id, truncate(content, 24000), memory_records=memory_records)
            except ProviderError as exc:
                # Model outage: keep the user moving with the deterministic agent.
                fallback = HeuristicAgent(self.store, self.tools, self.settings).run(
                    ctx, truncate(content, 24000), typed_message=message, has_attachments=bool(request.attachments)
                )
                prefix = "The AI model was unavailable, so I used the built-in planner. " if not fallback.trace else ""
                result = AgentResult(reply=prefix + fallback.reply, trace=fallback.trace, actions=fallback.actions)

        unread = [info for info in attachment_info if not info.get("chars") and info.get("warnings")]
        if unread and all(not info.get("chars") for info in attachment_info):
            notes = "\n".join(
                f"{info.get('filename')}: {warning}" for info in unread for warning in (info.get("warnings") or [])
            )
            if notes:
                result = AgentResult(reply=notes + "\n\n" + result.reply, trace=result.trace, actions=result.actions)

        final_message = {"role": "assistant", "content": result.reply}
        self.store.append_session_messages(session_id, request.user_id, [final_message])
        if adapter.configured and memory_records is not None:
            try:
                adapter.save_memory(request.user_id, session_id, [{"role": "user", "content": message or content[:500]}, {"role": "assistant", "content": result.reply[:500]}])
            except Exception:
                pass
        emit_observability("chat_complete", {"provider": self._provider_name(), "tool_calls": len(result.trace), "actions": len(result.actions), "tools": [entry.get("name") for entry in result.trace]}, session_id=session_id, user_id=request.user_id)
        return ChatResponse(
            session_id=session_id,
            reply=result.reply,
            tool_calls=[ToolCallTrace(**entry) for entry in result.trace],
            actions=result.actions,
            attachments=attachment_info,
        )

    def _run_tool_loop(self, ctx: ToolContext, session_id: str, user_id: str, content: str, memory_records: list[dict[str, Any]] | None = None) -> AgentResult:
        assert self.provider is not None
        history = self.store.get_session_messages(session_id, user_id)
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": build_system_prompt(ctx.timezone, self.settings.currency, ctx.now)}
        ]
        if memory_records:
            memory_lines = []
            for record in memory_records[:6]:
                if isinstance(record, dict):
                    text = record.get("content") if isinstance(record.get("content"), str) else json.dumps(record.get("content", record), ensure_ascii=False, default=str)
                else:
                    text = str(record)
                memory_lines.append(f"- {text[:400]}")
            if memory_lines:
                messages.append({"role": "system", "content": "Long-term memories recalled from Bedrock AgentCore (use only when relevant): " + " | ".join(memory_lines)})
        messages += self._trim_history(history)
        trace: list[dict[str, Any]] = []
        actions: list[dict[str, Any]] = []
        reply = ""
        tools_spec = self.tools.openai_specs()
        max_steps = max(1, int(self.settings.max_tool_steps))

        for _ in range(max_steps):
            response = self.provider.chat(messages, tools_spec)
            if response.tool_calls:
                assistant_message = {
                    "role": "assistant",
                    "content": response.content or None,
                    "tool_calls": response.tool_calls,
                }
                messages.append(assistant_message)
                self.store.append_session_messages(session_id, user_id, [assistant_message])
                for call in response.tool_calls:
                    function = call.get("function") or {}
                    name = function.get("name", "")
                    raw_arguments = function.get("arguments") or "{}"
                    parsed_arguments = safe_json_loads(raw_arguments, {})
                    if not isinstance(parsed_arguments, dict):
                        parsed_arguments = {}
                    result = self.tools.call(name, raw_arguments, ctx)
                    ok = bool(result.get("ok", True))
                    trace_entry: dict[str, Any] = {
                        "name": name,
                        "arguments": parsed_arguments,
                        "ok": ok,
                        "result": result if ok else None,
                        "error": result.get("error") if not ok else None,
                    }
                    trace.append(trace_entry)
                    if ok:
                        actions.extend(collect_actions(name, result))
                    tool_message = {
                        "role": "tool",
                        "tool_call_id": call.get("id") or name,
                        "name": name,
                        "content": json.dumps(result, ensure_ascii=False, default=str),
                    }
                    messages.append(tool_message)
                    self.store.append_session_messages(session_id, user_id, [tool_message])
                continue
            reply = (response.content or "").strip()
            break
        else:
            reply = (
                "I made several tool calls but hit my step limit before wrapping up. "
                "Tell me to continue and I'll pick up from here."
            )
        if not reply:
            reply = "Done." if trace else "I'm not sure how to help with that yet. Tell me about an event or ask me to plan one."
        return AgentResult(reply=reply, trace=trace, actions=actions)

    # ------------------------------------------------------------------ extract
    def extract(
        self,
        filename: str,
        mime_type: str | None,
        data: bytes,
        hint: str = "",
        timezone: str | None = None,
    ) -> ExtractResponse:
        tz_name = timezone or self.settings.timezone
        now = now_in(tz_name)
        if len(data) > self.settings.max_upload_bytes:
            return ExtractResponse(
                draft={"missing_fields": ["title", "start"], "title": None, "start": None},
                raw_text="",
                source="error",
                warnings=[f"File is larger than the {self.settings.max_upload_mb} MB limit."],
                suggested_message="",
            )
        extracted = extract_text(filename, mime_type, data, provider=self.provider)
        draft = structure_event(extracted.text, provider=self.provider, hint=hint, now=now, tz_name=tz_name)
        events: list[dict[str, Any]] = []
        try:
            from .domain_documents import split_event_sections

            sections = split_event_sections(extracted.text)
            if len(sections) > 1:
                for section in sections[:30]:
                    if not section.strip():
                        continue
                    item = structure_event(section, provider=self.provider, hint=hint, now=now, tz_name=tz_name)
                    events.append({**item, "source_text": truncate(section, 1000)})
                if events:
                    draft = events[0]
            else:
                events = [draft]
        except Exception:
            events = [draft]
        suggested = _suggested_chat_message(draft)
        return ExtractResponse(
            draft=draft,
            raw_text=truncate(extracted.text, 12000),
            source=extracted.source,
            warnings=extracted.warnings,
            suggested_message=suggested,
            events=events,
        )

    # ----------------------------------------------------------------- sessions
    def get_session(self, session_id: str, user_id: str) -> dict[str, Any] | None:
        return self.store.get_session(session_id, user_id)

    def reset_session(self, session_id: str, user_id: str) -> bool:
        return self.store.reset_session(session_id, user_id)

    def status(self) -> dict[str, Any]:
        from .llm import provider_status

        info = provider_status(self.settings)
        info["active_provider"] = self._provider_name()
        info["provider_error"] = self.provider_error
        info["tool_count"] = len(self.tools.names())
        info["store"] = self.settings.resolved_store_backend
        try:
            aws = aws_status(self.settings)
            info["aws"] = {
                "region": self.settings.aws_region,
                "bedrock_configured": bool(self.settings.bedrock_enabled or self.settings.bedrock_model_id),
                "agentcore": AgentCoreAdapter(self.settings).status(),
                "lambda_worker_configured": bool(self.settings.ops_lambda_name),
                "ses_configured": bool(self.settings.ses_sender),
                "dynamodb_configured": bool(aws.get("dynamodb", {}).get("configured")),
                "rds_configured": bool(aws.get("rds", {}).get("configured")),
                "s3_configured": bool(aws.get("s3", {}).get("configured")),
                "cognito_configured": bool(aws.get("cognito", {}).get("configured")),
                "sagemaker_configured": bool(aws.get("sagemaker", {}).get("configured")),
            }
            info["boto3_available"] = bool(aws.get("boto3_available"))
            if hasattr(self.store, "backend_status"):
                info["store_status"] = self.store.backend_status()
        except Exception:
            info["aws"] = {"configured": False}
        return info


def _suggested_chat_message(draft: dict[str, Any]) -> str:
    title = draft.get("title")
    start = draft.get("start")
    if title and title != "Untitled event" and start:
        return f"Add this event: {title} on {start}."
    if title and title != "Untitled event":
        return f"Add this event: {title}. I'll share the date/time."
    return "I've shared an invitation. Please extract the event details and add it to my calendar."
