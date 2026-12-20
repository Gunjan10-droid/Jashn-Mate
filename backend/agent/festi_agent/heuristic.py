from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

from .actions import collect_actions
from .config import Settings
from .festivals import festival_names
from .parsing import (
    classify_event,
    extract_occasion,
    extract_plan_fields,
    parse_event_text,
)
from .tools import ToolContext, ToolRegistry
from .utils import (
    extract_date,
    extract_time,
    format_currency,
    human_date,
    human_dt,
    iso,
    parse_budget,
    parse_datetime,
    parse_headcount,
    parse_natural_datetime,
    normalize_location,
)

PLAN_INTENT_RE = re.compile(
    r"\b(plan|organi[sz]e|host|hosting|throw|throwing|arrange|set\s+up|surprise)\b.*"
    r"\b(party|event|birthday|anniversary|wedding|reception|sangeet|engagement|baby\s+shower|"
    r"farewell|reunion|celebration|function|puja|pooja|get\s+together|get-together|dinner|lunch|brunch|"
    r"diwali|christmas|new\s+year|holi|eid|navratri|pongal|onam|lohri|sankranti|kids)\b",
    re.IGNORECASE,
)
CREATE_PARTY_RE = re.compile(
    r"\b(create|start)\b.*\b(party|celebration|birthday|wedding|anniversary|baby\s+shower)\b",
    re.IGNORECASE,
)
ADD_INTENT_RE = re.compile(r"\b(add|create|schedule|book|save|record|put)\b", re.IGNORECASE)
INVITED_RE = re.compile(
    r"\b(i\s+have|i've\s+got|i\s+am\s+invited|i'm\s+invited|invited\s+to|attending|i\s+need\s+to\s+attend|"
    r"i\s+have\s+to\s+go|going\s+to)\b",
    re.IGNORECASE,
)
SUGGEST_TOPICS = {
    "venue": r"\b(venue|place|location|where\s+should|where\s+to\s+host|where\s+to\s+hold)\b",
    "theme": r"\b(theme|decor|decoration|vibe|ambience|aesthetic)\b",
    "food": r"\b(food|menu|cuisine|catering|caterer|snacks|dinner\s+menu|what\s+to\s+serve|serve)\b",
    "games": r"\b(game|games|activities|activity|entertainment|fun\s+ideas|what\s+to\s+play)\b",
    "gifts": r"\b(gift|gifts|return\s+gift|favou?rs|party\s+favou?r)\b",
    "dress": r"\b(dress\s+code|dress|wear|outfit|attire)\b",
    "budget": r"\b(budget|breakdown|split|allocation|how\s+much\s+to\s+spend)\b",
}
SUGGEST_RE = re.compile(r"\b(suggest|recommend|ideas?|options?|what\s+should|help\s+me\s+(choose|pick)|which\b|any\s+(good|ideas?))", re.IGNORECASE)

STOP_WORDS = {
    "a", "an", "the", "and", "or", "to", "from", "at", "on", "in", "of", "for", "by", "with",
    "my", "me", "i", "we", "you", "our", "it", "its", "this", "that", "these", "those",
    "is", "are", "was", "were", "be", "do", "does", "did", "have", "has", "had", "can", "could",
    "would", "should", "will", "please", "add", "create", "update", "move", "reschedule", "change",
    "delete", "remove", "cancel", "plan", "show", "list", "see", "view", "check", "what", "when",
    "where", "which", "who", "how", "why", "there", "here", "about", "remind", "reminder",
    "reminders", "before", "after", "upcoming", "next", "tomorrow", "today", "tonight", "new",
    "postpone", "prepone", "shift", "edit", "modify", "mark", "save", "book", "put", "remember",
    "tell", "give", "get", "make", "need", "want", "let", "know", "help", "hey", "hi", "hello",
    "okay", "ok", "yes", "no", "thanks", "thank", "event", "events", "calendar", "schedule",
    "the", "some", "any", "all", "good", "best",
}


@dataclass
class HeuristicResult:
    reply: str
    trace: list[dict[str, Any]] = field(default_factory=list)
    actions: list[dict[str, Any]] = field(default_factory=list)


