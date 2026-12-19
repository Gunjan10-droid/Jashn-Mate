from __future__ import annotations

import re
from typing import Any

from .domain_common import ToolContext, human_dt, iso, location_name, parse_bool, parse_datetime, require
from .extract import normalize_event_draft
from .travel import detect_conflicts as detect_conflicts_core
from .utils import extract_date, extract_time, parse_budget, parse_headcount, truncate


def split_event_sections(text: str) -> list[str]:
    """Split a message/attachment into likely event sections while preserving order."""
    content = (text or "").strip()
    if not content:
        return []
    # ICS extracts contain Summary: blocks separated by blank lines.
    summary_blocks = re.split(r"\n\s*\n+(?=(?:summary|title)\s*:)", content, flags=re.IGNORECASE)
    if len(summary_blocks) > 1:
        return [block.strip() for block in summary_blocks if block.strip()]
    # Numbered or bulleted invitation lists.
    list_blocks = re.split(r"(?:\n|\s+)(?=\s*(?:\d{1,2}[\).:]|[-*•])\s+)", content)
    candidates = [re.sub(r"^\s*(?:\d{1,2}[\).:]|[-*•])\s+", "", block).strip() for block in list_blocks if block.strip()]
    candidates = [block for block in candidates if block]
    if len(candidates) > 1 and sum(1 for block in candidates if _looks_like_event(block)) >= 2:
        return candidates
    # Paragraphs separated by blank lines.
    paragraphs = [block.strip() for block in re.split(r"\n\s*\n+", content) if block.strip()]
    event_paragraphs = [block for block in paragraphs if _looks_like_event(block)]
    if len(paragraphs) > 1 and len(event_paragraphs) >= 2:
        return paragraphs
    # Multiple "Summary:" or "Event:" lines in one block.
    marker_blocks = re.split(r"\n(?=(?:summary|title|event)\s*:)", content, flags=re.IGNORECASE)
    if len(marker_blocks) > 1 and sum(1 for block in marker_blocks if _looks_like_event(block)) >= 2:
        return [block.strip() for block in marker_blocks if block.strip()]
    return [content]


