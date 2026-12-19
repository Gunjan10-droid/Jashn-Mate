from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Attachment(BaseModel):
    filename: str = "attachment"
    mime_type: str = "application/octet-stream"
    data_base64: str


class ChatRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=200)
    message: str = ""
    session_id: str | None = None
    attachments: list[Attachment] = Field(default_factory=list)
    timezone: str | None = None
    locale: str | None = None


class ToolCallTrace(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    ok: bool = True
    result: Any = None
    error: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    tool_calls: list[ToolCallTrace] = Field(default_factory=list)
    actions: list[dict[str, Any]] = Field(default_factory=list)
    attachments: list[dict[str, Any]] = Field(default_factory=list)


class ExtractResponse(BaseModel):
    draft: dict[str, Any]
    raw_text: str
    source: str
    warnings: list[str] = Field(default_factory=list)
    suggested_message: str = ""
    events: list[dict[str, Any]] = Field(default_factory=list)
