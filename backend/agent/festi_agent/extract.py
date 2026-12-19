from __future__ import annotations

import base64
import io
import mimetypes
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .llm import LLMProvider, ProviderError
from .parsing import parse_event_text
from .prompt import build_extract_prompt
from .utils import ensure_aware, human_dt, iso, now_in, parse_datetime, truncate

TEXT_MIME_PREFIXES = ("text/",)
TEXT_EXTENSIONS = {".txt", ".md", ".markdown", ".csv", ".json", ".log", ".yaml", ".yml", ".eml", ".html", ".htm", ".ics", ".xml"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".heic"}
AUDIO_EXTENSIONS = {".mp3", ".mp4", ".m4a", ".wav", ".ogg", ".opus", ".webm", ".aac", ".flac", ".amr"}
DOC_EXTENSIONS = {".pdf", ".docx"}


@dataclass
class AttachmentText:
    text: str = ""
    source: str = "text"
    warnings: list[str] = field(default_factory=list)


def decode_base64(data: str) -> bytes:
    if "," in data and data.strip().startswith("data:"):
        data = data.split(",", 1)[1]
    return base64.b64decode(data)


def guess_mime(filename: str, mime_type: str | None) -> str:
    if mime_type and mime_type != "application/octet-stream":
        return mime_type
    guessed, _ = mimetypes.guess_type(filename or "")
    return guessed or mime_type or "application/octet-stream"


def _extension(filename: str) -> str:
    match = re.search(r"\.[A-Za-z0-9]+$", filename or "")
    return match.group(0).lower() if match else ""


def _parse_ics(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n[ \t]", "", text)
    events = re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, flags=re.DOTALL)
    if not events:
        return text
    chunks = []
    for block in events:
        fields: dict[str, str] = {}
        for line in block.split("\n"):
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            key = key.split(";")[0].upper()
            if key in {"SUMMARY", "DTSTART", "DTEND", "LOCATION", "DESCRIPTION", "ORGANIZER"}:
                fields[key] = value.strip()
        parts = []
        for key in ("SUMMARY", "DTSTART", "DTEND", "LOCATION", "ORGANIZER", "DESCRIPTION"):
            if key in fields:
                value = fields[key]
                if key in {"DTSTART", "DTEND"}:
                    value = _ics_datetime(value)
                parts.append(f"{key.title()}: {value}")
        if parts:
            chunks.append("\n".join(parts))
    return "\n\n".join(chunks)


def _ics_datetime(value: str) -> str:
    match = re.fullmatch(r"(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})?(Z)?)?", value.strip())
    if not match:
        return value
    year, month, day, hour, minute, second, zulu = match.groups()
    if hour is None:
        return f"{year}-{month}-{day}"
    base = f"{year}-{month}-{day}T{hour}:{minute}:{second or '00'}"
    return base + "+00:00" if zulu else base


def extract_text(
    filename: str,
    mime_type: str | None,
    data: bytes,
    provider: LLMProvider | None = None,
    max_chars: int = 20000,
) -> AttachmentText:
    name = filename or "attachment"
    mime = guess_mime(name, mime_type)
    ext = _extension(name)
    result = AttachmentText()

    def done(text: str, source: str, warning: str | None = None) -> AttachmentText:
        result.text = truncate((text or "").strip(), max_chars)
        result.source = source
        if warning:
            result.warnings.append(warning)
        if not result.text and not result.warnings:
            result.warnings.append("No readable text was found in this file.")
        return result

    if mime.startswith(TEXT_MIME_PREFIXES) or ext in TEXT_EXTENSIONS:
        text = data.decode("utf-8", errors="replace")
        if ext == ".ics" or "calendar" in mime:
            text = _parse_ics(text)
            result.source = "calendar"
        elif ext in {".html", ".htm"}:
            text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", text, flags=re.DOTALL | re.IGNORECASE)
            text = re.sub(r"<[^>]+>", " ", text)
            text = re.sub(r"\s+", " ", text)
            result.source = "html"
        else:
            result.source = "text"
        if ext == ".json":
            try:
                import json
                text = json.dumps(json.loads(text), ensure_ascii=False, indent=2)
            except ValueError:
                pass
        return done(text, result.source)

    if ext == ".pdf" or mime == "application/pdf":
        try:
            from pypdf import PdfReader  # type: ignore
        except ImportError:
            result.warnings.append("PDF support is not installed. Add pypdf to requirements or paste the text.")
            return result
        try:
            reader = PdfReader(io.BytesIO(data))
            pages = []
            for page in reader.pages[:20]:
                pages.append(page.extract_text() or "")
            text = "\n".join(pages)
            if not text.strip():
                result.warnings.append("This PDF looks scanned or image-only; OCR/vision is needed to read it.")
                return result
            return done(text, "pdf")
        except Exception as exc:
            result.warnings.append(f"Could not read the PDF: {exc}")
            return result

    if ext == ".docx" or mime in {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }:
        try:
            import docx  # type: ignore
        except ImportError:
            result.warnings.append("DOCX support is not installed. Add python-docx or paste the text.")
            return result
        try:
            document = docx.Document(io.BytesIO(data))
            text = "\n".join(paragraph.text for paragraph in document.paragraphs if paragraph.text.strip())
            return done(text, "docx")
        except Exception as exc:
            result.warnings.append(f"Could not read the DOCX file: {exc}")
            return result

    is_image = mime.startswith("image/") or ext in IMAGE_EXTENSIONS
    is_audio = mime.startswith("audio/") or mime.startswith("video/") or ext in AUDIO_EXTENSIONS

    if is_image:
        if provider is not None and provider.supports_vision:
            try:
                text = provider.describe_image(data, mime)
                return done(text, "image", None)
            except ProviderError as exc:
                result.warnings.append(str(exc))
                return result
        result.warnings.append(
            "Image received, but no vision model is configured. Set AGENT_OPENAI_API_KEY (or Bedrock) to read it."
        )
        return result

    if is_audio:
        if provider is not None and provider.supports_audio:
            try:
                text = provider.transcribe(data, name, mime)
                return done(text, "audio", None)
            except ProviderError as exc:
                result.warnings.append(str(exc))
                return result
        result.warnings.append(
            "Audio received, but no speech-to-text provider is configured. Set AGENT_PROVIDER=openai with "
            "AGENT_OPENAI_API_KEY to transcribe audio."
        )
        return result

    result.warnings.append(f"Unsupported file type '{ext or mime}'. Supported: text, PDF, DOCX, ICS, images, audio.")
    return result


