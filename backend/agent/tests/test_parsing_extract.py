from __future__ import annotations

import base64
from datetime import date, datetime
from zoneinfo import ZoneInfo

from festi_agent.extract import decode_base64, extract_text, normalize_event_draft
from festi_agent.parsing import extract_plan_fields, parse_event_text

NOW = datetime(2026, 12, 17, 10, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
TZ = "Asia/Kolkata"


def test_parse_event_text_basic():
    parsed = parse_event_text("Add meeting with Rahul tomorrow at 4 pm", NOW, TZ)
    assert parsed["title"] == "meeting with Rahul"
    assert parsed["start"] == "2026-12-18T16:00+05:30"
    assert parsed["end"] == "2026-12-18T17:00+05:30"
    assert parsed["category"] == "meeting"


def test_parse_event_text_title_and_location():
    parsed = parse_event_text("Diwali party on 10 Nov at 7 pm at Taj Hotel", NOW, TZ)
    assert parsed["title"] == "Diwali party"
    assert parsed["start"] == "2027-11-10T19:00+05:30"
    assert parsed["location"]["name"] == "Taj Hotel"


def test_parse_event_text_trusts_ics_fields():
    content = (
        "Add this to my calendar\n\n[Attachment: invite.ics | type: calendar]\n"
        "Summary: Holi Party\nDtstart: 2027-03-04T18:00:00\n"
        "Dtend: 2027-03-04T21:00:00\nLocation: Community Hall"
    )
    parsed = parse_event_text(content, NOW, TZ)
    assert parsed["title"] == "Holi Party"
    assert parsed["start"] == "2027-03-04T18:00+05:30"
    assert parsed["end"] == "2027-03-04T21:00+05:30"
    assert parsed["location"]["name"] == "Community Hall"


def test_extract_plan_fields_birthday():
    fields = extract_plan_fields(
        "Plan a birthday party for 20 people with budget 10000 on 25 Dec in Pune", NOW, TZ
    )
    assert fields["occasion"] == "birthday"
    assert fields["headcount"] == 20
    assert fields["budget"] == 10000
    assert fields["date"] == "2026-12-25"
    assert fields["city"] == "Pune"


def test_extract_plan_fields_festival_theme_and_venue():
    fields = extract_plan_fields("Plan a Diwali party for 25 guests with budget 12000 at Taj Hotel in Mumbai", NOW, TZ)
    assert fields["occasion"] == "Diwali"
    assert fields["headcount"] == 25
    assert fields["budget"] == 12000
    assert fields["date"] == "2027-10-29"
    assert fields["venue"] == "Taj Hotel"
    assert fields["city"] == "Mumbai"


def test_extract_text_ics_normalizes_calendar():
    data = (
        "BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Holi Party\n"
        "DTSTART:20270304T180000\nDTEND:20270304T210000\n"
        "LOCATION:Community Hall\nEND:VEVENT\nEND:VCALENDAR"
    ).encode()
    result = extract_text("invite.ics", "text/calendar", data)
    assert result.source == "calendar"
    assert "Summary: Holi Party" in result.text
    assert "Dtstart: 2027-03-04T18:00:00" in result.text
    assert result.warnings == []


def test_extract_text_html_strips_tags():
    result = extract_text("invite.html", "text/html", b"<html><body><h1>Party</h1><p>At 7 pm</p></body></html>")
    assert result.source == "html"
    assert "Party" in result.text
    assert "<h1>" not in result.text


def test_extract_text_image_and_audio_warn_without_provider():
    image = extract_text("poster.png", "image/png", b"fake")
    assert "no vision model" in " ".join(image.warnings).lower()
    audio = extract_text("voice.mp3", "audio/mpeg", b"fake")
    assert "speech-to-text" in " ".join(audio.warnings).lower()
    other = extract_text("notes.xyz", "application/octet-stream", b"data")
    assert other.warnings


def test_decode_base64_supports_data_url():
    payload = base64.b64encode(b"hello").decode()
    assert decode_base64(f"data:text/plain;base64,{payload}") == b"hello"


def test_normalize_event_draft_fills_defaults():
    draft = normalize_event_draft(
        {"title": "Dinner", "start": "2027-01-05T19:00", "location": "Home"},
        now=NOW,
        tz_name=TZ,
    )
    assert draft["start"] == "2027-01-05T19:00+05:30"
    assert draft["end"] == "2027-01-05T20:00+05:30"
    assert draft["missing_fields"] == []
