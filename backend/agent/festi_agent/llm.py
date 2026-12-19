from __future__ import annotations

import base64
import json
import mimetypes
import os
import time as time_module
from dataclasses import dataclass, field
from typing import Any

import httpx

from .config import Settings
from .utils import json_from_text

DEFAULT_SYSTEM = "You are a helpful planning assistant."


class ProviderError(RuntimeError):
    """Raised when the configured language model cannot be reached."""


@dataclass
class LLMResponse:
    content: str | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


class LLMProvider:
    name = "base"
    supports_vision = False
    supports_audio = False

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        raise NotImplementedError

    def extract_json(self, system: str, user: str) -> dict[str, Any] | None:
        response = self.chat(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            [],
        )
        parsed = json_from_text(response.content or "")
        return parsed if isinstance(parsed, dict) else None

    def describe_image(self, data: bytes, mime_type: str) -> str:
        raise ProviderError("This model provider cannot read images. Configure a vision-capable provider.")

    def transcribe(self, data: bytes, filename: str, mime_type: str) -> str:
        raise ProviderError("This model provider cannot transcribe audio. Configure a speech-to-text provider.")

    def complete_text(self, system: str, user: str) -> str:
        response = self.chat(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            [],
        )
        return response.content or ""


# --------------------------------------------------------------------------- OpenAI
class OpenAIProvider(LLMProvider):
    name = "openai"
    supports_vision = True
    supports_audio = True

    def __init__(self, settings: Settings):
        if not settings.openai_api_key:
            raise ProviderError("AGENT_OPENAI_API_KEY is not set.")
        self.settings = settings
        self.api_key = settings.openai_api_key
        self.base_url = settings.openai_base_url.rstrip("/")
        self.model = settings.openai_model
        self.vision_model = settings.openai_vision_model or settings.openai_model
        self.transcribe_model = settings.openai_transcribe_model

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def _post(self, path: str, payload: dict[str, Any], timeout: float = 60.0) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                response = httpx.post(url, headers=self._headers(), json=payload, timeout=timeout)
                if response.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                    time_module.sleep(1.5 * (attempt + 1))
                    continue
                if response.status_code >= 400:
                    detail = response.text[:500]
                    raise ProviderError(f"Model API error {response.status_code}: {detail}")
                return response.json()
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt < 2:
                    time_module.sleep(1.5 * (attempt + 1))
                    continue
                raise ProviderError(f"Could not reach the model API: {exc}") from exc
        raise ProviderError(f"Could not reach the model API: {last_error}")

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.4,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        data = self._post("/chat/completions", payload)
        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(f"Unexpected model response: {str(data)[:300]}") from exc
        tool_calls = []
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            arguments = function.get("arguments") or "{}"
            if not isinstance(arguments, str):
                arguments = json.dumps(arguments)
            tool_calls.append(
                {
                    "id": call.get("id") or f"call_{len(tool_calls)}",
                    "type": "function",
                    "function": {"name": function.get("name", ""), "arguments": arguments},
                }
            )
        return LLMResponse(content=message.get("content"), tool_calls=tool_calls)

    def extract_json(self, system: str, user: str) -> dict[str, Any] | None:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        try:
            data = self._post("/chat/completions", payload)
            content = data["choices"][0]["message"].get("content") or ""
        except (ProviderError, KeyError, IndexError, TypeError):
            return None
        parsed = json_from_text(content)
        return parsed if isinstance(parsed, dict) else None

    def describe_image(self, data: bytes, mime_type: str) -> str:
        encoded = base64.b64encode(data).decode("ascii")
        payload = {
            "model": self.vision_model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Read this image for a calendar/event assistant. Extract all event details: "
                                "title, date, time, venue, host, dress code, RSVP and any notes. "
                                "Return plain text, quoting what is visible and noting anything unclear."
                            ),
                        },
                        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{encoded}"}},
                    ],
                }
            ],
            "temperature": 0.1,
        }
        response = self._post("/chat/completions", payload, timeout=90.0)
        return response["choices"][0]["message"].get("content") or ""

    def transcribe(self, data: bytes, filename: str, mime_type: str) -> str:
        url = f"{self.base_url}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        files = {"file": (filename or "audio.m4a", data, mime_type or "application/octet-stream")}
        form = {"model": self.transcribe_model, "response_format": "json"}
        try:
            response = httpx.post(url, headers=headers, files=files, data=form, timeout=120.0)
        except httpx.HTTPError as exc:
            raise ProviderError(f"Could not reach the transcription API: {exc}") from exc
        if response.status_code >= 400:
            raise ProviderError(f"Transcription API error {response.status_code}: {response.text[:400]}")
        payload = response.json()
        return payload.get("text") or ""