def normalize_event_draft(
    raw: dict[str, Any] | None,
    text: str = "",
    now: datetime | None = None,
    tz_name: str | None = None,
) -> dict[str, Any]:
    """Validate and normalise a model/offline draft into a stable event shape."""
    now = ensure_aware(now, tz_name) if now else now_in(tz_name)
    tz_name = tz_name or str(now.tzinfo)
    offline = parse_event_text(text, now=now, tz_name=tz_name) if text else {}
    raw = raw or {}
    draft: dict[str, Any] = {}
    draft["title"] = str(raw.get("title") or offline.get("title") or "").strip() or "Untitled event"
    start_value = raw.get("start") or offline.get("start")
    end_value = raw.get("end") or offline.get("end")
    start_dt = parse_datetime(start_value, tz_name, now=now) if start_value else None
    end_dt = parse_datetime(end_value, tz_name, now=now) if end_value else None
    if start_dt and not end_dt:
        if raw.get("all_day") or offline.get("all_day"):
            from datetime import timedelta
            end_dt = start_dt + timedelta(days=1)
        else:
            from datetime import timedelta
            end_dt = start_dt + timedelta(hours=1)
    draft["start"] = iso(start_dt) if start_dt else None
    draft["end"] = iso(end_dt) if end_dt else None
    draft["all_day"] = bool(raw.get("all_day", offline.get("all_day", False)))
    location = raw.get("location") if raw.get("location") else offline.get("location") or {}
    if isinstance(location, str):
        location = {"name": location, "address": location}
    draft["location"] = location or {}
    draft["description"] = str(raw.get("description") or offline.get("description") or "").strip()[:600]
    draft["category"] = str(raw.get("category") or offline.get("category") or "invited")
    attendees = raw.get("attendees")
    draft["attendees"] = attendees if isinstance(attendees, list) else []
    draft["raw_notes"] = str(raw.get("raw_notes") or "").strip()[:400]
    try:
        confidence = float(raw.get("confidence", offline.get("confidence", 0.4)))
    except (TypeError, ValueError):
        confidence = 0.4
    if start_dt is None:
        confidence = min(confidence, 0.35)
    draft["confidence"] = round(max(0.0, min(1.0, confidence)), 2)
    missing: list[str] = []
    if not draft["title"] or draft["title"] == "Untitled event":
        missing.append("title")
    if not draft["start"]:
        missing.append("start")
    if not draft["location"]:
        missing.append("location")
    draft["missing_fields"] = missing
    return draft


def structure_event(
    text: str,
    provider: LLMProvider | None = None,
    hint: str = "",
    now: datetime | None = None,
    tz_name: str | None = None,
) -> dict[str, Any]:
    """Turn raw text into a structured event draft, using the model when available."""
    now = ensure_aware(now, tz_name) if now else now_in(tz_name)
    text = (text or "").strip()
    if not text:
        return normalize_event_draft(None, "", now=now, tz_name=tz_name)
    raw: dict[str, Any] | None = None
    if provider is not None:
        user = (
            f"Current date/time: {human_dt(now, tz_name)}\n"
            f"Timezone: {tz_name or 'Asia/Kolkata'}\n\n"
            f"DOCUMENT:\n{truncate(text, 18000)}"
        )
        try:
            raw = provider.extract_json(build_extract_prompt(hint), user)
        except Exception:
            raw = None
    return normalize_event_draft(raw, text, now=now, tz_name=tz_name)


def extract_from_attachment(
    filename: str,
    mime_type: str | None,
    data: bytes,
    provider: LLMProvider | None = None,
) -> AttachmentText:
    return extract_text(filename, mime_type, data, provider=provider)
