from __future__ import annotations

import base64

from festi_agent.models import Attachment, ChatRequest


def chat(agent, message, session_id="s1", attachments=None):
    return agent.chat(
        ChatRequest(
            user_id="u1",
            session_id=session_id,
            message=message,
            attachments=attachments or [],
        )
    )


def tool_names(response):
    return [call.name for call in response.tool_calls]


def test_add_list_update_delete_event(agent):
    added = chat(agent, "Add meeting with Rahul tomorrow at 4 pm")
    assert tool_names(added) == ["create_event"]
    assert [action["type"] for action in added.actions] == ["event"]
    assert "meeting with Rahul" in added.reply

    listed = chat(agent, "show my events")
    assert tool_names(listed) == ["list_events"]
    assert "meeting with Rahul" in listed.reply

    moved = chat(agent, "move meeting with Rahul to tomorrow at 5 pm")
    assert tool_names(moved) == ["update_event"]
    assert moved.tool_calls[0].arguments["start"].endswith("T17:00+05:30")

    deleted_prompt = chat(agent, "delete meeting with Rahul")
    assert "Delete" in deleted_prompt.reply
    assert tool_names(deleted_prompt) == ["delete_event"]
    confirmed = chat(agent, "yes")
    assert "Deleted" in confirmed.reply
    assert tool_names(confirmed) == ["delete_event"]

    empty = chat(agent, "show my events")
    assert "no events" in empty.reply.lower()


def test_plan_flow_updates_invitation_and_reminders(agent):
    started = chat(agent, "Plan a birthday party for 20 people with budget 10000 on 25 Dec in Pune", "plan1")
    assert started.tool_calls == []
    assert "venue" in started.reply.lower()

    created = chat(agent, "suggest a place", "plan1")
    assert tool_names(created) == ["create_plan"]
    assert [action["type"] for action in created.actions] == ["event", "plan"]
    assert "Virtual / video call" not in created.reply
    assert "Plan ID:" in created.reply

    budget = chat(agent, "change budget to 15000", "plan1")
    assert tool_names(budget) == ["update_plan"]
    assert budget.tool_calls[0].arguments["budget"] == 15000

    theme = chat(agent, "change theme to Bollywood Retro", "plan1")
    assert tool_names(theme) == ["update_plan"]
    assert "Bollywood" in theme.reply

    venue = chat(agent, "make the venue Taj Hotel", "plan1")
    assert tool_names(venue) == ["update_plan"]
    assert venue.tool_calls[0].arguments["venue"] == "Taj Hotel"

    invitation = chat(agent, "show invitation", "plan1")
    assert tool_names(invitation) == ["generate_invitation"]
    assert [action["type"] for action in invitation.actions] == ["invitation"]
    assert "<div" in invitation.reply or "A styled HTML card" in invitation.reply

    reminder = chat(agent, "set a reminder for the birthday plan 2 hours before", "plan1")
    assert tool_names(reminder) == ["create_reminder"]
    assert reminder.tool_calls[0].arguments["minutes_before"] == 120

    reminders = chat(agent, "show my reminders", "plan1")
    assert tool_names(reminders) == ["list_reminders"]
    assert "upcoming reminders" in reminders.reply.lower()

    plans = chat(agent, "show my plans", "plan1")
    assert tool_names(plans) == ["list_plans"]
    assert "birthday" in plans.reply

    delete_prompt = chat(agent, "delete the birthday plan", "plan1")
    assert tool_names(delete_prompt) == ["delete_plan"]
    chat(agent, "yes", "plan1")
    remaining = chat(agent, "show my plans", "plan1")
    assert "no saved plans" in remaining.reply.lower() or "don't have any saved plans" in remaining.reply.lower()


def test_conflicts_and_day_plan(agent):
    chat(agent, "Add dentist appointment tomorrow from 10 am to 11 am", "day1")
    second = chat(agent, "Add lunch with team tomorrow from 10:30 am to 11:30 am", "day1")
    assert "clash" in second.reply.lower()

    day = chat(agent, "Can I manage all my events tomorrow?", "day1")
    assert tool_names(day) == ["plan_day"]
    assert "dentist appointment" in day.reply.lower()
    assert "lunch with team" in day.reply.lower()

    travel = chat(agent, "How long from Home to Taj Hotel if I need to reach by 7 pm?", "day1")
    assert tool_names(travel) == ["estimate_travel"]

    free = chat(agent, "find free slots tomorrow", "day1")
    assert tool_names(free) == ["find_free_slots"]


def test_festival_lookup_and_marking(agent):
    lookup = chat(agent, "When is Diwali?", "fest1")
    assert tool_names(lookup) == ["festival_lookup"]
    assert "Diwali" in lookup.reply

    marked = chat(agent, "mark Diwali on my calendar", "fest1")
    assert tool_names(marked) == ["mark_festival"]
    assert "Diwali" in marked.reply

    listed = chat(agent, "list festivals", "fest1")
    assert tool_names(listed) == ["list_festivals"]


def test_attachment_ics_and_text_invite(agent):
    ics = (
        "BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Holi Party\n"
        "DTSTART:20270304T180000\nDTEND:20270304T210000\n"
        "LOCATION:Community Hall\nEND:VEVENT\nEND:VCALENDAR"
    )
    result = chat(
        agent,
        "Add this to my calendar",
        "att1",
        [Attachment(filename="invite.ics", mime_type="text/calendar", data_base64=base64.b64encode(ics.encode()).decode())],
    )
    assert tool_names(result) == ["create_event"]
    assert result.tool_calls[0].arguments["title"] == "Holi Party"
    assert result.tool_calls[0].arguments["start"] == "2027-03-04T18:00+05:30"
    assert result.tool_calls[0].arguments["end"] == "2027-03-04T21:00+05:30"
    assert [action["type"] for action in result.actions] == ["event"]

    text = b"Diwali party on 10 Nov at 7 pm at Taj Hotel"
    text_result = chat(
        agent,
        "Add the Diwali invite to my calendar",
        "att2",
        [Attachment(filename="invite.txt", mime_type="text/plain", data_base64=base64.b64encode(text).decode())],
    )
    assert tool_names(text_result) == ["create_event"]
    assert text_result.tool_calls[0].arguments["title"] == "Diwali party"


def test_attachment_unreadable_warns_cleanly(agent):
    attachment = Attachment(filename="poster.png", mime_type="image/png", data_base64=base64.b64encode(b"fake").decode())
    alone = chat(agent, "", "att3", [attachment])
    assert "no vision model" in alone.reply.lower()
    assert alone.tool_calls == []

    with_text = chat(agent, "Add the event from the image to my calendar", "att3", [attachment])
    assert "no vision model" in with_text.reply.lower()