def _looks_like_event(block: str) -> bool:
    lower = block.lower()
    if any(marker in lower for marker in ("summary:", "dtstart", "venue:", "rsvp", "you're invited", "you are invited", "invitation")):
        return True
    has_when = bool(re.search(r"\b(?:today|tomorrow|tonight|next\s+\w+|monday|tuesday|wednesday|thursday|friday|saturday|sunday|jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|\d{1,2}[/-]\d{1,2})\b", lower))
    has_time = bool(re.search(r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b|\b\d{1,2}:\d{2}\b", lower))
    return has_when or has_time


def extract_multiple_events(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    require(args, "text")
    text = str(args["text"])
    sections = split_event_sections(text)
    drafts: list[dict[str, Any]] = []
    for index, section in enumerate(sections[:30]):
        draft = normalize_event_draft(None, section, now=ctx.now, tz_name=ctx.timezone)
        if draft.get("start") or draft.get("title") != "Untitled event" or _looks_like_event(section):
            draft["source_text"] = truncate(section, 1500)
            draft["index"] = index
            drafts.append(draft)
    if not drafts and sections:
        drafts = [normalize_event_draft(None, sections[0], now=ctx.now, tz_name=ctx.timezone)]
    # Duplicate detection within extracted drafts.
    duplicates = []
    for i, first in enumerate(drafts):
        first_title = re.sub(r"[^a-z0-9]+", " ", str(first.get("title") or "").lower()).strip()
        first_start = parse_datetime(first.get("start"), ctx.timezone) if first.get("start") else None
        for second in drafts[i + 1 :]:
            second_title = re.sub(r"[^a-z0-9]+", " ", str(second.get("title") or "").lower()).strip()
            second_start = parse_datetime(second.get("start"), ctx.timezone) if second.get("start") else None
            if first_title and first_title == second_title and first_start and second_start and abs((first_start - second_start).total_seconds()) <= 3600:
                duplicates.append({"indexes": [first["index"], second["index"]], "title": first.get("title"), "reason": "same title within one hour"})
    # Compare against stored events and flag conflicts among extracted drafts.
    from datetime import timedelta

    existing = ctx.store.list_events(
        ctx.user_id,
        start=iso(ctx.now - timedelta(days=366)),
        end=iso(ctx.now + timedelta(days=731)),
        limit=500,
    )
    existing_duplicates = []
    for draft in drafts:
        title = re.sub(r"[^a-z0-9]+", " ", str(draft.get("title") or "").lower()).strip()
        start = parse_datetime(draft.get("start"), ctx.timezone) if draft.get("start") else None
        if not title or not start:
            continue
        for event in existing:
            other_title = re.sub(r"[^a-z0-9]+", " ", str(event.get("title") or "").lower()).strip()
            other_start = parse_datetime(event.get("start"), ctx.timezone)
            if other_title and other_title == title and other_start and abs((other_start - start).total_seconds()) <= 3600:
                existing_duplicates.append({"index": draft["index"], "title": draft.get("title"), "existing_event_id": event.get("id"), "existing_start": event.get("start")})
                break
    normalized_for_conflicts = []
    for draft in drafts:
        start = parse_datetime(draft.get("start"), ctx.timezone) if draft.get("start") else None
        end = parse_datetime(draft.get("end"), ctx.timezone) if draft.get("end") else (start + timedelta(hours=1) if start else None)
        if start and end:
            normalized_for_conflicts.append({"id": f"draft-{draft['index']}", "title": draft.get("title"), "start": iso(start), "end": iso(end), "location": draft.get("location") or {}, "all_day": bool(draft.get("all_day"))})
    conflicts = detect_conflicts_core(normalized_for_conflicts, tz_name=ctx.timezone, include_travel=True) if len(normalized_for_conflicts) > 1 else []
    public_drafts = []
    for draft in drafts:
        summary_fields = {
            "index": draft.get("index"),
            "title": draft.get("title"),
            "start": draft.get("start"),
            "end": draft.get("end"),
            "all_day": draft.get("all_day"),
            "location": draft.get("location"),
            "description": draft.get("description"),
            "category": draft.get("category"),
            "confidence": draft.get("confidence"),
            "missing_fields": draft.get("missing_fields") or [],
            "host": _extract_label(str(draft.get("source_text") or ""), r"(?:host|hosted by|organi[sz]ed by)\s*[:=-]\s*([^\n.]{2,60})"),
            "dress_code": _extract_label(str(draft.get("source_text") or ""), r"(?:dress code|attire)\s*[:=-]\s*([^\n.]{2,80})"),
            "rsvp": _extract_label(str(draft.get("source_text") or ""), r"(?:rsvp|respond by|confirm by)\s*[:=-]?\s*([^\n]{2,100})"),
            "special_instructions": _extract_label(str(draft.get("source_text") or ""), r"(?:instructions?|note|special)\s*[:=-]\s*([^\n]{2,160})"),
            "contact": _extract_label(str(draft.get("source_text") or ""), r"(?:contact|call|whatsapp|phone)\s*[:=-]?\s*([+\d][\d\s\-()]{6,20})"),
            "source_text": draft.get("source_text"),
        }
        public_drafts.append(summary_fields)
    missing_summary = [{"index": item["index"], "title": item["title"], "missing_fields": item["missing_fields"]} for item in public_drafts if item["missing_fields"]]
    return {
        "ok": True,
        "count": len(public_drafts),
        "events": public_drafts,
        "drafts": public_drafts,
        "missing": missing_summary,
        "duplicates": duplicates,
        "existing_duplicates": existing_duplicates,
        "conflicts": conflicts,
        "sections_detected": len(sections),
        "note": "Drafts only — nothing has been saved. Review missing fields, then use bulk_create_events with the events list to confirm.",
    }


def _extract_label(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text, flags=re.IGNORECASE)
    return match.group(1).strip(" .,;") if match else None


__all__ = ["extract_multiple_events", "split_event_sections"]