class HeuristicAgent:
    """Deterministic fallback when no language model is configured or reachable."""

    def __init__(self, store: Any, tools: ToolRegistry, settings: Settings):
        self.store = store
        self.tools = tools
        self.settings = settings

    # ------------------------------------------------------------------ plumbing
    def run(self, ctx: ToolContext, message: str, typed_message: str | None = None, has_attachments: bool = False) -> HeuristicResult:
        trace: list[dict[str, Any]] = []
        actions: list[dict[str, Any]] = []
        self._typed_lower = message.lower().strip() if typed_message is None else typed_message.lower().strip()
        self._has_attachments = bool(has_attachments)
        reply = self._respond(ctx, message.strip(), trace, actions)
        return HeuristicResult(reply=reply, trace=trace, actions=actions)

    def _call(self, ctx: ToolContext, trace: list[dict[str, Any]], actions: list[dict[str, Any]], name: str, args: dict[str, Any]) -> dict[str, Any]:
        result = self.tools.call(name, args, ctx)
        ok = bool(result.get("ok", True))
        trace.append({
            "name": name,
            "arguments": args,
            "ok": ok,
            "result": result if ok else None,
            "error": None if ok else result.get("error"),
        })
        if ok:
            actions.extend(collect_actions(name, result))
        return result

    def _set_pending(self, ctx: ToolContext, pending: dict[str, Any] | None) -> None:
        if pending:
            self.store.set_session_state(ctx.session_id, ctx.user_id, {"pending": pending})
        else:
            self.store.set_session_state(ctx.session_id, ctx.user_id, {})

    def _clear_pending(self, ctx: ToolContext) -> None:
        self._set_pending(ctx, None)

    # -------------------------------------------------------------------- entry
    def _respond(self, ctx: ToolContext, message: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        lower = message.lower().strip()
        state = self.store.get_session_state(ctx.session_id, ctx.user_id) or {}
        pending = state.get("pending")
        if pending:
            handled, reply = self._handle_pending(ctx, pending, message, lower, trace, actions)
            if handled:
                return reply

        if not lower:
            return "How can I help with your events?"

        if re.fullmatch(r"(hi|hello|hey|namaste|hola|good\s+(morning|evening|afternoon))[!.\s]*", lower):
            return self._greeting()
        if getattr(self, "_has_attachments", False) and re.search(r"\b(add|save|put|create|schedule|import)\b.*\b(calendar|event|it|this|invitation)\b", self._typed_lower):
            return self._handle_add_event(ctx, message, lower, trace, actions)
        extended = self._handle_extended_intents(ctx, message, lower, trace, actions)
        if extended is not None:
            return extended
        if re.search(r"\b(what\s+can\s+you\s+do|how\s+can\s+you\s+help|help|commands)\b", lower) and len(lower) < 80:
            return self._help_text()
        if re.fullmatch(r"(thanks|thank\s+you|great|awesome|perfect|nice)[!.\s]*", lower):
            return "You're welcome! Anything else — a clash to check, an event to add, or a party to plan?"

        # Delete (events and plans)
        if re.search(r"\b(delete|remove|cancel|drop)\b", lower):
            if re.search(r"\bplan(s)?\b", lower):
                return self._handle_delete_plan(ctx, message, lower, trace, actions)
            return self._handle_delete_event(ctx, message, lower, trace, actions)

        # Update / reschedule
        if re.search(r"\b(update|move|reschedule|change|shift|postpone|prepone|edit|modify|switch)\b", lower) or re.search(
            r"\b(?:make|set)\s+(?:it|the\s+(?:venue|place|theme|budget|dress\s*code|headcount|guests|date|time)|(?:venue|place|theme|budget|dress\s*code|headcount|guests|date|time))\b",
            lower,
        ):
            return self._handle_update_event(ctx, message, lower, trace, actions)

        # Day plan / feasibility
        if (
            re.search(r"\b(plan|manage|organi[sz]e|schedule|navigate|figur\w*\s+out)\b.*\b(day|itinerary|events|schedule)\b", lower)
            or re.search(r"\b(can\s+i|how\s+do\s+i|will\s+i)\b.*\b(manage|attend|make\s+it|reach)\b.*\b(all|both|everything|events)\b", lower)
            or re.search(r"\bplan\s+my\s+day\b", lower)
            or re.search(r"\bmy\s+itinerary\b", lower)
            or re.search(r"\bday\s+plan\b", lower)
        ):
            return self._handle_plan_day(ctx, message, lower, trace, actions)

        if re.search(r"\b(conflict|conflicts|clash|clashes|overlap|overlapping|double\s+booked|double\s+booking)\b", lower):
            return self._handle_conflicts(ctx, message, lower, trace, actions)

        if re.search(r"\b(free\s+(slot|slots|time)|when\s+am\s+i\s+free|available\s+(slot|time)|find\s+(me\s+)?time|open\s+slot)\b", lower):
            return self._handle_free_slots(ctx, message, lower, trace, actions)

        if re.search(r"\b(how\s+long|travel|how\s+much\s+time|time\s+to\s+reach|leave\s+by|leave\s+for|departure|drive\s+from|reach\s+.+\s+(by|before))\b", lower):
            return self._handle_travel(ctx, message, lower, trace, actions)

        if re.search(r"\b(invitation|invite\s*card|invitation\s+card|e-?invite)\b", lower):
            return self._handle_invitation(ctx, message, lower, trace, actions)

        # Suggestions (before plan intent so "suggest a theme for Diwali" stays a suggestion)
        if self._is_suggestion_intent(lower):
            return self._handle_suggestion(ctx, message, lower, trace, actions)

        # Hosting / plan an event
        if PLAN_INTENT_RE.search(lower) or CREATE_PARTY_RE.search(lower):
            return self._handle_plan_start(ctx, message, lower, trace, actions)

        if re.search(r"\b(reminders?)\b", lower) and re.search(r"\b(list|show|view|see|my|upcoming|any|what|all)\b", lower):
            return self._handle_list_reminders(ctx, trace, actions)

        if re.search(r"\b(remind\s+me|reminder|alert\s+me)\b", lower):
            return self._handle_reminder(ctx, message, lower, trace, actions)

        if re.search(r"\b(my\s+plans|saved\s+plans|show\s+plans|list\s+plans|event\s+plans|planned\s+events)\b", lower) or re.fullmatch(r"plans\??", lower):
            return self._handle_list_plans(ctx, trace, actions)

        # Listing events
        if self._is_list_events_intent(lower):
            return self._handle_list_events(ctx, message, lower, trace, actions)

        # Festivals
        festival_reply = self._handle_festival(ctx, message, lower, trace, actions)
        if festival_reply is not None:
            return festival_reply

        # Add / create event (also fallback for bare event descriptions)
        parsed = parse_event_text(message, now=ctx.now, tz_name=ctx.timezone)
        if ADD_INTENT_RE.search(lower) or INVITED_RE.search(lower) or parsed.get("start"):
            return self._handle_add_event(ctx, message, lower, trace, actions)

        return self._help_text()

    # ------------------------------------------------------------------ pending
    def _handle_pending(
        self, ctx: ToolContext, pending: dict[str, Any], message: str, lower: str,
        trace: list[dict[str, Any]], actions: list[dict[str, Any]],
    ) -> tuple[bool, str]:
        ptype = pending.get("type")
        if ptype == "confirm":
            if re.match(r"^(yes|y|yeah|yep|sure|ok|okay|confirm|go\s+ahead|do\s+it|delete\s+it|please\s+do)\b", lower):
                result = self._call(ctx, trace, actions, pending["tool"], pending["args"])
                self._clear_pending(ctx)
                if result.get("ok"):
                    return True, result.get("message") or "Deleted."
                return True, f"I couldn't delete that: {result.get('error')}"
            if re.match(r"^(no|n|nope|cancel|keep|don't|dont|stop|never\s+mind|forget|leave\s+it)\b", lower):
                self._clear_pending(ctx)
                return True, "Okay, I kept it."
            self._clear_pending(ctx)
            return False, ""
        if ptype == "plan":
            return True, self._continue_plan(ctx, pending, message, lower, trace, actions)
        if ptype == "event":
            return True, self._continue_event(ctx, pending, message, lower, trace, actions)
        self._clear_pending(ctx)
        return False, ""

    # ------------------------------------------------------------------- intent
    def _is_list_events_intent(self, lower: str) -> bool:
        if lower in {"calendar", "my calendar", "events", "upcoming events", "my events", "schedule"}:
            return True
        if re.search(r"\b(show|list|see|view|check|what'?s|whats|what\s+is|what\s+are)\b.*\b(event|events|calendar|schedule)\b", lower):
            return True
        if re.search(r"\b(do\s+i\s+have|have\s+i\s+got|any)\b.*\b(event|events|plans?|thing)\b", lower):
            return True
        return False

    def _is_suggestion_intent(self, lower: str) -> bool:
        topic = next((name for name, pattern in SUGGEST_TOPICS.items() if re.search(pattern, lower)), None)
        if not topic:
            return False
        if SUGGEST_RE.search(lower):
            return True
        if topic == "budget" and re.search(r"\b(breakdown|split|allocation)\b", lower):
            return True
        if topic == "venue" and re.search(r"\b(where\s+(should|to)|venue\s+ideas?|place\s+ideas?)\b", lower):
            return True
        if re.search(r"\b(what|which|any)\b.*\b(theme|decor|vibe|cuisine|menu|games?|gifts?|dress\s*code|venue|place)\b", lower) and "?" in lower:
            return True
        return False

    # ----------------------------------------------------------------- greetings
    def _greeting(self) -> str:
        return (
            "Hi! I'm FestiSync's event agent. I can add, edit and find events, check clashes, mark festivals, "
            "and plan a party end-to-end.\n"
            "Try: \"Add Rahul's birthday on 25 Dec at 7 pm at home\" or "
            "\"Plan a Diwali party for 20 people with a ₹10,000 budget\"."
        )

    def _help_text(self) -> str:
        return (
            "Here's what I can do:\n"
            "- Calendar: add, update, delete, search events; mark festivals and birthdays; set reminders.\n"
            "- Attending: add multiple events, find clashes, plan your day with leave-by times, estimate travel.\n"
            "- Hosting: plan a party with venue, theme, dress code, food, games, return gifts, invitation card, checklist and budget split.\n"
            "- Try: \"Add dentist appointment on Friday at 5 pm\", \"Can I manage all my events on 25 Dec?\", "
            "\"Suggest a venue for 30 people in Pune with ₹50,000\", or \"Plan a birthday party for 20 people with ₹15,000 on 20 Dec\"."
        )

    # -------------------------------------------------------------------- events
    def _handle_list_events(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        args: dict[str, Any] = {}
        day = extract_date(message, ctx.now) if re.search(r"\b(today|tomorrow|tonight|next|this|on|for)\b", lower) or re.search(r"\d{1,2}", lower) else None
        label = ""
        if day:
            from_dt = datetime.combine(day, time.min, tzinfo=ctx.now.tzinfo)
            to_dt = from_dt + timedelta(days=1)
            args["from"] = iso(from_dt)
            args["to"] = iso(to_dt)
            label = f" on {human_date(day)}"
        elif re.search(r"\b(next|this|coming)\s+week\b", lower):
            from_dt = ctx.now.replace(hour=0, minute=0, second=0, microsecond=0)
            to_dt = from_dt + timedelta(days=7)
            args["from"] = iso(from_dt)
            args["to"] = iso(to_dt)
            label = " in the next 7 days"
        elif re.search(r"\b(past|previous|last\s+week|last\s+month)\b", lower):
            args["include_past"] = True
            label = " (including past)"
        if re.search(r"\b(festival|festivals)\b", lower):
            args["category"] = "festival"
            label += " (festivals)"
        result = self._call(ctx, trace, actions, "list_events", args)
        if not result.get("ok"):
            return f"I couldn't load your events: {result.get('error')}"
        events = result.get("events") or []
        if not events:
            return f"You have no events{label}. Want me to add one?"
        lines = [f"Your events{label} ({len(events)}):"]
        for event in events[:25]:
            lines.append(self._event_line(ctx, event))
        if len(events) > 25:
            lines.append(f"...and {len(events) - 25} more.")
        if not day:
            lines.append("Ask me to \"plan my day\" for leave-by times, or tell me a date to see clashes.")
        return "\n".join(lines)

    def _event_line(self, ctx: ToolContext, event: dict[str, Any]) -> str:
        start = parse_datetime(event.get("start"), ctx.timezone)
        end = parse_datetime(event.get("end"), ctx.timezone)
        if event.get("all_day"):
            when = f"{human_date(start, ctx.timezone)} (all day)"
        elif start:
            when = human_date(start, ctx.timezone)
            when += f", {self._time(start)}"
            if end and end.date() == start.date():
                when += f"-{self._time(end)}"
        else:
            when = "date not set"
        location = normalize_location(event.get("location")).get("name", "").strip()
        loc = f" @ {location}" if location else ""
        category = event.get("category") or "custom"
        extra = f" [{category}]" if category not in {"custom"} else ""
        return f"- {event.get('title')} — {when}{loc}{extra}"

    def _handle_add_event(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        parsed = parse_event_text(message, now=ctx.now, tz_name=ctx.timezone)
        category = parsed.get("category") or classify_event(message)
        if INVITED_RE.search(lower) and category in {"custom"}:
            category = "invited"
        if re.search(r"\b(hosting|i\s+am\s+hosting|i'm\s+hosting|organi[sz]ing)\b", lower):
            category = "hosting"
        return self._save_event_from_draft(ctx, parsed, category, message, trace, actions)

    def _save_event_from_draft(
        self, ctx: ToolContext, draft: dict[str, Any], category: str, description: str,
        trace: list[dict[str, Any]], actions: list[dict[str, Any]], pending: dict[str, Any] | None = None,
    ) -> str:
        title = (draft.get("title") or "").strip()
        start = draft.get("start")
        if not self._valid_title(title):
            title = ""
        if not title or not start:
            saved = {"type": "event", "draft": {**draft, "title": title or draft.get("title") or "Untitled event"}}
            self._set_pending(ctx, saved)
            if not title:
                return "What should I call this event?"
            return f"When is \"{title}\"? Give me the date and time (for example: 25 Dec at 7 pm)."
        args: dict[str, Any] = {
            "title": title,
            "start": start,
            "end": draft.get("end"),
            "all_day": bool(draft.get("all_day")),
            "description": draft.get("description") or description[:500],
            "category": category if category in {"festival", "birthday", "anniversary", "wedding", "invited", "meeting", "hosting", "travel", "custom"} else "custom",
        }
        if draft.get("location"):
            args["location"] = draft["location"]
        result = self._call(ctx, trace, actions, "create_event", args)
        if not result.get("ok"):
            return f"I couldn't add the event: {result.get('error')}"
        self._clear_pending(ctx)
        return self._created_event_reply(ctx, result)

    def _created_event_reply(self, ctx: ToolContext, result: dict[str, Any]) -> str:
        event = result["event"]
        start = parse_datetime(event["start"], ctx.timezone)
        lines = [f"Added \"{event['title']}\" to your calendar for {human_dt(start, ctx.timezone)}."]
        location = normalize_location(event.get("location")).get("name", "").strip()
        if location:
            lines.append(f"Location: {location}.")
        if event.get("all_day"):
            lines.append("Marked as an all-day event.")
        conflicts = result.get("conflicts") or []
        if conflicts:
            lines.append("Heads up — possible clash:")
            for conflict in conflicts[:4]:
                lines.append(f"- {conflict.get('message')}")
            lines.append("Ask me to \"plan my day\" to see leave-by times or options.")
        else:
            day_start = start.replace(hour=0, minute=0, second=0, microsecond=0)
            day_events = self.store.list_events(
                ctx.user_id, start=iso(day_start), end=iso(day_start + timedelta(days=1))
            )
            timed = [e for e in day_events if not e.get("all_day")]
            if len(timed) > 1:
                lines.append(
                    f"You have {len(timed)} events on {human_date(start.date())}. "
                    "Ask me to \"plan my day\" and I'll add leave-by times."
                )
        if result.get("reminder"):
            lines.append("Reminder set.")
        return "\n".join(lines)

    def _handle_update_event(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        if self._looks_like_plan_update(lower):
            plan = self._find_plan(ctx, message)
            if plan:
                return self._handle_update_plan(ctx, plan, message, lower, trace, actions)
        event = self._find_event(ctx, message)
        if not event:
            if re.search(r"\b(plan|party|celebration|birthday|anniversary|wedding|festival)\b", lower):
                plan = self._find_plan(ctx, message)
                if plan:
                    return self._handle_update_plan(ctx, plan, message, lower, trace, actions)
            return "I couldn't match that to an existing event. Which event do you want to change? You can tell me its title or ask me to list your events."
        new_start = self._extract_change_datetime(ctx, message, event)
        if new_start is None:
            return f"What's the new date and time for \"{event['title']}\"?"
        new_end = None
        parsed = parse_event_text(message, now=ctx.now, tz_name=ctx.timezone)
        if parsed.get("end"):
            new_end = parsed["end"]
        args: dict[str, Any] = {"event_id": event["id"], "start": iso(new_start)}
        if new_end:
            args["end"] = new_end
        result = self._call(ctx, trace, actions, "update_event", args)
        if not result.get("ok"):
            return f"I couldn't update the event: {result.get('error')}"
        updated = result["event"]
        lines = [f"Updated \"{updated['title']}\" to {human_dt(updated['start'], ctx.timezone)}."]
        for conflict in (result.get("conflicts") or [])[:4]:
            lines.append(f"- Heads up: {conflict.get('message')}")
        return "\n".join(lines)

    def _looks_like_plan_update(self, lower: str) -> bool:
        if re.search(r"\b(event|meeting|appointment|dentist|call)\b", lower):
            return False
        return bool(re.search(r"\b(budget|venue|theme|decor|dress\s*code|headcount|guests?|people|persons?|cuisine|menu|dietary|audience|invitation|party|plan)\b", lower))

    def _handle_update_plan(self, ctx: ToolContext, plan: dict[str, Any], message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        args: dict[str, Any] = {"plan_id": plan["id"]}
        budget = parse_budget(message)
        if budget:
            args["budget"] = budget
        headcount = parse_headcount(message)
        if not headcount:
            match = re.search(r"\b(?:make|change|set)\s+it\s+(?:to\s+)?(\d{1,4})\b", lower)
            if match:
                headcount = int(match.group(1))
        if headcount:
            args["headcount"] = headcount
        day = extract_date(message, ctx.now) if re.search(r"\b(on|to|for|next|this|today|tomorrow)\b|\d", lower) else None
        if day:
            args["date"] = day.isoformat()
        t = extract_time(message)
        if t:
            args["start_time"] = t.strftime("%H:%M")
        if re.search(r"\b(venue|place)\b", lower) and re.search(r"\b(suggest|recommend|options?|ideas?|any)\b", lower):
            args["venue"] = "suggest"
        else:
            match = re.search(r"\b(?:venue|place)\s*(?:to|is|:|at)?\s+(.+)", message, flags=re.IGNORECASE)
            if not match:
                match = re.search(r"\b(?:make|move|shift)\s+it\s+(?:to\s+)?at\s+(.+)", message, flags=re.IGNORECASE)
            if match:
                args["venue"] = match.group(1).strip(" .!,")
        match = re.search(r"\btheme\s*(?:to|is|:)?\s+(.+)", message, flags=re.IGNORECASE)
        if match:
            candidate = re.split(r"\s+(?:and|with|for|at|on)\b", match.group(1), maxsplit=1, flags=re.IGNORECASE)[0]
            args["theme"] = candidate.strip(" .!,")
        match = re.search(r"\bdress\s*code\s*(?:to|is|:)?\s+(.+)", message, flags=re.IGNORECASE)
        if match:
            args["dress_code"] = re.split(r"\s+(?:and|with|for|at)\b", match.group(1), maxsplit=1, flags=re.IGNORECASE)[0].strip(" .!,")
        match = re.search(r"\b(?:cuisine|menu)\s*(?:to|is|:)?\s+(.+)", message, flags=re.IGNORECASE)
        if match:
            args["cuisine"] = re.split(r"\s+(?:and|with|for|at)\b", match.group(1), maxsplit=1, flags=re.IGNORECASE)[0].strip(" .!,")
        parsed = extract_plan_fields(message, ctx.now, ctx.timezone)
        if "budget" not in args and parsed.get("budget"):
            args["budget"] = parsed["budget"]
        if "headcount" not in args and parsed.get("headcount"):
            args["headcount"] = parsed["headcount"]
        if "venue" not in args and parsed.get("venue"):
            args["venue"] = parsed["venue"]
        if "theme" not in args and parsed.get("theme"):
            args["theme"] = parsed["theme"]
        if len(args) == 1:
            return "What should I change for this plan — date, time, budget, headcount, venue, theme or dress code?"
        result = self._call(ctx, trace, actions, "update_plan", args)
        if not result.get("ok"):
            return f"I couldn't update the plan: {result.get('error')}"
        updated = result["plan"]
        lines = [
            f"Updated the plan for {updated.get('occasion')}: {updated.get('date_display') or updated.get('date')}"
            + (f" at {updated.get('time_display')}" if updated.get("time_display") else "")
            + f" · {updated.get('headcount')} guests · {format_currency(updated.get('budget'), ctx.currency)}."
        ]
        lines.append(f"Venue: {updated.get('venue')} · Theme: {updated.get('theme')} · Dress code: {updated.get('dress_code')}")
        if updated.get("cuisine"):
            lines.append(f"Food: {updated.get('cuisine')}" + (f" — {', '.join((updated.get('menu') or [])[:5])}" if updated.get("menu") else ""))
        breakdown = updated.get("budget_breakdown") or {}
        if breakdown.get("categories"):
            lines.append("Budget split: " + " · ".join(f"{item['category']} {item['amount_label']}" for item in breakdown["categories"][:5]))
        lines.append(f"Plan ID: {updated.get('id')}")
        return "\n".join(lines)

    def _extract_change_datetime(self, ctx: ToolContext, message: str, event: dict[str, Any]) -> datetime | None:
        lower = message.lower()
        old_start = parse_datetime(event.get("start"), ctx.timezone)
        day = extract_date(message, ctx.now) if re.search(r"\b(on|to|for|next|this|today|tomorrow|tonight)\b|\d", lower) else None
        new_time = extract_time(message)
        tz = ctx.now.tzinfo
        if day and new_time:
            return datetime.combine(day, new_time, tzinfo=tz)
        if day and old_start:
            if event.get("all_day"):
                return datetime.combine(day, time.min, tzinfo=tz)
            return datetime.combine(day, old_start.timetz().replace(tzinfo=None), tzinfo=tz)
        if new_time and old_start:
            return datetime.combine(old_start.date(), new_time, tzinfo=tz)
        if new_time:
            candidate = datetime.combine(ctx.now.date(), new_time, tzinfo=tz)
            return candidate + timedelta(days=1) if candidate < ctx.now else candidate
        return None

    def _handle_delete_event(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        event = self._find_event(ctx, message)
        if not event:
            return "Which event should I delete? Tell me its title, or say \"show my events\" to pick from the list."
        result = self._call(ctx, trace, actions, "delete_event", {"event_id": event["id"], "confirm": False})
        self._set_pending(ctx, {
            "type": "confirm",
            "tool": "delete_event",
            "args": {"event_id": event["id"], "confirm": True},
        })
        return f"Delete \"{event['title']}\" on {human_dt(event['start'], ctx.timezone)}? Reply yes to confirm or no to keep it."

    def _handle_delete_plan(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        plan = self._find_plan(ctx, message)
        if not plan:
            return "I couldn't find that plan. Say \"show my plans\" to see saved plans."
        self._call(ctx, trace, actions, "delete_plan", {"plan_id": plan["id"], "confirm": False})
        self._set_pending(ctx, {
            "type": "confirm",
            "tool": "delete_plan",
            "args": {"plan_id": plan["id"], "confirm": True},
        })
        return f"Delete the plan for {plan.get('occasion')} on {plan.get('date')}? Reply yes to confirm. The linked calendar event will be kept unless you ask me to delete it too."

    # ------------------------------------------------------------------ day plan
    def _handle_plan_day(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        day = extract_date(message, ctx.now) or ctx.now.date()
        args: dict[str, Any] = {"date": day.isoformat()}
        if re.search(r"\bfrom\s+home\b", lower):
            args["origin"] = "Home"
        result = self._call(ctx, trace, actions, "plan_day", args)
        if not result.get("ok"):
            return f"I couldn't plan the day: {result.get('error')}"
        return self._format_day_plan(ctx, result)

    def _format_day_plan(self, ctx: ToolContext, result: dict[str, Any]) -> str:
        lines = [f"Plan for {result.get('date_label')}:"] if result.get("date_label") else ["Your day plan:"]
        all_day = result.get("all_day_events") or []
        if all_day:
            lines.append("All-day: " + ", ".join(str(item.get("title")) for item in all_day) + ".")
        itinerary = result.get("itinerary") or []
        if not itinerary:
            lines.append(result.get("recommendation") or "No timed events on this day.")
            return "\n".join(lines)
        for item in itinerary:
            start = parse_datetime(item.get("start"), ctx.timezone)
            end = parse_datetime(item.get("end"), ctx.timezone)
            when = f"{self._time(start)}-{self._time(end)}" if start and end else ""
            location = normalize_location(item.get("location")).get("name", "").strip()
            loc = f" @ {location}" if location else ""
            lines.append(f"{item.get('order')}. {when} — {item.get('title')}{loc}")
            travel = item.get("travel_from_previous")
            if travel:
                if travel.get("same_location"):
                    lines.append("   Same venue as the previous event — no travel needed.")
                else:
                    leave_from = item.get("leave_from") or travel.get("origin") or "previous place"
                    mins = travel.get("travel_minutes") or 0
                    buffer_mins = travel.get("buffer_minutes") or 0
                    when_to_leave = item.get("leave_by_label") or "before the event"
                    lines.append(
                        f"   Leave {leave_from} by {when_to_leave} "
                        f"(~{mins} min travel + {buffer_mins} min buffer, estimated)."
                    )
            elif item.get("leave_by_label") and item.get("order") == 1:
                lines.append(f"   Leave by {item.get('leave_by_label')} to arrive on time.")
            for warning in item.get("warnings") or []:
                lines.append(f"   ! {warning}")
        conflicts = result.get("conflicts") or []
        if conflicts:
            lines.append("")
            lines.append("Clashes to resolve:")
            for conflict in conflicts:
                lines.append(f"- {conflict.get('message')}")
        total = result.get("total_travel_minutes") or 0
        lines.append("")
        lines.append(f"Total estimated travel: {total} min. {result.get('recommendation')}")
        lines.append("Travel times are estimates — keep extra time for traffic.")
        return "\n".join(lines)

    # ----------------------------------------------------------------- conflicts
    def _handle_conflicts(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        event = self._find_event(ctx, message) if not re.search(r"\b(any|all|upcoming|next\s+month|this\s+week|tomorrow|today)\b", lower) else None
        args: dict[str, Any] = {}
        scope = "in the next 30 days"
        if event:
            args["event_id"] = event["id"]
            scope = f"around \"{event['title']}\""
        else:
            day = extract_date(message, ctx.now)
            if day:
                start = datetime.combine(day, time.min, tzinfo=ctx.now.tzinfo)
                args["from"] = iso(start)
                args["to"] = iso(start + timedelta(days=1))
                scope = f"on {human_date(day)}"
        result = self._call(ctx, trace, actions, "detect_conflicts", args)
        if not result.get("ok"):
            return f"I couldn't check for clashes: {result.get('error')}"
        conflicts = result.get("conflicts") or []
        if not conflicts:
            return f"No clashes found {scope}. Want me to plan the day with leave-by times anyway?"
        lines = [f"Found {len(conflicts)} possible clash{'es' if len(conflicts) != 1 else ''} {scope}:"]
        for conflict in conflicts:
            lines.append(f"- {conflict.get('message')}")
        lines.append("Options: leave the first event early, arrive late to the second, move one event, or skip one. Tell me which you prefer and I'll update it.")
        return "\n".join(lines)

    # ---------------------------------------------------------------- free slots
    def _handle_free_slots(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        day = extract_date(message, ctx.now) or ctx.now.date()
        duration = 60
        match = re.search(r"(\d+)\s*(min|mins|minutes|hour|hours|hr|hrs)\b", lower)
        if match:
            value = int(match.group(1))
            duration = value * 60 if match.group(2).startswith(("hour", "hr")) else value
        elif "an hour" in lower or "1 hour" in lower:
            duration = 60
        args: dict[str, Any] = {"date": day.isoformat(), "duration_minutes": duration}
        if "morning" in lower:
            args["day_start"], args["day_end"] = "08:00", "12:00"
        elif "afternoon" in lower:
            args["day_start"], args["day_end"] = "12:00", "17:00"
        elif "evening" in lower:
            args["day_start"], args["day_end"] = "17:00", "22:00"
        elif "after" in lower and extract_time(message):
            t = extract_time(message)
            args["day_start"] = t.strftime("%H:%M")
        result = self._call(ctx, trace, actions, "find_free_slots", args)
        if not result.get("ok"):
            return f"I couldn't find free slots: {result.get('error')}"
        slots = result.get("slots") or []
        if not slots:
            return f"No free slot of {duration} minutes on {human_date(day)} between {args.get('day_start', '09:00')} and {args.get('day_end', '21:00')}."
        lines = [f"Free slots on {human_date(day)} for at least {duration} min:"]
        for slot in slots[:8]:
            lines.append(f"- {self._time(parse_datetime(slot['start'], ctx.timezone))} to {self._time(parse_datetime(slot['end'], ctx.timezone))}")
        if len(slots) > 8:
            lines.append(f"...and {len(slots) - 8} more.")
        return "\n".join(lines)

    # -------------------------------------------------------------------- travel
    def _handle_travel(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        origin: str | None = None
        destination: str | None = None
        match = re.search(r"\bfrom\s+(.+?)\s+to\s+(.+?)(?=\s+(?:by|at|before|arrive|so|if)\b|[,.!?]|$)", message, flags=re.IGNORECASE)
        if match:
            origin, destination = match.group(1).strip(), match.group(2).strip()
        else:
            match = re.search(r"\breach\s+(.+?)\s+from\s+(.+?)(?=\s+(?:by|at|before)\b|[,.!?]|$)", message, flags=re.IGNORECASE)
            if match:
                destination, origin = match.group(1).strip(), match.group(2).strip()
            else:
                match = re.search(r"\breach\s+(.+?)(?=\s+(?:by|before|at)\b|[,.!?]|$)", message, flags=re.IGNORECASE)
                if match:
                    destination = match.group(1).strip()
        event = None
        if not destination:
            event = self._find_event(ctx, message)
            if event:
                destination = normalize_location(event.get("location")).get("name", "").strip() or None
                origin = "Home"
        if not destination:
            return (
                "Tell me the route, like: \"How long from Home to Taj Hotel if I need to reach by 7 pm?\" "
                "I'll estimate travel time and when to leave."
            )
        origin = origin or "Home"
        arrive_by = None
        depart_at = None
        parsed = self._datetime_phrase(ctx, message)
        if parsed:
            if re.search(r"\b(by|reach|arrive|before|at)\b", lower) and re.search(r"\b(by|reach|arrive|before)\b", lower):
                arrive_by = iso(parsed)
            elif re.search(r"\bleave\b", lower):
                depart_at = iso(parsed)
            else:
                arrive_by = iso(parsed)
        elif event:
            arrive_by = event.get("start")
        args: dict[str, Any] = {"origin": origin, "destination": destination}
        if arrive_by:
            args["arrive_by"] = arrive_by
        if depart_at:
            args["depart_at"] = depart_at
        result = self._call(ctx, trace, actions, "estimate_travel", args)
        if not result.get("ok"):
            return f"I couldn't estimate that trip: {result.get('error')}"
        lines = [
            f"From {result.get('origin')} to {result.get('destination')} ({result.get('mode')}): "
            f"about {result.get('distance_km')} km, {result.get('travel_minutes')} min travel "
            f"+ {result.get('buffer_minutes')} min buffer."
        ]
        if result.get("depart_by_label"):
            lines.append(f"Leave by {result['depart_by_label']} to arrive by {result.get('arrive_by_label')}.")
        if result.get("depart_at_label"):
            lines.append(f"If you leave at {result['depart_at_label']}, you'll arrive around {result.get('estimated_arrival_label')}.")
        if result.get("notes"):
            lines.append(" ".join(result["notes"]))
        lines.append("This is an estimate, not live traffic — add extra time for peak hours and events.")
        return "\n".join(lines)

    def _datetime_phrase(self, ctx: ToolContext, text: str) -> datetime | None:
        parsed = parse_natural_datetime(text, ctx.timezone, now=ctx.now)
        if parsed:
            dt, _ = parsed
            if dt < ctx.now and not re.search(r"\b(today|tonight|now)\b", text.lower()):
                dt += timedelta(days=1)
            return dt
        t = extract_time(text)
        if t:
            dt = datetime.combine(ctx.now.date(), t, tzinfo=ctx.now.tzinfo)
            if dt < ctx.now:
                dt += timedelta(days=1)
            return dt
        return None

    # --------------------------------------------------------------- invitation
    def _handle_invitation(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        plan = self._find_plan(ctx, message)
        if not plan:
            return "I don't have a plan to make an invitation from yet. Say something like \"Plan a birthday party for 20 people with ₹10,000 on 20 Dec\" and I'll create the card."
        result = self._call(ctx, trace, actions, "generate_invitation", {"plan_id": plan["id"]})
        if not result.get("ok"):
            return f"I couldn't generate the invitation: {result.get('error')}"
        lines = [
            f"Here's an invitation card for {plan.get('occasion')} (template: {result.get('template')}):",
            "",
            result.get("text") or "",
            "",
            "A styled HTML card is included in the response for the app to display or download.",
            "Tell me if you want a different theme, message, dress code or RSVP line.",
        ]
        return "\n".join(lines)

    # --------------------------------------------------------------- suggestions
    def _handle_suggestion(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        topic = next((name for name, pattern in SUGGEST_TOPICS.items() if re.search(pattern, lower)), None)
        if not topic:
            return self._help_text()
        fields = extract_plan_fields(message, ctx.now, ctx.timezone)
        headcount = fields.get("headcount") or 20
        budget = fields.get("budget")
        occasion = fields.get("occasion") or ""
        audience = fields.get("audience") or ""
        if topic == "venue":
            args: dict[str, Any] = {"headcount": headcount, "occasion": occasion}
            if fields.get("city"):
                args["city"] = fields["city"]
            if budget:
                args["budget"] = budget
            if re.search(r"\boutdoor|garden|park|terrace|open\s+air\b", lower):
                args["indoor"] = False
            elif re.search(r"\bindoor|inside|hall|home\b", lower):
                args["indoor"] = True
            if re.search(r"\b(virtual|online|video\s*call|zoom|google\s*meet|teams)\b", lower):
                args["online"] = True
            result = self._call(ctx, trace, actions, "suggest_venue", args)
            if not result.get("ok"):
                return f"I couldn't suggest venues: {result.get('error')}"
            options = result.get("options") or []
            if not options:
                return result.get("note") or "No venue matched those filters."
            lines = [f"Venue ideas for {headcount} guests" + (f" in {args.get('city')}" if args.get("city") else "") + ":"]
            for i, option in enumerate(options, 1):
                lines.append(
                    f"{i}. {option['name']} — {option['vibe']}. Fits {option['fits']}; est. {option['estimated_cost_label']} total."
                )
                lines.append(f"   Tip: {option['tips']}")
            lines.append("These are planning estimates, not live venue quotes. Want me to pick one and start a full plan?")
            return "\n".join(lines)

        if topic == "theme":
            result = self._call(ctx, trace, actions, "suggest_theme", {"occasion": occasion, "audience": audience, "budget": budget})
            options = result.get("options") or []
            if not options:
                return "Tell me the occasion and audience, and I'll suggest themes."
            lines = ["Theme ideas:"]
            for i, option in enumerate(options, 1):
                lines.append(f"{i}. {option['name']} — {option['vibe']}")
                lines.append(f"   Decor: {option['decor']}")
                lines.append(f"   Dress code: {option['dress_code']}")
            lines.append(result.get("note") or "")
            return "\n".join(lines).strip()

        if topic == "food":
            args = {"headcount": headcount, "occasion": occasion}
            if budget:
                args["budget"] = budget
            if fields.get("cuisine") or re.search(r"\b(north\s+indian|south\s+indian|chinese|italian|mughlai|continental|pan[- ]?asian|jain|street\s+food|barbecue)\b", lower):
                match = re.search(r"\b(north\s+indian|south\s+indian|chinese|italian|mughlai|continental|pan[- ]?asian|jain|street\s+food|barbecue)\b", lower)
                if match:
                    args["cuisine"] = match.group(1)
            if re.search(r"\b(veg|vegetarian|jain|non[- ]?veg)\b", lower):
                args["dietary"] = re.search(r"\b(veg|vegetarian|jain|non[- ]?veg)\b", lower).group(1)
            result = self._call(ctx, trace, actions, "suggest_food", args)
            options = result.get("options") or []
            if not options:
                return result.get("note") or "No menu matched those filters."
            lines = [f"Food ideas for {headcount} guests" + (f" around {format_currency(result['food_budget_per_head'])}/head for food" if result.get("food_budget_per_head") else "") + ":"]
            for i, option in enumerate(options, 1):
                lines.append(f"{i}. {option['name']} — {option['per_head_label']}/head, est. {option['total_estimate_label']} total.")
                lines.append(f"   Menu: {', '.join(option['menu'])}")
            lines.append(result.get("note") or "")
            return "\n".join(lines).strip()

        if topic == "games":
            args = {"occasion": occasion, "audience": audience, "headcount": headcount}
            result = self._call(ctx, trace, actions, "suggest_games", args)
            options = result.get("options") or []
            if not options:
                return "Tell me who's coming (kids, family, friends or colleagues) and I'll suggest games."
            lines = ["Game ideas:"]
            for option in options:
                lines.append(f"- {option['name']} ({option['minutes']} min, {option['group']} players) — {option['desc']}")
            lines.append(result.get("icebreaker") or "")
            lines.append(result.get("note") or "")
            return "\n".join(line for line in lines if line).strip()

        if topic == "gifts":
            result = self._call(ctx, trace, actions, "suggest_gifts", {
                "occasion": occasion, "headcount": headcount, "budget": budget, "audience": audience or occasion,
            })
            options = result.get("options") or []
            lines = [f"Return gift ideas for {result.get('audience_group')}:"]
            if result.get("return_gift_budget"):
                lines.append(f"Gift budget: {result['return_gift_budget']} total (~{result.get('per_gift_budget')} per gift).")
            for option in options:
                lines.append(f"- {option['name']} ({option['price_range']})")
            lines.append(result.get("note") or "")
            return "\n".join(lines).strip()

        if topic == "dress":
            result = self._call(ctx, trace, actions, "suggest_dress_code", {"occasion": occasion, "theme": fields.get("theme") or ""})
            options = result.get("options") or []
            if not options:
                return "Tell me the occasion and theme, and I'll suggest a dress code."
            lines = ["Dress code ideas:"]
            for option in options:
                lines.append(f"- {option['name']}: {option['desc']}")
                lines.append(f"  Tip: {option['notes']}")
            return "\n".join(lines)

        if topic == "budget":
            total = budget
            if not total:
                plan = self._find_plan(ctx, message)
                if plan:
                    total = int(plan.get("budget") or 0)
                    headcount = int(plan.get("headcount") or headcount)
                    occasion = occasion or str(plan.get("occasion") or "")
            if not total:
                return "What's the total budget? For example: \"Split a budget of ₹20,000 for 30 guests for a birthday\"."
            result = self._call(ctx, trace, actions, "budget_breakdown", {
                "total": total, "headcount": headcount, "occasion": occasion,
                "venue_kind": "home" if "home" in lower else "venue",
            })
            lines = [f"Budget split for {result['total_label']} ({headcount} guests, about {result['per_head_label']} per head):"]
            for category in result.get("categories") or []:
                lines.append(f"- {category['category']}: {category['amount_label']} ({category['share_percent']}%)")
            lines.append(result.get("note") or "")
            return "\n".join(lines).strip()

        return self._help_text()

    # -------------------------------------------------------------------- plans
    def _handle_plan_start(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        fields = extract_plan_fields(message, ctx.now, ctx.timezone)
        if re.search(r"\b(suggest|no\s+venue|no\s+place|you\s+(choose|pick|decide|suggest)|any\s+place|doesn'?t\s+matter|not\s+sure\s+where)\b", lower):
            fields["_venue_pref"] = "suggest"
        if re.search(r"\bindoor\b", lower):
            fields["_indoor"] = "true"
        elif re.search(r"\boutdoor|garden|open\s+air\b", lower):
            fields["_indoor"] = "false"
        if re.search(r"\b(virtual|online|video\s*call|zoom|google\s*meet|teams)\b", lower):
            fields["_online"] = "true"
        if extract_time(message):
            fields["start_time"] = extract_time(message).strftime("%H:%M")
        if not fields.get("occasion"):
            fields["occasion"] = extract_occasion(message) or None
            if not fields["occasion"]:
                fields.pop("occasion", None)
        missing = self._missing_plan_fields(fields)
        if missing:
            self._set_pending(ctx, {"type": "plan", "fields": self._clean_fields(fields), "stage": "details"})
            return self._ask_plan_field(missing[0])
        if not fields.get("venue") and fields.get("_venue_pref") != "suggest":
            self._set_pending(ctx, {"type": "plan", "fields": self._clean_fields(fields), "stage": "venue", "venue_asked": True})
            return "Do you already have a venue in mind, or should I suggest a few options?"
        return self._finish_plan(ctx, fields, trace, actions)

    def _continue_plan(self, ctx: ToolContext, pending: dict[str, Any], message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        if re.match(r"^(cancel|never\s+mind|forget\s+it|stop|no\s+thanks)\b", lower):
            self._clear_pending(ctx)
            return "Okay, I've dropped the plan."
        fields = dict(pending.get("fields") or {})
        stage = pending.get("stage", "details")

        if stage == "venue":
            if re.search(r"\b(\d{1,4})\s*(people|persons?|guests?|friends?|family)\b", lower) or re.search(r"\b(budget|₹|rs|inr)\b", lower):
                parsed = extract_plan_fields(message, ctx.now, ctx.timezone)
                for key, value in self._clean_fields(parsed).items():
                    fields[key] = value
                if fields.get("venue"):
                    return self._finish_plan(ctx, fields, trace, actions)
                self._set_pending(ctx, {"type": "plan", "fields": fields, "stage": "venue", "venue_asked": True})
                missing = self._missing_plan_fields(fields)
                if missing:
                    return self._ask_plan_field(missing[0])
                return "Got it. Do you already have a venue in mind, or should I suggest a few options?"
            venue = self._parse_venue_reply(message, lower)
            if venue == "ASK":
                self._set_pending(ctx, {"type": "plan", "fields": fields, "stage": "venue", "venue_asked": True})
                return "What's the venue name? Or say \"suggest\" and I'll pick a few options."
            if venue:
                fields["venue"] = venue
            else:
                fields["_venue_pref"] = "suggest"
            return self._finish_plan(ctx, fields, trace, actions)

        parsed = extract_plan_fields(message, ctx.now, ctx.timezone)
        for key, value in self._clean_fields(parsed).items():
            if key == "topic":
                continue
            fields[key] = value
        if re.search(r"\b(suggest|you\s+(choose|pick|decide)|no\s+venue|no\s+place|any\s+place)\b", lower):
            fields["_venue_pref"] = "suggest"
        if re.search(r"\b(virtual|online|video\s*call|zoom|google\s*meet|teams)\b", lower):
            fields["_online"] = "true"
        if extract_time(message) and re.search(r"\b(at|around|by|from)\b", lower):
            fields["start_time"] = extract_time(message).strftime("%H:%M")
        missing = self._missing_plan_fields(fields)
        if missing:
            self._set_pending(ctx, {"type": "plan", "fields": fields, "stage": "details"})
            known = []
            if fields.get("occasion"):
                known.append(str(fields["occasion"]))
            if fields.get("date"):
                try:
                    known.append(human_date(fields["date"]))
                except Exception:
                    pass
            prefix = f"Got it — {' on '.join(known)}. " if known else ""
            return prefix + self._ask_plan_field(missing[0])
        if not fields.get("venue") and fields.get("_venue_pref") != "suggest":
            self._set_pending(ctx, {"type": "plan", "fields": fields, "stage": "venue", "venue_asked": True})
            return "Do you already have a venue in mind, or should I suggest a few options?"
        return self._finish_plan(ctx, fields, trace, actions)

    def _missing_plan_fields(self, fields: dict[str, Any]) -> list[str]:
        return [key for key in ("occasion", "date", "headcount", "budget") if not fields.get(key)]

    def _ask_plan_field(self, key: str) -> str:
        return {
            "occasion": "What's the occasion? (birthday, anniversary, Diwali party, farewell…)",
            "date": "When is it? Give me a date like \"25 Dec\" or \"next Saturday\".",
            "headcount": "How many guests are you expecting?",
            "budget": "What's your total budget in ₹?",
        }.get(key, "Tell me a bit more about the event.")

    def _clean_fields(self, fields: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in fields.items() if value not in (None, "")}

    def _parse_venue_reply(self, message: str, lower: str) -> str | None:
        if re.search(r"\b(suggest|recommend|options?|ideas?|you\s+(choose|pick|decide)|any\s+place|anywhere|doesn'?t\s+matter|not\s+sure|no\s+idea|no\s+venue|no\s+place|don'?t\s+have|dont\s+have|haven'?t\s+decided)\b", lower):
            return None
        if re.fullmatch(r"(yes|yeah|yep|i\s+do|i\s+have|yes\s+i\s+do)[!.\s]*", lower):
            return "ASK"
        cleaned = re.sub(
            r"^(yes|yeah|sure|ok|okay)[,\s]+|^(i\s+have|we\s+have|we've\s+booked|i've\s+booked|it'?s|venue\s+is|venue\s*:)\s*",
            "",
            message.strip(),
            flags=re.IGNORECASE,
        ).strip(" .!,")
        cleaned = re.sub(r"^(at|in)\s+", "", cleaned, flags=re.IGNORECASE).strip(" .!,")
        if not cleaned or cleaned.lower() in {"yes", "yeah", "a venue", "a place"}:
            return "ASK"
        return cleaned

    def _finish_plan(self, ctx: ToolContext, fields: dict[str, Any], trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        venue = fields.get("venue")
        if not venue:
            venue = "suggest"
        args: dict[str, Any] = {
            "occasion": fields.get("occasion"),
            "date": fields.get("date"),
            "headcount": int(fields.get("headcount") or 0),
            "budget": int(fields.get("budget") or 0),
            "venue": venue,
        }
        for key, target in (("start_time", "start_time"), ("audience", "audience"), ("city", "city"), ("theme", "theme")):
            if fields.get(key):
                args[target] = fields[key]
        if fields.get("_indoor") in {"true", "false"}:
            args["indoor"] = fields["_indoor"] == "true"
        if fields.get("_online") == "true":
            args["online"] = True
        if fields.get("_venue_pref") == "suggest":
            args["venue"] = "suggest"
        result = self._call(ctx, trace, actions, "create_plan", args)
        if not result.get("ok"):
            self._set_pending(ctx, {"type": "plan", "fields": self._clean_fields(fields), "stage": "details"})
            return f"I couldn't create the plan: {result.get('error')} Tell me what to change and I'll try again."
        self._clear_pending(ctx)
        return self._summarize_plan(ctx, result)

    def _summarize_plan(self, ctx: ToolContext, result: dict[str, Any]) -> str:
        plan = result["plan"]
        lines = [
            f"Plan ready for {plan.get('occasion')} on {plan.get('date_display') or plan.get('date')}"
            + (f" at {plan.get('time_display')}" if plan.get("time_display") else "")
            + f" · {plan.get('headcount')} guests · {format_currency(plan.get('budget'), ctx.currency)} budget."
        ]
        venue = plan.get("venue")
        if venue:
            if plan.get("venue_status") == "suggested":
                lines.append(f"Venue idea: {venue} (a starting suggestion — tell me if you have a place).")
            else:
                lines.append(f"Venue: {venue}.")
            if plan.get("venue_suggestions"):
                alt = [item["name"] for item in plan["venue_suggestions"][1:3]]
                if alt:
                    lines.append("Other venue options: " + ", ".join(alt) + ".")
        lines.append(f"Theme: {plan.get('theme')} · Dress code: {plan.get('dress_code')}")
        cuisine = plan.get("cuisine")
        menu = plan.get("menu") or []
        if cuisine:
            lines.append(f"Food: {cuisine}" + (f" — {', '.join(menu[:6])}" if menu else "") + ".")
        games = plan.get("games") or []
        if games:
            lines.append("Games: " + ", ".join(game["name"] for game in games[:4]) + ".")
        gifts = plan.get("return_gifts") or {}
        gift_options = gifts.get("options") or []
        if gift_options:
            per_gift = f" (~{gifts['per_gift_budget']} per gift)" if gifts.get("per_gift_budget") else ""
            lines.append("Return gifts" + per_gift + ": " + ", ".join(option["name"] for option in gift_options[:3]) + ".")
        breakdown = plan.get("budget_breakdown") or {}
        if breakdown.get("categories"):
            lines.append("Budget split: " + " · ".join(
                f"{item['category']} {item['amount_label']}" for item in breakdown["categories"][:5]
            ) + ".")
        invitation = (plan.get("invitation") or {}).get("text")
        if invitation:
            lines.append("")
            lines.append("Invitation card:")
            lines.extend(invitation.split("\n"))
        lines.append("")
        lines.append("I also saved a checklist and timeline in the plan, and added the event to your calendar with reminders.")
        conflicts = result.get("conflicts") or []
        if conflicts:
            lines.append("Heads up — clashes:")
            for conflict in conflicts[:3]:
                lines.append(f"- {conflict.get('message')}")
        lines.append(f"Plan ID: {plan.get('id')}")
        lines.append("Ask me to change the budget, date, venue, theme or headcount, or say \"show invitation\" for the styled card.")
        return "\n".join(lines)

    def _handle_list_plans(self, ctx: ToolContext, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        result = self._call(ctx, trace, actions, "list_plans", {})
        plans = result.get("plans") or []
        if not plans:
            return "You don't have any saved plans yet. Say \"Plan a birthday party for 20 people with ₹10,000 on 20 Dec\" to start one."
        lines = [f"Your plans ({len(plans)}):"]
        for plan in plans[:12]:
            lines.append(
                f"- {plan.get('occasion')} — {plan.get('date_display') or plan.get('date')} · "
                f"{plan.get('headcount')} guests · {format_currency(plan.get('budget'), ctx.currency)} · "
                f"Venue: {plan.get('venue')} · Plan ID: {plan.get('id')}"
            )
        return "\n".join(lines)

    # ----------------------------------------------------------------- festivals
    def _handle_festival(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str | None:
        typed_lower = getattr(self, "_typed_lower", lower)
        has_attachments = getattr(self, "_has_attachments", False)
        festival = self._find_festival_name(typed_lower)
        mentions_festival = festival is not None or "festival" in typed_lower
        if not mentions_festival:
            return None
        if re.search(r"\b(when\s+is|when's|what\s+date|date\s+of|which\s+day)\b", typed_lower):
            if not festival:
                return self._handle_list_festivals(ctx, lower, trace, actions)
            args: dict[str, Any] = {"name": festival}
            year = re.search(r"\b(20\d{2})\b", lower)
            if year:
                args["year"] = int(year.group(1))
            result = self._call(ctx, trace, actions, "festival_lookup", args)
            if not result.get("ok"):
                return f"I couldn't look that up: {result.get('error')}"
            target = date.fromisoformat(result["date"])
            approx = "" if result.get("verified", True) else " It follows the lunar calendar, so it can shift by a day by region."
            return (
                f"{result['name']} is on {human_date(target)} ({target.strftime('%A')}).{approx} "
                f"Want me to add it to your calendar? Say \"mark {result['name']} on my calendar\"."
            )
        explicit_event_details = bool(re.search(r"\b(party|event|celebration|dinner|lunch|pooja|puja|gathering|get[-\s]?together)\b", typed_lower)) or bool(re.search(r"\b(?:on|at|tomorrow|today|tonight)\s+(?:\d|next|this|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|\d{1,2})", typed_lower))
        mark_requested = bool(re.search(r"\b(mark|add|put|save)\b", typed_lower)) and not explicit_event_details and (
            re.search(r"\bcalendar\b", typed_lower) or re.search(r"\bfestival\b", typed_lower) or re.fullmatch(r"(mark|add)\s+.+", typed_lower)
        )
        if has_attachments and not re.search(r"\b(mark|festival)\b", typed_lower):
            mark_requested = False
        if mark_requested:
            if not festival:
                return "Which festival should I mark? " + "Known ones include " + ", ".join(festival_names()[:12]) + "."
            result = self._call(ctx, trace, actions, "mark_festival", {"name": festival})
            if not result.get("ok"):
                return f"I couldn't mark that festival: {result.get('error')}"
            if not result.get("created"):
                return result.get("message") or f"{festival} is already on your calendar."
            target = date.fromisoformat(result["festival"]["date"])
            approx = "" if result["festival"].get("verified", True) else " (lunar date — can shift by a day by region)"
            return f"Marked {result['festival']['name']} on {human_date(target)}{approx}. It's an all-day event with a reminder a day before."
        if "festival" in typed_lower and re.search(r"\b(list|show|upcoming|next|see|any|all)\b", typed_lower) or typed_lower in {"festivals", "upcoming festivals"}:
            return self._handle_list_festivals(ctx, lower, trace, actions)
        if festival and not re.search(r"\b(party|event|add|create|schedule|plan|host)\b", lower):
            result = self._call(ctx, trace, actions, "festival_lookup", {"name": festival})
            if result.get("ok"):
                target = date.fromisoformat(result["date"])
                approx = "" if result.get("verified", True) else " (approx — lunar date can shift by a day by region)"
                return (
                    f"The next {result['name']} is on {human_date(target)} ({target.strftime('%A')}){approx}. "
                    f"Want me to add it to your calendar or help you plan for it?"
                )
        return None

    def _handle_list_festivals(self, ctx: ToolContext, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        days = 365
        if re.search(r"\b(2|two)\s+years?\b", lower):
            days = 730
        result = self._call(ctx, trace, actions, "list_festivals", {"days": days})
        festivals = result.get("festivals") or []
        if not festivals:
            return "No major festivals in the next year."
        lines = [f"Upcoming festivals (next {days} days):"]
        for item in festivals[:18]:
            target = date.fromisoformat(item["date"])
            approx = " (approx)" if not item.get("verified", True) else ""
            lines.append(f"- {item['name']}: {human_date(target)}{approx}")
        lines.append("Say \"mark Diwali on my calendar\" to add one, or \"plan a Diwali party\" to start planning.")
        return "\n".join(lines)

    def _find_festival_name(self, lower: str) -> str | None:
        names = sorted(festival_names(), key=len, reverse=True)
        for name in names:
            if name.lower() in lower:
                return name
        aliases = {"xmas": "Christmas", "deepavali": "Diwali", "bhaidooj": None, "rakhi": "Raksha Bandhan", "garba": "Navratri", "dussehra": "Durga Puja", "bakrid": "Eid al-Adha", "uttarayan": "Makar Sankranti", "sankranti": "Makar Sankranti", "pongal": "Makar Sankranti"}
        for alias, canonical in aliases.items():
            if alias in lower and canonical:
                return canonical
        return None

    # ------------------------------------------------------------------ reminders
    def _handle_list_reminders(self, ctx: ToolContext, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        result = self._call(ctx, trace, actions, "list_reminders", {})
        if not result.get("ok"):
            return f"I couldn't load your reminders: {result.get('error')}"
        reminders = result.get("reminders") or []
        if not reminders:
            return "You have no upcoming reminders. Say \"Remind me 1 hour before the birthday party\" to set one."
        lines = [f"Your upcoming reminders ({len(reminders)}):"]
        for reminder in reminders[:20]:
            trigger = parse_datetime(reminder.get("trigger_at"), ctx.timezone)
            when = human_dt(trigger, ctx.timezone) if trigger else str(reminder.get("trigger_at") or "")
            before = f" ({reminder.get('minutes_before')} min before)" if reminder.get("minutes_before") else ""
            lines.append(f"- {reminder.get('title')} — {when}{before}")
        return "\n".join(lines)

    def _handle_reminder(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        if "before" in lower:
            event = self._find_event(ctx, message)
            minutes = 60
            match = re.search(r"(\d+)\s*(min|mins|minutes|hour|hours|hr|hrs|day|days)\b", lower)
            if match:
                value = int(match.group(1))
                unit = match.group(2)
                if unit.startswith("day"):
                    minutes = value * 1440
                elif unit.startswith(("hour", "hr")):
                    minutes = value * 60
                else:
                    minutes = value
            if not event:
                return "Which event should I remind you about? Tell me its title, e.g. \"Remind me 30 minutes before the dentist appointment\"."
            result = self._call(ctx, trace, actions, "create_reminder", {"event_id": event["id"], "minutes_before": minutes})
            if not result.get("ok"):
                return f"I couldn't set the reminder: {result.get('error')}"
            return f"Reminder set for {result['trigger_at_label']} — {minutes} minutes before {event['title']}."
        parsed = parse_event_text(message, now=ctx.now, tz_name=ctx.timezone)
        title = "Reminder"
        match = re.search(r"remind\s+me\s+(?:to|about|that)\s+(.+?)(?:\s+(?:at|on|tomorrow|today|tonight|by|next)\b|$)", message, flags=re.IGNORECASE)
        if match:
            title = match.group(1).strip(" .,!") or "Reminder"
        when = self._datetime_phrase(ctx, message)
        if not when and parsed.get("start"):
            when = parse_datetime(parsed["start"], ctx.timezone)
        if not when:
            return "When should I remind you? For example: \"Remind me to call mom tomorrow at 6 pm\" or \"Remind me 1 hour before the dentist appointment\"."
        result = self._call(ctx, trace, actions, "create_reminder", {"title": title[:80], "trigger_at": iso(when)})
        if not result.get("ok"):
            return f"I couldn't set the reminder: {result.get('error')}"
        return f"Reminder set: {title} — {result['trigger_at_label']}."

    # -------------------------------------------------------------------- events
    def _find_event(self, ctx: ToolContext, text: str) -> dict[str, Any] | None:
        id_match = re.search(r"\b[0-9a-f]{32}\b", text)
        if id_match:
            event = self.store.get_event(ctx.user_id, id_match.group(0))
            if event:
                return event
        events = self.store.list_events(ctx.user_id, limit=500)
        if not events:
            return None
        message_tokens = self._tokens(text)
        if not message_tokens:
            return None
        best = None
        best_score = 0.0
        for event in events:
            title_tokens = self._tokens(str(event.get("title") or ""))
            if not title_tokens:
                continue
            overlap = len(message_tokens & title_tokens)
            score = overlap * 2.0
            title_lower = str(event.get("title") or "").lower()
            if title_lower and title_lower in text.lower():
                score += 4
            location_tokens = self._tokens(str(normalize_location(event.get("location")).get("name") or ""))
            score += 0.5 * len(message_tokens & location_tokens)
            if score > best_score:
                best, best_score = event, score
        return best if best_score >= 2.0 else None

    def _find_plan(self, ctx: ToolContext, text: str) -> dict[str, Any] | None:
        plans = self.store.list_plans(ctx.user_id, limit=200)
        if not plans:
            return None
        message_tokens = self._tokens(text)
        best = None
        best_score = 0.0
        for plan in plans:
            tokens = self._tokens(str(plan.get("occasion") or "")) | self._tokens(str(plan.get("venue") or ""))
            score = len(message_tokens & tokens) * 2.0
            if str(plan.get("occasion") or "").lower() in text.lower():
                score += 3
            if score > best_score:
                best, best_score = plan, score
        if best and best_score >= 2.0:
            return best
        if len(plans) == 1:
            return plans[0]
        return plans[-1]

    @staticmethod
    def _tokens(text: str) -> set[str]:
        normalized = re.sub(r"'s\b", "", (text or "").lower())
        return {token for token in re.findall(r"[a-z0-9]+", normalized) if len(token) > 1 and token not in STOP_WORDS}

    @staticmethod
    def _valid_title(title: str) -> bool:
        if not title:
            return False
        cleaned = title.strip().lower()
        if cleaned in {"untitled event", "event", "new event"}:
            return False
        return len(re.sub(r"[^a-z]", "", cleaned)) >= 2

    @staticmethod
    def _time(value: datetime | None) -> str:
        if not value:
            return ""
        return value.strftime("%I:%M %p").lstrip("0")

    # ----------------------------------------------------------- pending events
    def _continue_event(self, ctx: ToolContext, pending: dict[str, Any], message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        if re.match(r"^(cancel|never\s+mind|forget\s+it|stop|no\s+thanks)\b", lower):
            self._clear_pending(ctx)
            return "Okay, I didn't add it."
        draft = dict(pending.get("draft") or {})
        parsed = parse_event_text(message, now=ctx.now, tz_name=ctx.timezone)
        for key in ("start", "end", "all_day"):
            if parsed.get(key):
                draft[key] = parsed[key]
        if parsed.get("location"):
            draft["location"] = parsed["location"]
        if re.search(r"\b(called|titled|named)\b", lower):
            if self._valid_title(parsed.get("title") or ""):
                draft["title"] = parsed["title"]
        elif not self._valid_title(draft.get("title") or "") and self._valid_title(parsed.get("title") or "") and not self._dateish(message):
            draft["title"] = parsed["title"]
        if parsed.get("category") and parsed["category"] != "custom" and draft.get("category") in {None, "", "custom"}:
            draft["category"] = parsed["category"]
        if re.search(r"\b(all[\s-]?day)\b", lower):
            draft["all_day"] = True
        category = pending.get("category") or draft.get("category") or classify_event(message)
        if not self._valid_title(draft.get("title") or ""):
            draft["title"] = ""
        if draft.get("title") and draft.get("start"):
            return self._save_event_from_draft(ctx, draft, category, message, trace, actions, pending)
        self._set_pending(ctx, {"type": "event", "draft": {**draft, "category": category}})
        if not draft.get("title"):
            return "What should I call this event?"
        return f"Got \"{draft['title']}\". When is it? Give me the date and time (for example: 25 Dec at 7 pm)."

    def _dateish(self, text: str) -> bool:
        cleaned = re.sub(
            r"\b(today|tomorrow|tonight|next|this|coming|at|on|in|of|the|from|to|by|am|pm|monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
            r"jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|sep|sept|september|oct|october|nov|november|dec|december)\b",
            "",
            (text or "").lower(),
        )
        cleaned = re.sub(r"[\d:,\-/]+", "", cleaned)
        return len(cleaned.strip()) < 2


    # --------------------------------------------------------- extended workflows
    def _handle_extended_intents(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str | None:
        # Reminder management (simple "remind me" and "list reminders" remain with the classic handlers).
        if re.search(r"\breminders?\b", lower) and re.search(r"\b(snooze|postpone|delete|cancel|complete|mark\s+done|mark\s+as\s+done|update)\b", lower):
            return self._extended_reminder(ctx, message, lower, trace, actions)
        if re.search(r"\bschedule\s+(?:some\s+)?reminders?\b|\bremind\s+me\s+.*\b(?:and|,)\s*\d+\s*(?:min|mins|minutes|hour|hours|day|days)\b", lower):
            return self._extended_reminder(ctx, message, lower, trace, actions)
        if re.search(r"\b(aws|amazon)\b.*\b(status|integration|configured|services?)\b|\b(agentcore|bedrock|ses|lambda)\b.*\b(status|configured)\b|\baws\s+status\b", lower):
            result = self._call(ctx, trace, actions, "aws_integration_status", {})
            return self._extended_cloud_reply(result)
        if re.search(r"\b(cloud|lambda)\s+operation\b|\b(?:run|invoke)\s+(?:the\s+)?(?:lambda|ops|cloud)\b", lower):
            operation = "calendar"
            for key in ("calendar", "gift", "event", "budget", "reminder"):
                if key in lower:
                    operation = key
                    break
            result = self._call(ctx, trace, actions, "cloud_operation", {"operation": operation})
            if result.get("ok"):
                return f"The AWS worker handled '{operation}': {result.get('response')}"
            return result.get("note") or f"AWS worker is unavailable: {result.get('error')}"
        if re.search(r"\b(agentcore|cloud)\s+memory\b", lower):
            adapter_result = self._call(ctx, trace, actions, "cloud_memory", {"action": "recall", "query": message})
            if adapter_result.get("ok"):
                records = adapter_result.get("records") or []
                return f"AgentCore memory is not configured locally." if not adapter_result.get("configured") else (f"Recalled {len(records)} AgentCore memory record(s)." if records else "No matching AgentCore memories found.")
            return f"AgentCore memory recall failed: {adapter_result.get('error')}"

        # Guest operations
        if re.search(r"\b(rsvp|check[\s-]?in|guest\s+list|guestlist|add\s+(?:a\s+)?guests?|remove\s+guest|guest\s+summary|guests?\s+for\b|invite\s+guests?|send\s+(?:the\s+)?invit\w*\s+to\s+guests?|guest\s+invitations?)\b", lower) or (re.search(r"\bgenerate\b.*\binvit\w*\b", lower) and re.search(r"\bguests?\b", lower)):
            return self._extended_guests(ctx, message, lower, trace, actions)
        if re.search(r"\btasks?\b|\bto[\s-]?do\b|\bchecklist\b", lower) and re.search(r"\b(add|create|list|show|my|complete|done|remove|delete|update|assign|pending)\b", lower) and not re.search(r"\bplan\s+(?:a|an|my)\b", lower):
            return self._extended_tasks(ctx, message, lower, trace, actions)

        # Shopping, gifts, expenses
        if re.search(r"\bshopping\b|\bbuy\b|\bpurchase\b.*\b(?:list|items?|for)\b", lower) and re.search(r"\b(list|add|show|update|bought|purchased|ordered|remove|delete|summary|remaining)\b", lower):
            return self._extended_shopping(ctx, message, lower, trace, actions)
        if re.search(r"\bgifts?\b", lower) and re.search(r"\b(track|tracker|list|add|bought|purchased|wrapped|given|summary|remove|delete|update)\b", lower):
            return self._extended_gifts(ctx, message, lower, trace, actions)
        if re.search(r"\brecommend\b.*\bgift", lower) or re.search(r"\bgift\s+(?:ideas?\s+)?for\s+(?:my\s+)?\w+", lower) and not re.search(r"\breturn\s+gifts?\b", lower):
            return self._extended_gift_recommendation(ctx, message, lower, trace, actions)
        if re.search(r"\bexpenses?\b|\bspent\b|\bpaid\b.*\b(?:for|on)\b|\bbudget\s+summary\b|\bwho\s+owes\b|\bsplit\s+(?:the\s+)?(?:bill|cost|expenses?)\b|\bsplit\b.*\b(?:between|among)\b", lower):
            return self._extended_finance(ctx, message, lower, trace, actions)

        # Preferences, memory, personalised recommendations, proactive reports
        if re.search(r"\bpreferences?\b|\bfavou?rite\s+(?:cuisine|theme|colou?r|gift)\b", lower) and re.search(r"\b(my|set|update|show|get|remember|save|change)\b", lower):
            return self._extended_preferences(ctx, message, lower, trace, actions)
        if re.search(r"\b(remember\s+(?:that|this)|what\s+do\s+you\s+(?:remember|know\s+about\s+me)|forget\s+(?:that|about)|my\s+memories|saved\s+memories)\b", lower):
            return self._extended_memory(ctx, message, lower, trace, actions)
        if re.search(r"\b(personalised|personalized|for\s+me|tailored)\b.*\b(recommend\w*|suggest\w*|ideas?)\b|\brecommend\w*\b.*\bfor\s+me\b", lower):
            return self._extended_personalized(ctx, message, lower, trace, actions)
        if re.search(r"\bproactive\b|\bwhat\s+should\s+i\s+(?:do|focus\s+on|plan)\s+next\b|\bplanning\s+brief\b|\bmy\s+brief\b", lower):
            return self._extended_brief(ctx, message, lower, trace, actions)
        if re.search(r"\b(notification\s+)?digest\b|\bwhat\s+needs\s+my\s+attention\b|\bdaily\s+briefing\b", lower):
            return self._extended_digest(ctx, message, lower, trace, actions)
        if re.search(r"\b(post[\s-]?event|after[\s-]?event|event\s+recap|party\s+recap|how\s+did\s+(?:it|the\s+event)\s+go|thank[\s-]?you\s+(?:notes?|drafts?))\b", lower):
            return self._extended_post_event(ctx, message, lower, trace, actions)

        # Calendar extensions
        if re.search(r"\bduplicate\s+events?\b|\bsame\s+event\s+twice\b|\bduplicates?\b.*\bcalendar\b", lower):
            result = self._call(ctx, trace, actions, "detect_duplicate_events", {"action": "scan"})
            if not result.get("ok"):
                return f"I couldn't scan for duplicates: {result.get('error')}"
            groups = result.get("groups") or result.get("duplicates") or []
            return self._extended_duplicate_reply(groups)
        if re.search(r"\b(export\s+(?:my\s+)?(?:calendar|ics)|calendar\s+export|ics\s+(?:file|export)|download\s+calendar)\b", lower):
            result = self._call(ctx, trace, actions, "export_calendar_ics", {})
            if not result.get("ok"):
                return f"I couldn't export the calendar: {result.get('error')}"
            return f"Exported {result.get('count', 0)} event(s) as iCalendar text." + (f"\n\n{result.get('ics')}" if result.get("ics") else "")
        if re.search(r"\b(recurring|repeating|repeat\s+(?:event|this|weekly|monthly|yearly|daily)|every\s+(?:day|week|month|year|monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b", lower) or re.search(r"\bschedule\b.*\b(?:daily|weekly|monthly|yearly)\b.*\b(?:event|meeting|call|class|sync|standup|team)\b", lower):
            return self._extended_recurring(ctx, message, lower, trace, actions)
        if re.search(r"\b(recurring\s+series|series\s+(?:list|update|delete|cancel|skip))\b", lower):
            return self._extended_recurring_manage(ctx, message, lower, trace, actions)
        if re.search(r"\b(alternative\s+slots?|other\s+(?:time|slot)s?|when\s+can\s+i\s+(?:reschedule|move)|reschedule\s+options?|find\s+another\s+time)\b", lower):
            return self._extended_alternatives(ctx, message, lower, trace, actions)
        if re.search(r"\b(schedule\s+summary|summar(?:y|ise)\s+(?:of\s+)?my\s+(?:day|week|month|schedule)|how\s+busy\s+am\s+i|week\s+ahead|my\s+week\s+at\s+a\s+glance)\b", lower) or re.search(r"\b(?:show\s+my\s+|my\s+)?(?:day|week|month)\s+schedule\b", lower):
            return self._extended_schedule_summary(ctx, message, lower, trace, actions)
        if re.search(r"\b(analy[sz]e|check|review)\s+(?:these\s+|my\s+|multiple\s+)?invitations?\b|\b(which|all)\s+invitations?\b|\bcan\s+i\s+(?:attend|make)\s+(?:all|both)\b|\binvitation\s+feasibility\b|\bfeasible\s+combination\b", lower):
            return self._extended_invitation_analysis(ctx, message, lower, trace, actions)
        if re.search(r"\b(extract|parse|split|read)\b.*\b(multiple|several|all|many)\s+(?:events?|invitations?)\b|\bmultiple\s+events?\s+(?:from|in)\b", lower):
            return self._extended_extract_multiple(ctx, message, lower, trace, actions)
        if re.search(r"\badd\s+(?:all\s+)?(?:these|multiple|several)\s+events?\b|\bbulk\s+create\b", lower):
            return self._extended_bulk_create(ctx, message, lower, trace, actions)

        # Festival guide (lookup "when is" remains the classic handler)
        if re.search(r"\b(festival\s+guide|traditions?\s+of|how\s+is\s+.+\s+celebrated|culture\s+of|about\s+the\s+festival|festival\s+food|festival\s+decor|festive\s+traditions?)\b", lower) or re.search(r"\btell\s+me\s+about\s+(?:diwali|holi|christmas|eid|onam|navratri|durga\s+puja|ganesh\s+chaturthi|raksha\s+bandhan|makar\s+sankranti)\b", lower):
            return self._extended_festival_guide(ctx, message, lower, trace, actions)

        # Planning helpers
        if re.search(r"\bplan\s+(?:the\s+)?(?:food|menu|catering|quantities|groceries)\b|\bfood\s+quantities\b|\bcatering\s+plan\b|\bhow\s+much\s+food\b|\bgrocery\s+(?:list|quantities)\b", lower):
            return self._extended_plan_food(ctx, message, lower, trace, actions)
        if re.search(r"\bplan\s+(?:the\s+)?entertainment\b|\bentertainment\s+plan\b|\b(?:music|games|activities)\s+plan\b", lower):
            return self._extended_plan_entertainment(ctx, message, lower, trace, actions)
        if re.search(r"\bplan\s+(?:a\s+|the\s+)?theme\b|\btheme\s+plan\b|\bdecor(?:ation)?\s+plan\b", lower):
            return self._extended_plan_theme(ctx, message, lower, trace, actions)
        if re.search(r"\bcompare\s+(?:the\s+)?venues?\b|\bvenue\s+comparison\b|\bwhich\s+venue\s+is\s+better\b", lower):
            return self._extended_compare_venues(ctx, message, lower, trace, actions)
        return None

    def _extended_brief_reply(self, result: dict[str, Any], kind: str = "brief") -> str:
        if not result.get("ok"):
            return f"I couldn't build the {kind}: {result.get('error')}"
        if result.get("text"):
            return str(result["text"])
        if kind == "planning brief":
            summary = result.get("summary") or {}
            lines = [
                f"Planning brief for the next {result.get('horizon_days', 14)} days: "
                f"{summary.get('upcoming_events', 0)} upcoming event(s), {summary.get('active_plans', 0)} plan(s), "
                f"{summary.get('pending_tasks', 0)} pending task(s), {summary.get('pending_shopping', 0)} shopping item(s), "
                f"{summary.get('pending_gifts', 0)} gift(s) to buy, {summary.get('budget_alerts', 0)} budget alert(s), "
                f"{summary.get('conflicts', 0)} clash(es)."
            ]
            if summary.get("pending_tasks") and not result.get("upcoming_plans"):
                lines.append("Some pending tasks are not linked to an upcoming plan; check their event or plan.")
            priorities = result.get("priorities") or []
            if priorities:
                lines.append("Do next:")
                for item in priorities[:10]:
                    lines.append(f"- [{item.get('priority', 'soon')}] {item.get('message')}")
            else:
                lines.append("Nothing urgent in this window. Add an event or plan and I'll track tasks, shopping and reminders for it.")
            if result.get("weather_note"):
                lines.append(result["weather_note"])
            return "\n".join(lines)
        lines = [str(result.get("message") or result.get("summary") or f"Your {kind}:")]
        for key in ("priorities", "alerts", "upcoming_events", "tasks_due", "shopping_due", "unpaid", "conflicts", "important_dates", "reminders_due"):
            items = result.get(key) or []
            if items:
                lines.append(f"\n{key.replace('_', ' ').title()} ({len(items)}):")
                for item in items[:8]:
                    if isinstance(item, dict):
                        if item.get("message"):
                            lines.append(f"- {item['message']}")
                        else:
                            lines.append("- " + ", ".join(f"{k}: {v}" for k, v in list(item.items())[:4] if not isinstance(v, (dict, list))))
                    else:
                        lines.append(f"- {item}")
        return "\n".join(lines)

    def _extended_cloud_reply(self, result: dict[str, Any]) -> str:
        if not result.get("ok"):
            return f"Could not read AWS status: {result.get('error')}"
        core = result.get("agentcore") or {}
        ses = result.get("ses") or {}
        lam = result.get("lambda") or {}
        return (
            "AWS integration status:\n"
            f"- Region: {result.get('region')}\n"
            f"- Bedrock: model configured={bool((result.get('bedrock') or {}).get('model_id'))}, enabled={(result.get('bedrock') or {}).get('enabled')}\n"
            f"- AgentCore: enabled={core.get('enabled')}, runtime={core.get('runtime')}, memory={core.get('memory')}\n"
            f"- Lambda operations worker configured: {lam.get('ops_function_configured')}\n"
            f"- SES sender configured: {ses.get('sender_configured')}\n"
            f"- Credentials present: {result.get('credentials_present')}\n"
            "All AWS features fail open; local planning tools keep working without credentials."
        )

    def _extended_event_or_plan_args(self, ctx: ToolContext, message: str) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None]:
        args: dict[str, Any] = {}
        plan = None
        event = self._find_event(ctx, message)
        if not event:
            plan = self._find_plan(ctx, message)
            if plan:
                args["plan_id"] = plan["id"]
                if plan.get("event_id"):
                    event = self.store.get_event(ctx.user_id, str(plan["event_id"]))
        else:
            args["event_id"] = event["id"]
            plan = next((p for p in self.store.list_plans(ctx.user_id, limit=500) if p.get("event_id") == event["id"]), None)
            if plan:
                args["plan_id"] = plan["id"]
        return args, event, plan

    def _extended_reminder(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        if re.search(r"\b(snooze|postpone|delete|cancel|complete|mark\s+done|mark\s+as\s+done|update)\b", lower):
            action = "snooze" if "snooze" in lower else "postpone" if "postpone" in lower else "delete" if re.search(r"\b(delete|cancel)\b", lower) else "complete" if re.search(r"\b(complete|done)\b", lower) else "update"
            args: dict[str, Any] = {"action": action}
            if action == "delete":
                args["confirm"] = True
            minutes = re.search(r"(\d+)\s*(min|mins|minutes|hour|hours)", lower)
            if minutes and action in {"snooze", "postpone"}:
                args["minutes"] = int(minutes.group(1)) * (60 if minutes.group(2).startswith("hour") else 1)
            event = self._find_event(ctx, message)
            if event:
                args["event_id"] = event["id"]
            title_match = re.search(r"reminder\s+(?:for|about)\s+(.+)", message, flags=re.IGNORECASE)
            if title_match:
                args["title"] = title_match.group(1).strip(" .!")
            result = self._call(ctx, trace, actions, "manage_reminder", args)
            if not result.get("ok"):
                return f"I couldn't update the reminder: {result.get('error')}"
            return result.get("message") or "Reminder updated."
        args = {}
        event = self._find_event(ctx, message)
        plan = self._find_plan(ctx, message)
        if event:
            args["event_id"] = event["id"]
        elif plan and plan.get("event_id"):
            args["plan_id"] = plan["id"]
        offsets = []
        for value, unit in re.findall(r"(\d+)\s*(min(?:ute)?s?|hours?|hrs?|days?)", lower):
            number = int(value)
            unit = unit.lower()
            offsets.append(number * (1440 if unit.startswith("day") else 60 if unit.startswith(("hour", "hr")) else 1))
        if offsets:
            args["minutes_before"] = offsets
        channels = [channel for channel in ("in_app", "email", "push") if channel.replace("_", " ") in lower or channel in lower]
        if channels:
            args["channels"] = channels
        if re.search(r"\bdaily\b", lower):
            args["repeat"] = "daily"
        elif re.search(r"\bweekly\b", lower):
            args["repeat"] = "weekly"
        if not (args.get("event_id") or args.get("plan_id")):
            return "Which event are these reminders for? Tell me its title."
        result = self._call(ctx, trace, actions, "schedule_reminders", args)
        if not result.get("ok"):
            return f"I couldn't schedule the reminders: {result.get('error')}"
        return result.get("message") or f"Scheduled {result.get('count', 0)} reminder(s)."

    def _extended_guests(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        base, event, plan = self._extended_event_or_plan_args(ctx, message)
        email_match = re.search(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", message)
        guest_code = re.search(r"\b(?:code|check[\s-]?in\s+code)\s*[:=]?\s*([\w-]{4,})\b", message, flags=re.IGNORECASE)
        name = ""
        name_match = re.search(r"\b(?:for|from|guest)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", message)
        if name_match and name_match.group(1).lower() not in {"the", "this", "my"}:
            name = name_match.group(1)
        else:
            inner = re.search(r"\b(?:guest|rsvp|check[\s-]?in(?:\s+guest)?)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", message, flags=re.IGNORECASE)
            if inner and inner.group(1).lower() not in {"accepted", "declined", "pending", "maybe", "waitlist"}:
                name = inner.group(1)
        if re.search(r"\bcheck[\s-]?in\b", lower):
            args = dict(base)
            if guest_code:
                args["checkin_code"] = guest_code.group(1)
            if name:
                args["name"] = name
            if not (args.get("guest_id") or args.get("checkin_code") or args.get("name")):
                return "Which guest is checking in? Give their name or check-in code."
            result = self._call(ctx, trace, actions, "checkin_guest", args)
            if not result.get("ok"):
                return f"I couldn't check that guest in: {result.get('error')}"
            guest = result.get("guest") or {}
            return result.get("message") or f"Checked in {guest.get('name')}."
        if re.search(r"\brsvp\b", lower):
            status_match = re.search(r"\b(accepted|declined|maybe|pending|waitlist)\b", lower)
            status = status_match.group(1) if status_match else ("accepted" if re.search(r"\b(yes|coming|will\s+come|attending)\b", lower) else "accepted")
            args = {**base, "status": status}
            if name:
                args["name"] = name
            if email_match:
                args["email"] = email_match.group(0)
            result = self._call(ctx, trace, actions, "update_rsvp", args)
            if not result.get("ok"):
                return f"I couldn't record the RSVP: {result.get('error')}"
            return result.get("message") or "RSVP recorded."
        if re.search(r"\b(remove|delete)\b.*\bguest\b", lower):
            if not name:
                return "Which guest should I remove? Give their name."
            result = self._call(ctx, trace, actions, "manage_guests", {**base, "action": "remove", "name": name, "confirm": True})
            return result.get("message") if result.get("ok") else f"I couldn't remove the guest: {result.get('error')}"
        if re.search(r"\b(add|invite)\b.*\bguest|\badd\s+(?:a\s+)?guest\b", lower) and not re.search(r"\bguest\s+(?:invitations?|list)\b", lower):
            # "add guest Asha" or "add Asha as a guest"
            match = re.search(r"(?:guest\s+|add\s+)([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", message)
            if match and match.group(1).lower() in {"a", "the", "my", "this", "guest"}:
                match = None
            if not name and match:
                name = match.group(1)
            if not name:
                return "Who should I add? Give the guest's name, and optionally their email or plus-ones."
            args = {**base, "action": "add", "name": name}
            if email_match:
                args["email"] = email_match.group(0)
            plus = re.search(r"(\d+)\s*plus[\s-]?ones?", lower)
            if plus:
                args["plus_one"] = int(plus.group(1))
            elif re.search(r"\bplus[\s-]?one\b", lower):
                args["plus_one"] = 1
            if not (args.get("event_id") or args.get("plan_id")):
                return "Which event or plan is this guest for?"
            result = self._call(ctx, trace, actions, "manage_guests", args)
            if not result.get("ok"):
                return f"I couldn't add the guest: {result.get('error')}"
            return result.get("message") or "Guest added."
        if re.search(r"\b(guest\s+invitations?|invite\s+guests?|send\s+(?:the\s+)?invit\w*\s+to\s+guests?)\b", lower) or (re.search(r"\bgenerate\b.*\binvit\w*\b", lower) and re.search(r"\bguests?\b", lower)):
            if re.search(r"\bsend\b", lower):
                args = {**base, "confirm": False}
                result = self._call(ctx, trace, actions, "send_invitations", args)
                if not result.get("ok"):
                    return f"I couldn't prepare the guest invitations: {result.get('error')}"
                if result.get("needs_confirmation"):
                    return result.get("message") or "Confirm sending these invitations?"
                return f"Prepared {result.get('count', 0)} invitation(s) for delivery."
            result = self._call(ctx, trace, actions, "generate_guest_invitations", base)
            if not result.get("ok"):
                return f"I couldn't generate guest invitations: {result.get('error')}"
            return f"Generated {result.get('count', 0)} personalised guest invitation(s)."
        args = {**base, "action": "list"}
        if re.search(r"\bsummary\b", lower):
            args["action"] = "summary"
        result = self._call(ctx, trace, actions, "manage_guests", args)
        if not result.get("ok"):
            return f"I couldn't load the guest list: {result.get('error')}"
        guests = result.get("guests") or []
        summary = result.get("summary") or {}
        if not guests:
            return "No guests saved yet. Say \"Add guest Asha with email asha@example.com to the Diwali party\"."
        lines = [f"Guest list ({len(guests)}):"]
        for guest in guests[:30]:
            extra = f" · +{guest.get('plus_one')}" if guest.get("plus_one") else ""
            lines.append(f"- {guest.get('name')} — {guest.get('status', 'pending')}{extra}" + (f" · {guest.get('email')}" if guest.get("email") else ""))
        if summary:
            lines.append(f"Accepted: {summary.get('accepted', 0)} · Pending: {summary.get('pending', 0)} · Total seats: {summary.get('total_seats', summary.get('seats', '—'))}")
        return "\n".join(lines)

    def _extended_tasks(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        base, event, plan = self._extended_event_or_plan_args(ctx, message) if re.search(r"\bfor\b|\bof\b|\bplan\b|\bevent\b", lower) else ({}, None, None)
        if re.search(r"\b(complete|done|finish)\b", lower):
            title = re.search(r"(?:task|todo)\s+(?:for\s+|to\s+)?(.+)", message, flags=re.IGNORECASE)
            args = {**base, "action": "complete"}
            if title:
                args["title"] = title.group(1).strip(" .!")
            result = self._call(ctx, trace, actions, "manage_tasks", args)
            return result.get("message") if result.get("ok") else f"I couldn't complete the task: {result.get('error')}"
        if re.search(r"\b(add|create)\b", lower):
            match = re.search(r"(?:add|create)\s+(?:a\s+)?(?:task|todo|to-do)\s+(?:to\s+|for\s+)?(.+)", message, flags=re.IGNORECASE)
            raw_title = match.group(1).strip(" .!") if match else ""
            title = re.split(r"\s+(?:due|by|for)\s+", raw_title, maxsplit=1, flags=re.IGNORECASE)[0].strip(" .!")
            if not title:
                return "What task should I add? For example: \"Add task order mithai due 19 Dec\"."
            args = {**base, "action": "add", "title": title}
            due = re.search(r"\b(?:due|by)\s+(.+?)(?:\s+for\s+|$)", message, flags=re.IGNORECASE)
            if due:
                args["due_date"] = due.group(1).strip(" .!")
            if re.search(r"\bhigh\s+priority\b|\burgent\b", lower):
                args["priority"] = "high"
            result = self._call(ctx, trace, actions, "manage_tasks", args)
            if not result.get("ok"):
                return f"I couldn't add the task: {result.get('error')}"
            return result.get("message") or "Task added."
        result = self._call(ctx, trace, actions, "manage_tasks", {**base, "action": "list"})
        if not result.get("ok"):
            return f"I couldn't load tasks: {result.get('error')}"
        tasks = result.get("tasks") or []
        if not tasks:
            return "No tasks yet. Say \"Add task order mithai due 19 Dec\"."
        lines = [f"Tasks ({len(tasks)}):"]
        for task in tasks[:30]:
            due = task.get("due") or task.get("due_date")
            lines.append(f"- [{'x' if task.get('status') == 'done' or task.get('done') else ' '}] {task.get('title')} — {task.get('status', 'todo')}" + (f", due {due}" if due else ""))
        return "\n".join(lines)

    def _extended_shopping(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        base, event, plan = self._extended_event_or_plan_args(ctx, message)
        if re.search(r"\b(purchased|bought|ordered)\b", lower):
            item = re.search(r"(?:bought|purchased|ordered)\s+(.+)", message, flags=re.IGNORECASE)
            args = {**base, "action": "update", "status": "purchased"}
            if item:
                args["item_name"] = item.group(1).strip(" .!")
            result = self._call(ctx, trace, actions, "manage_shopping", args)
            return result.get("message") if result.get("ok") else f"I couldn't update the shopping list: {result.get('error')}"
        if re.search(r"\b(add|need\s+to\s+buy|buy|put)\b", lower) and not re.search(r"\bsummary\b", lower):
            match = re.search(r"(?:shopping\s+list\s*:?|add)\s+(.+?)(?:\s+(?:to|for)\s+(?:the\s+)?(?:shopping\s+list|.*?))?$", message, flags=re.IGNORECASE)
            item = ""
            if match:
                item = re.split(r"\b(?:for|to)\s+(?:the\s+)?(?:diwali|birthday|party|event|plan)\b", match.group(1), maxsplit=1, flags=re.IGNORECASE)[0].strip(" .!")
            if not item:
                item_match = re.search(r"(?:buy|add|need)\s+(.+)", message, flags=re.IGNORECASE)
                item = item_match.group(1).strip(" .!") if item_match else ""
            if not item:
                return "What should I add to your shopping list?"
            qty = re.search(r"(\d+)\s*(?:x|pcs|pieces|packets|kg|grams?|litres?|l)?\b", item)
            quantity = int(qty.group(1)) if qty else 1
            args = {**base, "action": "add", "item_name": item, "quantity": quantity}
            result = self._call(ctx, trace, actions, "manage_shopping", args)
            if not result.get("ok"):
                return f"I couldn't add that to shopping: {result.get('error')}"
            return result.get("message") or "Added to shopping list."
        args = {**base, "action": "summary" if re.search(r"\bsummary\b|\bremaining\b", lower) else "list"}
        result = self._call(ctx, trace, actions, "shopping_summary" if args["action"] == "summary" else "manage_shopping", args)
        if not result.get("ok"):
            return f"I couldn't load the shopping list: {result.get('error')}"
        items = result.get("items") or result.get("shopping") or []
        if not items:
            return "Your shopping list is empty. Say \"Add diyas to shopping list\" or \"Add 500g sweets to shopping list for Diwali\"."
        summary = result.get("summary") or {}
        total_est = summary.get("estimated_total") or summary.get("total_estimated") or 0
        lines = [f"Shopping list ({len(items)} items" + (f", est. {format_currency(total_est, ctx.currency)}" if total_est else "") + "):"]
        for item in items[:30]:
            lines.append(f"- {item.get('quantity', 1)} × {item.get('item_name') or item.get('name')} — {item.get('status', 'pending')}" + (f", est. {format_currency(item.get('estimated_cost'), ctx.currency)}" if item.get("estimated_cost") else ""))
        return "\n".join(lines)

    def _extended_gifts(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        base, event, plan = self._extended_event_or_plan_args(ctx, message)
        if re.search(r"\b(summary|overview)\b", lower):
            result = self._call(ctx, trace, actions, "gift_summary", base)
            if not result.get("ok"):
                return f"I couldn't summarise gifts: {result.get('error')}"
            if not result.get("total"):
                return "No gifts tracked yet. Say \"Add gift silk scarf for Mom\"."
            by_status = ", ".join(f"{key}: {value}" for key, value in (result.get("by_status") or {}).items())
            return (f"Gift summary: {result.get('total')} gift(s) — {by_status}. "
                    f"Budget {result.get('budget_label') or format_currency(result.get('total_budget') or 0, ctx.currency)}; "
                    f"spent {result.get('spent_label') or format_currency(result.get('spent') or 0, ctx.currency)}; "
                    f"{result.get('pending', 0)} pending.")
        if re.search(r"\b(add|track|bought|purchased|wrapped|given)\b", lower):
            status = "purchased" if re.search(r"\b(bought|purchased)\b", lower) else "wrapped" if "wrapped" in lower else "distributed" if "given" in lower else "idea"
            detail = re.search(r"(?:add|track|bought|purchased|wrapped|given)\s+(?:a\s+)?(?:gift\s+)?(.+)$", message, flags=re.IGNORECASE)
            detail_text = detail.group(1).strip(" .!") if detail else ""
            recipient = ""
            item = detail_text
            for_match = re.search(r"^(.+?)\s+for\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)$", detail_text)
            if for_match:
                item, recipient = for_match.group(1).strip(), for_match.group(2).strip()
            else:
                gift_for = re.search(r"\bfor\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", message)
                if gift_for:
                    recipient = gift_for.group(1).strip()
            if not item and not recipient:
                return "Tell me the gift and recipient, e.g. \"Add gift silk scarf for Mom\"."
            args = {**base, "action": "add", "product_name": item or "Gift", "recipient_name": recipient or "Someone", "status": status}
            result = self._call(ctx, trace, actions, "manage_gifts", args)
            return result.get("message") if result.get("ok") else f"I couldn't save the gift: {result.get('error')}"
        result = self._call(ctx, trace, actions, "manage_gifts", {**base, "action": "list"})
        if not result.get("ok"):
            return f"I couldn't load gifts: {result.get('error')}"
        gifts = result.get("gifts") or []
        if not gifts:
            return "No gifts tracked yet. Say \"Add gift silk scarf for Mom\"."
        lines = [f"Gifts ({len(gifts)}):"]
        for gift in gifts[:30]:
            lines.append(f"- {gift.get('product_name') or gift.get('item')} for {gift.get('recipient_name') or gift.get('recipient')} — {gift.get('status', 'idea')}" + (f", {format_currency(gift.get('price_estimate') or gift.get('cost'), ctx.currency)}" if gift.get("price_estimate") or gift.get("cost") else ""))
        return "\n".join(lines)

    def _extended_gift_recommendation(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        base, _, _ = self._extended_event_or_plan_args(ctx, message)
        name_match = re.search(r"\bgifts?\s+(?:ideas?\s+)?for\s+(?:my\s+)?([A-Za-z]+)", message, flags=re.IGNORECASE)
        recipient = name_match.group(1) if name_match else "them"
        args = {**base, "recipient_name": recipient, "occasion": extract_occasion(message) or "celebration"}
        budget = parse_budget(message)
        if budget:
            args["budget"] = budget
        interests = re.search(r"\b(?:who\s+)?(?:loves?|likes?|into|interested\s+in)\s+([^.;]+)", message, flags=re.IGNORECASE)
        if interests:
            args["interests"] = interests.group(1).strip()
        result = self._call(ctx, trace, actions, "recommend_gifts", args)
        if not result.get("ok"):
            return f"I couldn't recommend gifts: {result.get('error')}"
        gifts = result.get("recommendations") or result.get("gifts") or []
        lines = [f"Gift ideas for {recipient}:"]
        for gift in gifts[:6]:
            if isinstance(gift, dict):
                lines.append(f"- {gift.get('name') or gift.get('item')} — {gift.get('price_range') or format_currency(gift.get('estimated_cost'), ctx.currency)}" + (f": {gift.get('why')}" if gift.get("why") else ""))
            else:
                lines.append(f"- {gift}")
        return "\n".join(lines)

    def _extended_finance(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        base, event, plan = self._extended_event_or_plan_args(ctx, message)
        if re.search(r"\bwho\s+owes\b|\bsplit\s+(?:the\s+)?(?:bill|cost|expenses?)\b|\bsplit\s+expenses?\b|\bsplit\b.*\b(?:between|among)\b", lower):
            people = []
            match = re.search(r"\b(?:among|between)\s+(.+?)(?:\s+for\b|\s+at\b|[.;]|$)", message, flags=re.IGNORECASE)
            if match:
                people = [item.strip() for item in re.split(r",|\band\b|&", match.group(1)) if item.strip()]
            split_args = {**base, "people": people}
            amount_match = re.search(r"(?:₹|rs\.?\s*)?(\d[\d,]*(?:\.\d+)?)", message, flags=re.IGNORECASE)
            if amount_match:
                amount = float(amount_match.group(1).replace(",", ""))
                if amount > 0:
                    split_args["total"] = amount
            result = self._call(ctx, trace, actions, "split_expenses", split_args)
            if not result.get("ok"):
                return f"I couldn't split the expenses: {result.get('error')}"
            lines = [result.get("message") or "Expense split:"]
            for transfer in (result.get("settlements") or result.get("transfers") or [])[:10]:
                lines.append(f"- {transfer}")
            return "\n".join(lines)
        is_add_expense = bool(re.search(r"\b(add|record|log)\b.*\bexpense|\bspent\s+(?:₹|rs\.?\s*)?\d|\bpaid\s+(?:₹|rs\.?\s*)?\d", lower))
        is_summary = bool(re.search(r"\b(budget\s+summary|expense\s+summary|how\s+much\s+(?:have\s+i\s+)?spent|my\s+expenses?|show\s+expenses?|list\s+expenses?|budget\s+status|expenses?\s+so\s+far)\b", lower))
        if is_summary and not is_add_expense and not re.search(r"\bplan\b.*\bbudget\b", lower):
            result = self._call(ctx, trace, actions, "budget_summary", base)
            if not result.get("ok"):
                return f"I couldn't summarise the budget: {result.get('error')}"
            summary = result.get("summary") or result
            lines = [result.get("message") or "Budget summary:"]
            estimated = summary.get('estimated_total') or summary.get('total_estimated') or summary.get('estimated') or 0
            actual = summary.get('actual_total') or summary.get('total_actual') or summary.get('actual') or 0
            paid = summary.get('paid_total') or summary.get('total_paid') or summary.get('paid') or 0
            lines.append(f"Estimated: {format_currency(estimated, ctx.currency)} · Actual: {format_currency(actual, ctx.currency)} · Paid: {format_currency(paid, ctx.currency)}")
            if summary.get("budget_label"):
                lines.append(f"Budget: {summary.get('budget_label')} · Remaining: {format_currency(summary.get('remaining') or 0, ctx.currency)}" + (" · OVER BUDGET" if summary.get("over_budget") else ""))
            for category in (result.get("categories") or result.get("by_category") or [])[:8]:
                if isinstance(category, dict):
                    lines.append(f"- {category.get('category')}: {format_currency(category.get('actual', category.get('estimated', 0)), ctx.currency)}")
            for tip in (result.get("cost_saving_tips") or result.get("alerts") or [])[:3]:
                lines.append(f"- {tip}")
            return "\n".join(lines)
        # Adding an expense.
        if is_add_expense or re.search(r"\b(add|record|log)\b", lower) or re.search(r"\bspent\b|\bpaid\b", lower):
            amount_match = re.search(r"(?:₹|rs\.?\s*|inr\s*)?(\d[\d,]*(?:\.\d+)?)", message, flags=re.IGNORECASE)
            if not amount_match:
                return "How much was the expense?"
            amount = float(amount_match.group(1).replace(",", ""))
            description = ""
            desc_match = re.search(r"\b(?:on|for)\s+(.+)$", message, flags=re.IGNORECASE)
            if desc_match:
                description = desc_match.group(1).strip(" .!")
            args = {**base, "action": "add", "actual_cost": amount, "description": description or "Expense"}
            category = next((name for name in ("food", "venue", "decor", "gifts", "invitations", "entertainment", "photography", "travel", "shopping") if name in lower), None)
            if "food" in lower or "sweets" in lower or "cater" in lower:
                category = category or "food"
            args["category"] = category or "misc"
            if re.search(r"\bpaid\b", lower):
                args["paid"] = True
            result = self._call(ctx, trace, actions, "manage_expenses", args)
            if not result.get("ok"):
                return f"I couldn't record the expense: {result.get('error')}"
            return result.get("message") or "Expense recorded."
        result = self._call(ctx, trace, actions, "budget_summary", base)
        return self._extended_brief_reply(result, "budget summary")

    def _extended_preferences(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        if re.search(r"\b(set|update|change|save|prefer|love|like)\b", lower) and not re.search(r"\b(show|what\s+are|get|my\s+preferences)\b", lower):
            args: dict[str, Any] = {"action": "update"}
            cuisines = re.search(r"\b(?:cuisine|cuisines|food)\s*(?:preference)?\s*(?:is|to|:)?\s*([^.;]+)", message, flags=re.IGNORECASE)
            if cuisines:
                args["favorite_cuisines"] = [item.strip() for item in re.split(r",|\band\b", cuisines.group(1)) if item.strip()]
            themes = re.search(r"\b(?:theme|themes|style)\s*(?:preference)?\s*(?:is|to|:)?\s*([^.;]+)", message, flags=re.IGNORECASE)
            if themes:
                args["favorite_themes"] = [item.strip() for item in re.split(r",|\band\b", themes.group(1)) if item.strip()]
            budget = parse_budget(message)
            if budget:
                args["budget_max"] = budget
            dietary = re.search(r"\b(vegetarian|vegan|jain|non[\s-]?veg(?:etarian)?|eggetarian)\b", lower)
            if dietary:
                args["dietary"] = dietary.group(1)
            channels = [channel for channel in ("email", "push", "in_app", "in app") if channel in lower]
            if channels and re.search(r"\b(channel|notif|contact)\b", lower):
                args["notification_channels"] = [channel.replace(" in app", "in_app") for channel in channels]
            if len(args) == 1:
                return "Tell me which preference to save, e.g. \"Set my favourite cuisine to South Indian\" or \"Update my budget to ₹30,000\"."
            result = self._call(ctx, trace, actions, "manage_preferences", args)
            return result.get("message") if result.get("ok") else f"I couldn't save preferences: {result.get('error')}"
        result = self._call(ctx, trace, actions, "manage_preferences", {"action": "get"})
        if not result.get("ok"):
            return f"I couldn't load preferences: {result.get('error')}"
        prefs = result.get("preferences") or {}
        if not prefs:
            return "No preferences saved yet. Tell me your favourite cuisines, themes, dietary needs or budget."
        lines = ["Your saved preferences:"]
        for key, value in prefs.items():
            if key in {"id", "user_id", "created_at", "updated_at"}:
                continue
            if value not in (None, "", [], {}):
                lines.append(f"- {key.replace('_', ' ').title()}: {', '.join(map(str, value)) if isinstance(value, list) else value}")
        return "\n".join(lines)

    def _extended_memory(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        if re.search(r"\b(forget|delete)\b", lower):
            subject = re.search(r"\b(?:forget|delete)\s+(?:that\s+|about\s+)?(.+)", message, flags=re.IGNORECASE)
            result = self._call(ctx, trace, actions, "manage_memory", {"action": "forget", "query": subject.group(1).strip(" .!") if subject else message, "confirm": True})
            return result.get("message") if result.get("ok") else f"I couldn't forget that: {result.get('error')}"
        if re.search(r"\b(what\s+do\s+you\s+(?:remember|know)|my\s+memories|saved\s+memories|list\s+memories)\b", lower):
            pass
        elif re.search(r"\bremember\s+(?:that|this)?\b", lower):
            content = re.sub(r"^.*?\bremember\s+(?:that\s+|this[:\s]+)?", "", message, flags=re.IGNORECASE).strip(" .!")
            if not content:
                return "What should I remember?"
            result = self._call(ctx, trace, actions, "manage_memory", {"action": "add", "content": content})
            if not result.get("ok"):
                return f"I couldn't save that memory: {result.get('error')}"
            return result.get("message") or "Saved that to memory."
        result = self._call(ctx, trace, actions, "manage_memory", {"action": "list"})
        if not result.get("ok"):
            return f"I couldn't load memories: {result.get('error')}"
        memories = result.get("memories") or []
        if not memories:
            return "I don't have any saved memories yet. Say \"Remember that Mom loves silk scarves\"."
        lines = [f"Saved memories ({len(memories)}):"]
        for memory in memories[:30]:
            lines.append(f"- {memory.get('content')}" + (f" ({memory.get('category')})" if memory.get("category") else ""))
        return "\n".join(lines)

    def _extended_personalized(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        base, _, _ = self._extended_event_or_plan_args(ctx, message)
        args = dict(base)
        budget = parse_budget(message)
        if budget:
            args["budget"] = budget
        headcount = parse_headcount(message)
        if headcount:
            args["headcount"] = headcount
        occasion = extract_occasion(message)
        if occasion:
            args["occasion"] = occasion
        result = self._call(ctx, trace, actions, "personalized_recommendations", args)
        if not result.get("ok"):
            return f"I couldn't personalise recommendations: {result.get('error')}"
        recs = result.get("recommendations") or []
        lines = [result.get("message") or f"Personalised recommendations" + (f" for {result.get('occasion')}" if result.get("occasion") else "") + ":"]
        if result.get("suggested_budget_label"):
            lines.append(f"- Suggested budget: {result.get('suggested_budget_label')} for about {result.get('suggested_headcount')} guests")
        if result.get("suggested_theme"):
            lines.append(f"- Suggested theme: {result.get('suggested_theme')}")
        if result.get("suggested_cuisine"):
            lines.append(f"- Suggested food: {result.get('suggested_cuisine')}")
        for item in recs[:8]:
            if isinstance(item, dict):
                lines.append(f"- {item.get('title') or item.get('message') or item.get('name')}: {item.get('items') or item.get('description') or ''}".rstrip(": "))
            else:
                lines.append(f"- {item}")
        if result.get("note"):
            lines.append(result["note"])
        return "\n".join(lines)

    def _extended_brief(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        days_match = re.search(r"\b(\d+)\s*days?\b", lower)
        args = {"days": int(days_match.group(1)) if days_match else 14}
        result = self._call(ctx, trace, actions, "proactive_brief", args)
        return self._extended_brief_reply(result, "planning brief")

    def _extended_digest(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        days_match = re.search(r"\b(\d+)\s*days?\b", lower)
        period = "weekly" if days_match and int(days_match.group(1)) >= 7 else ("weekly" if "weekly" in lower else "daily")
        result = self._call(ctx, trace, actions, "notification_digest", {"period": period})
        return self._extended_brief_reply(result, "notification digest")

    def _extended_post_event(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        base, _, _ = self._extended_event_or_plan_args(ctx, message)
        result = self._call(ctx, trace, actions, "post_event_report", base)
        if not result.get("ok"):
            return f"I couldn't create the post-event report: {result.get('error')}"
        report = result.get("report") or result
        lines = [result.get("message") or "Post-event report:"]
        for key in ("highlights", "thank_you_drafts", "returns", "unused_items", "feedback_questions", "suggestions"):
            items = report.get(key) or []
            if items:
                lines.append(f"\n{key.replace('_', ' ').title()}:")
                for item in items[:6]:
                    if isinstance(item, dict):
                        if item.get("message"):
                            lines.append(f"- {item.get('guest', 'Guest')}: {item['message']}")
                        else:
                            lines.append("- " + ", ".join(f"{k}: {v}" for k, v in item.items() if v not in (None, "", [], {})))
                    else:
                        lines.append(f"- {item}")
        return "\n".join(lines)

    def _extended_duplicate_reply(self, groups: list[Any]) -> str:
        if not groups:
            return "No likely duplicate events found."
        lines = [f"I found {len(groups)} possible duplicate group(s):"]
        for group in groups[:10]:
            if isinstance(group, dict):
                events = group.get("events") or []
                titles = ", ".join(str(item.get("title") or item) for item in events[:4]) if isinstance(events, list) else str(events)
                lines.append(f"- {titles or group.get('reason')}")
            else:
                lines.append(f"- {group}")
        lines.append("Tell me which one to keep and I can merge them after confirmation.")
        return "\n".join(lines)

    def _extended_recurring(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        parsed = parse_event_text(message, now=ctx.now, tz_name=ctx.timezone)
        recurrence = "daily" if "daily" in lower or "every day" in lower else "weekly" if re.search(r"weekly|every week|every (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)", lower) else "monthly" if "monthly" in lower or "every month" in lower else "yearly" if "yearly" in lower or "every year" in lower else "weekly"
        title = parsed.get("title") if self._valid_title(parsed.get("title") or "") else ""
        frequency_title = re.search(
            r"\b(?:schedule|create|add|set\s+up)\s+(?:a\s+)?(?:recurring\s+)?(?:daily|weekly|monthly|yearly)\s+(.+?)"
            r"(?:\s+(?:for\s+\d+|starting|from|every|with|until)\b|$)",
            message, flags=re.IGNORECASE,
        )
        if frequency_title:
            title = frequency_title.group(1).strip(" .!")
        if not title:
            match = re.search(r"(?:recurring|repeating|repeat)\s+(?:event\s+)?(.+?)(?:\s+(?:every|starting|from)\b|$)", message, flags=re.IGNORECASE)
            title = match.group(1).strip(" .!") if match else "Recurring event"
        match = re.search(r"starting\s+(?:on\s+|from\s+|at\s+)?(.+?)(?:\s+every\b|$)", message, flags=re.IGNORECASE)
        start = parsed.get("start") or (parse_event_text(f"{title} {match.group(1)}", now=ctx.now, tz_name=ctx.timezone).get("start") if match else None)
        if not start:
            clock = extract_time(message) or time(10, 0)
            base = ctx.now.replace(hour=clock.hour, minute=clock.minute, second=0, microsecond=0)
            if recurrence == "weekly":
                start = base + timedelta(days=(7 - base.weekday()) % 7 or 7)
            elif recurrence == "daily":
                start = base + timedelta(days=1)
            elif recurrence == "monthly":
                month = base.month % 12 + 1
                year = base.year + (1 if base.month == 12 else 0)
                day = min(base.day, 28)
                start = base.replace(year=year, month=month, day=day)
            else:
                day = min(base.day, 28)
                start = base.replace(year=base.year + 1, month=base.month, day=day)
        args = {"title": title, "start": iso(start), "recurrence": recurrence}
        if parsed.get("end"):
            args["end"] = parsed["end"]
        count_match = re.search(r"\b(?:for\s+)?(\d+)\s*(?:times|occurrences|weeks?|days?|months?|years?)\b", lower)
        if count_match:
            args["count"] = int(count_match.group(1))
        until_match = re.search(r"\buntil\s+([^.;]+)", message, flags=re.IGNORECASE)
        if until_match:
            args["until"] = until_match.group(1).strip(" .!")
        reminder_match = re.search(r"\b(\d+)\s*(minutes?|mins?|hours?|hrs?|days?)\s+before\b", lower)
        if reminder_match:
            reminder_value = int(reminder_match.group(1))
            unit = reminder_match.group(2)
            if unit.startswith("h"):
                reminder_value *= 60
            elif unit.startswith("d"):
                reminder_value *= 1440
            if 0 < reminder_value <= 10080:
                args["reminder_minutes"] = reminder_value
        result = self._call(ctx, trace, actions, "create_recurring_event", args)
        if not result.get("ok"):
            return f"I couldn't create the recurring event: {result.get('error')}"
        return result.get("message") or f"Created a {recurrence} recurring event."

    def _extended_recurring_manage(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        series_id = re.search(r"\bseries\s*(?:id)?\s*[:=]?\s*([0-9a-f]{32})\b", lower)
        if not series_id:
            return "Which series do you mean? Give me its series ID."
        action = "delete" if re.search(r"\b(delete|cancel)\b", lower) else "skip" if "skip" in lower else "list"
        result = self._call(ctx, trace, actions, "manage_recurring_series", {"series_id": series_id.group(1), "action": action, "confirm": bool(re.search(r"\bconfirm\b", lower)) and action == "delete"})
        if not result.get("ok"):
            return f"I couldn't manage the series: {result.get('error')}"
        return result.get("message") or f"Series has {result.get('count', 0)} occurrence(s)."

    def _extended_alternatives(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        event = self._find_event(ctx, message)
        if not event:
            return "Which event should I find alternative times for?"
        days = re.search(r"\b(?:next|within|in)\s+(\d+)\s+days?\b", lower)
        args = {"event_id": event["id"], "days": int(days.group(1)) if days else 3}
        result = self._call(ctx, trace, actions, "find_alternative_slots", args)
        if not result.get("ok"):
            return f"I couldn't find alternative slots: {result.get('error')}"
        candidates = result.get("candidates") or []
        if not candidates:
            return f"No conflict-free slots found in the next {args['days']} day(s). Try a larger window."
        lines = [f"Alternative {result.get('duration_minutes', 60)}-minute slots for \"{event.get('title')}\":"]
        for slot in candidates[:6]:
            lines.append(f"- {slot.get('start_label')} → {slot.get('end_label')}")
        lines.append("Want me to move the event to one of these?")
        return "\n".join(lines)

    def _extended_schedule_summary(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        period = "month" if "month" in lower else "week" if "week" in lower else "day"
        args: dict[str, Any] = {"period": period}
        day = extract_date(message, ctx.now) if re.search(r"\b\d", message) else None
        if day:
            args["date"] = day.isoformat()
        result = self._call(ctx, trace, actions, "schedule_summary", args)
        if not result.get("ok"):
            return f"I couldn't summarise your schedule: {result.get('error')}"
        lines = [result.get("message") or f"Schedule summary ({period}):"]
        for event in (result.get("events") or [])[:15]:
            lines.append(self._event_line(ctx, event))
        for conflict in (result.get("conflicts") or [])[:5]:
            lines.append(f"- Clash: {conflict.get('message') if isinstance(conflict, dict) else conflict}")
        return "\n".join(lines)

    def _extended_invitation_analysis(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        text = re.sub(r"^.*?\b(?:invitations?|feasibility|events?)\b[:\s]*", "", message, flags=re.IGNORECASE).strip()
        if len(text) < 10:
            text = message
        extracted = self._call(ctx, trace, actions, "extract_multiple_events", {"text": text})
        events = (extracted.get("events") or []) if extracted.get("ok") else []
        if len(events) < 2:
            return "Share the invitation details (two or more events with date, time and place) and I'll check whether you can attend all of them."
        result = self._call(ctx, trace, actions, "analyze_invitations", {"events": events})
        if not result.get("ok"):
            return f"I couldn't analyse the invitations: {result.get('error')}"
        lines = [result.get("message") or "Invitation feasibility:"]
        for conflict in (result.get("conflicts") or [])[:6]:
            lines.append(f"- {conflict.get('message') if isinstance(conflict, dict) else conflict}")
        for option in (result.get("recommendations") or result.get("combinations") or [])[:4]:
            if isinstance(option, dict):
                lines.append(f"- {option.get('summary') or option.get('message') or option}")
            else:
                lines.append(f"- {option}")
        return "\n".join(lines)

    def _extended_extract_multiple(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        text = re.sub(r"^.*?\b(?:invitations?|events?)\b[:\s]*", "", message, flags=re.IGNORECASE).strip() or message
        result = self._call(ctx, trace, actions, "extract_multiple_events", {"text": text})
        if not result.get("ok"):
            return f"I couldn't extract the events: {result.get('error')}"
        events = result.get("events") or []
        if not events:
            return "I couldn't find any event details in that text. Paste them line by line or upload the invitation."
        lines = [f"I found {len(events)} event draft(s) (not saved yet):"]
        for event in events:
            start = parse_datetime(event.get("start"), ctx.timezone)
            lines.append(f"{event.get('index', 0) + 1}. {event.get('title')} — {human_dt(start, ctx.timezone) if start else 'date missing'}" + (f" @ {((event.get('location') or {}).get('name') if isinstance(event.get('location'), dict) else event.get('location'))}" if event.get("location") else ""))
            if event.get("missing_fields"):
                lines.append(f"   Missing: {', '.join(event['missing_fields'])}")
        for dup in result.get("existing_duplicates") or []:
            lines.append(f"- Possible duplicate of saved event: {dup.get('title')}")
        if result.get("conflicts"):
            lines.append("Some drafts clash with each other.")
        return "\n".join(lines)

    def _extended_bulk_create(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        text = re.sub(r"^.*?\b(?:events?)\b[:\s]*", "", message, flags=re.IGNORECASE).strip() or message
        result = self._call(ctx, trace, actions, "bulk_create_events", {"events": self._extended_events_from_text(ctx, text)})
        if not result.get("ok"):
            return f"I couldn't add those events: {result.get('error')}"
        created = result.get("created") or []
        return f"Added {len(created)} event(s)" + (f" and skipped {len(result.get('skipped') or [])} duplicate(s)." if result.get("skipped") else ".")

    def _extended_events_from_text(self, ctx: ToolContext, text: str) -> list[dict[str, Any]]:
        from .domain_documents import split_event_sections
        drafts = []
        for section in split_event_sections(text):
            section = __import__("re").sub(r"^\s*(?:\d{1,2}[\)\.:]|[-*•])\s+", "", section).strip()
            parsed = parse_event_text(section, now=ctx.now, tz_name=ctx.timezone)
            if parsed.get("title") and parsed.get("start"):
                drafts.append(parsed)
        return drafts

    def _extended_festival_guide(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        name = next((festival for festival in festival_names() if festival.lower() in lower), None)
        if not name:
            return "Which festival? Try Diwali, Holi, Christmas, Eid al-Fitr, Navratri, Durga Puja, Ganesh Chaturthi, Onam, Makar Sankranti or Raksha Bandhan."
        year = re.search(r"\b(20\d{2})\b", message)
        result = self._call(ctx, trace, actions, "festival_guide", {"name": name, **({"year": int(year.group(1))} if year else {})})
        if not result.get("ok"):
            return f"I couldn't load the festival guide: {result.get('error')}"
        guide = result.get("guide") or result.get("festival") or result
        lines = [f"{guide.get('name') or name} guide" + (f" — {guide.get('date') or guide.get('next_date')}" if guide.get("date") or guide.get("next_date") else "")]
        for key, title in (("significance", "Significance"), ("traditions", "Traditions"), ("food", "Food"), ("decor", "Decor"), ("gifts", "Gifts"), ("prep", "Preparation"), ("activities", "Activities")):
            value = guide.get(key)
            if value:
                if isinstance(value, list):
                    lines.append(f"- {title}: {', '.join(str(item) for item in value[:8])}")
                else:
                    lines.append(f"- {title}: {value}")
        return "\n".join(lines)

    def _extended_plan_food(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        base, _, plan = self._extended_event_or_plan_args(ctx, message)
        args = dict(base)
        headcount = parse_headcount(message) or (plan or {}).get("headcount")
        if headcount:
            args["headcount"] = int(headcount)
        budget = parse_budget(message)
        if budget:
            args["budget"] = budget
        cuisine = re.search(r"\b(north\s+indian|south\s+indian|chinese|italian|mughlai|continental|pan[\s-]?asian|jain|street\s+food|barbecue)\b", lower)
        if cuisine:
            args["cuisine"] = cuisine.group(1)
        dietary = re.search(r"\b(vegetarian|vegan|jain|non[\s-]?veg(?:etarian)?)\b", lower)
        if dietary:
            args["dietary"] = dietary.group(1)
        result = self._call(ctx, trace, actions, "plan_food", args)
        if not result.get("ok"):
            return f"I couldn't plan the food: {result.get('error')}"
        lines = [f"Food plan for {result.get('headcount')} guests ({result.get('cuisine')}):", "Menu: " + ", ".join((result.get("menu") or {}).get("items") or [])]
        for item in (result.get("quantities") or [])[:8]:
            lines.append(f"- {item.get('item')}: {item.get('total_quantity')} (est. {item.get('estimated_cost_label')})")
        lines.append(f"Estimated total: {result.get('estimated_cost_label')} (~{result.get('estimated_per_head_label')}/head).")
        if result.get("allergens"):
            lines.append("Allergen flags: " + ", ".join(result["allergens"]))
        return "\n".join(lines)

    def _extended_plan_entertainment(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        base, event, plan = self._extended_event_or_plan_args(ctx, message)
        args = dict(base)
        args["occasion"] = extract_occasion(message) or (plan or {}).get("occasion") or (event or {}).get("title") or "celebration"
        headcount = parse_headcount(message) or (plan or {}).get("headcount")
        if headcount:
            args["guests"] = int(headcount)
        budget = parse_budget(message)
        if budget:
            args["budget"] = budget
        result = self._call(ctx, trace, actions, "plan_entertainment", args)
        if not result.get("ok"):
            return f"I couldn't plan entertainment: {result.get('error')}"
        lines = [f"Entertainment plan for {args['occasion']}:"]
        for group in result.get("activities") or []:
            lines.append(f"- {group}")
        for key in ("playlist", "games", "timeline"):
            items = result.get(key)
            if isinstance(items, list) and items:
                lines.append(f"{key.title()}: " + "; ".join(str(item.get('name') if isinstance(item, dict) else item) for item in items[:6]))
        return "\n".join(lines)

    def _extended_plan_theme(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        base, event, plan = self._extended_event_or_plan_args(ctx, message)
        args = dict(base)
        args["occasion"] = extract_occasion(message) or (plan or {}).get("occasion") or "celebration"
        for key in ("venue", "season"):
            match = re.search(rf"\b{key}\s+(?:is|to|:|=)?\s*([^,.;]+)", message, flags=re.IGNORECASE)
            if match and match.group(1).strip().lower() not in {"for", "is", "of"}:
                args[key] = match.group(1).strip()
        match = re.search(r"\btheme\s+(?:is|to|:|=|as)\s+(.+)$", message, flags=re.IGNORECASE)
        if not match:
            match = re.search(r"\b(?:with|use|using)\s+(?:a\s+)?theme\s*[:=]?\s*([^,.;]+)", message, flags=re.IGNORECASE)
        if match:
            args["theme"] = match.group(1).strip(" .!")
        elif re.search(r"\btheme\b", lower) and not re.search(r"\bplan\s+(?:a\s+)?theme\b", lower):
            theme_after = re.search(r"\btheme\b\s+([^,.;]+)", message, flags=re.IGNORECASE)
            if theme_after and not re.match(r"^(?:for|of|at|in)\b", theme_after.group(1).strip(), flags=re.IGNORECASE):
                args["theme"] = theme_after.group(1).strip(" .!")
        venue_match = re.search(r"\bat\s+(home|hall|banquet|terrace|garden|restaurant|office|rooftop|resort|community\s+hall)\b", message, flags=re.IGNORECASE)
        if venue_match and "venue" not in args:
            args["venue"] = venue_match.group(1).title()
        budget = parse_budget(message)
        if budget:
            args["budget"] = budget
        result = self._call(ctx, trace, actions, "plan_theme", args)
        if not result.get("ok"):
            return f"I couldn't plan a theme: {result.get('error')}"
        lines = [result.get("message") or f"Theme plan for {args['occasion']}:"]
        if result.get("theme"):
            lines.append(f"Theme: {result.get('theme')}" + (f" — {result.get('vibe')}" if result.get("vibe") else ""))
        for key in ("palette", "decor", "dress_code", "music", "lighting", "diy_ideas"):
            value = result.get(key)
            if value:
                lines.append(f"- {key.replace('_', ' ').title()}: {', '.join(map(str, value)) if isinstance(value, list) else value}")
        if result.get("estimated_decor_budget_label"):
            lines.append(f"Decor budget estimate: {result['estimated_decor_budget_label']}")
        for option in (result.get("alternatives") or [])[:3]:
            lines.append(f"- Alternative: {option.get('name')} — {option.get('vibe')}")
        return "\n".join(lines)

    def _extended_compare_venues(self, ctx: ToolContext, message: str, lower: str, trace: list[dict[str, Any]], actions: list[dict[str, Any]]) -> str:
        tail = re.split(r"\b(?:venues?|comparison)\b", message, maxsplit=1, flags=re.IGNORECASE)[-1]
        tail = re.sub(r"^\s*(?:is|are|:|between)?\s*", "", tail, flags=re.IGNORECASE)
        venues = [item.strip(" .!") for item in re.split(r",|\bvs\.?\b|\bversus\b|\band\b", tail) if item.strip(" .!")]
        if len(venues) < 2:
            return "Tell me which venues to compare, e.g. \"Compare venues Home and Royal Banquet for 20 guests\"."
        base, _, plan = self._extended_event_or_plan_args(ctx, message)
        args: dict[str, Any] = {"venues": venues}
        headcount = parse_headcount(message) or (plan or {}).get("headcount")
        if headcount:
            args["headcount"] = int(headcount)
        budget = parse_budget(message)
        if budget:
            args["budget"] = budget
        result = self._call(ctx, trace, actions, "compare_venues", args)
        if not result.get("ok"):
            return f"I couldn't compare the venues: {result.get('error')}"
        lines = [f"Venue comparison for {args.get('headcount', 'your')} guests:"]
        for venue in (result.get("ranked") or result.get("venues") or [])[:6]:
            if isinstance(venue, dict):
                lines.append(f"- {venue.get('name')}: score {venue.get('score', '—')}" + (f", est. {venue.get('estimated_cost_label')}" if venue.get("estimated_cost_label") else "") + (f" — {venue.get('verdict') or venue.get('summary') or ''}"))
            else:
                lines.append(f"- {venue}")
        recommendation = result.get("recommendation")
        if isinstance(recommendation, dict):
            lines.append(f"Recommendation: {recommendation.get('name') or recommendation.get('venue')}" + (f" — {recommendation.get('why') or recommendation.get('verdict')}" if recommendation.get('why') or recommendation.get('verdict') else ""))
        elif recommendation:
            lines.append(f"Recommendation: {recommendation}")
        return "\n".join(lines)