# -------------------------------------------------------------------------- Bedrock
class BedrockProvider(LLMProvider):
    name = "bedrock"
    supports_vision = True
    supports_audio = False

    def __init__(self, settings: Settings):
        self.settings = settings
        self.model_id = settings.bedrock_model_id
        try:
            import boto3  # type: ignore
        except ImportError as exc:
            raise ProviderError("boto3 is required for the Bedrock provider. Install backend/agent/requirements.txt.") from exc
        self.client = boto3.client("bedrock-runtime", region_name=settings.bedrock_region)

    @staticmethod
    def _local_id(identifier: str) -> str:
        cleaned = "".join(ch for ch in str(identifier or "") if ch.isalnum() or ch in "_-")
        return (cleaned or "call")[:64]

    def _to_bedrock(self, messages: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
        system: list[dict[str, str]] = []
        converted: list[dict[str, Any]] = []
        for message in messages:
            role = message.get("role")
            if role == "system":
                if message.get("content"):
                    system.append({"text": str(message["content"])})
                continue
            if role == "user":
                content = message.get("content")
                blocks = content if isinstance(content, list) else [{"text": str(content or "")}]
                converted.append({"role": "user", "content": blocks})
                continue
            if role == "assistant":
                blocks: list[dict[str, Any]] = []
                if message.get("content"):
                    blocks.append({"text": str(message["content"])})
                for call in message.get("tool_calls") or []:
                    function = call.get("function") or {}
                    arguments = function.get("arguments") or "{}"
                    try:
                        input_data = json.loads(arguments) if isinstance(arguments, str) else arguments
                    except ValueError:
                        input_data = {}
                    blocks.append(
                        {
                            "toolUse": {
                                "toolUseId": call.get("id") or self._local_id(function.get("name", "")),
                                "name": function.get("name", ""),
                                "input": input_data,
                            }
                        }
                    )
                if blocks:
                    converted.append({"role": "assistant", "content": blocks})
                continue
            if role == "tool":
                converted.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "toolResult": {
                                    "toolUseId": message.get("tool_call_id") or message.get("name") or "tool",
                                    "content": [{"text": str(message.get("content") or "")}],
                                }
                            }
                        ],
                    }
                )
                continue
        # Merge adjacent same-role messages (Bedrock expects alternating turns).
        merged: list[dict[str, Any]] = []
        for message in converted:
            if merged and merged[-1]["role"] == message["role"]:
                merged[-1]["content"].extend(message["content"])
            else:
                merged.append(message)
        return merged, system

    def _tool_config(self, tools: list[dict[str, Any]]) -> dict[str, Any] | None:
        specs = []
        for tool in tools:
            function = tool.get("function") or tool
            specs.append(
                {
                    "toolSpec": {
                        "name": function.get("name", ""),
                        "description": function.get("description", ""),
                        "inputSchema": {"json": function.get("parameters") or {"type": "object", "properties": {}}},
                    }
                }
            )
        if not specs:
            return None
        return {"tools": specs, "toolChoice": {"auto": {}}}

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        bedrock_messages, system = self._to_bedrock(messages)
        kwargs: dict[str, Any] = {
            "modelId": self.model_id,
            "messages": bedrock_messages,
            "inferenceConfig": {"maxTokens": 2048, "temperature": 0.4},
        }
        if system:
            kwargs["system"] = system
        tool_config = self._tool_config(tools)
        if tool_config:
            kwargs["toolConfig"] = tool_config
        try:
            response = self.client.converse(**kwargs)
        except Exception as exc:
            raise ProviderError(f"Bedrock error: {exc}") from exc
        output = response.get("output", {}).get("message", {})
        content_text: list[str] = []
        tool_calls: list[dict[str, Any]] = []
        for block in output.get("content", []) or []:
            if "text" in block:
                content_text.append(block["text"])
            elif "toolUse" in block:
                tool_use = block["toolUse"]
                tool_calls.append(
                    {
                        "id": self._local_id(tool_use.get("toolUseId") or tool_use.get("name", "")),
                        "type": "function",
                        "function": {
                            "name": tool_use.get("name", ""),
                            "arguments": json.dumps(tool_use.get("input") or {}),
                        },
                    }
                )
        return LLMResponse(content="".join(content_text) or None, tool_calls=tool_calls)

    def extract_json(self, system: str, user: str) -> dict[str, Any] | None:
        try:
            response = self.client.converse(
                modelId=self.model_id,
                system=[{"text": system}],
                messages=[{"role": "user", "content": [{"text": user}]}],
                inferenceConfig={"maxTokens": 1200, "temperature": 0.1},
            )
        except Exception:
            return None
        content = "".join(block.get("text", "") for block in response.get("output", {}).get("message", {}).get("content", []))
        parsed = json_from_text(content)
        return parsed if isinstance(parsed, dict) else None

    def describe_image(self, data: bytes, mime_type: str) -> str:
        extension = mimetypes.guess_extension(mime_type or "image/png") or ".png"
        format_name = extension.lstrip(".").lower()
        format_name = {"jpg": "jpeg"}.get(format_name, format_name)
        if format_name not in {"png", "jpeg", "webp", "gif"}:
            format_name = "png"
        try:
            response = self.client.converse(
                modelId=self.model_id,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"image": {"format": format_name, "source": {"bytes": data}}},
                            {
                                "text": (
                                    "Read this image for a calendar/event assistant. Extract all event details: "
                                    "title, date, time, venue, host, dress code, RSVP and any notes. "
                                    "Return plain text and note anything unclear."
                                )
                            },
                        ],
                    }
                ],
                inferenceConfig={"maxTokens": 1200, "temperature": 0.1},
            )
        except Exception as exc:
            raise ProviderError(f"Bedrock vision error: {exc}") from exc
        blocks = response.get("output", {}).get("message", {}).get("content", [])
        return "".join(block.get("text", "") for block in blocks)

    def transcribe(self, data: bytes, filename: str, mime_type: str) -> str:
        raise ProviderError(
            "The Bedrock provider here does not transcribe audio. Set AGENT_PROVIDER=openai for audio files, "
            "or send the audio through a speech-to-text service first."
        )


def build_provider(settings: Settings) -> LLMProvider | None:
    choice = settings.resolved_provider()
    if choice == "heuristic":
        return None
    if choice in {"openai", "openai_compatible", "openai-compatible"}:
        return OpenAIProvider(settings)
    if choice == "bedrock":
        return BedrockProvider(settings)
    raise ProviderError(f"Unknown provider '{choice}'. Use auto, openai, bedrock or heuristic.")


def provider_status(settings: Settings) -> dict[str, Any]:
    choice = settings.resolved_provider()
    return {
        "provider": choice,
        "configured_provider": settings.provider,
        "model": settings.openai_model if choice == "openai" else settings.bedrock_model_id if choice == "bedrock" else None,
        "vision": choice in {"openai", "bedrock"},
        "audio_transcription": choice == "openai",
    }
