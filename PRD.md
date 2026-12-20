# FestiSync Agent — Product Requirements Document

| Field | Value |
| --- | --- |
| Document status | Draft |
| Version | 1.0 |
| Date | 18 December 2026 |
| Product | FestiSync Agent |
| Category | Conversational planning agent |
| Primary interface | Chat API, document extraction API, tool discovery API |
| Planning modes | Deterministic heuristic; optional OpenAI-compatible or Amazon Bedrock LLM |
| Tool surface | 67 registered tools |

---

## 1. Overview

### 1.1 Product Summary

FestiSync Agent is a conversational planning agent for festivals, events, hosting, and attendance. It turns natural-language requests and uploaded invitations into structured, persistent plans: calendar events, guest lists, budgets, tasks, shopping lists, gifts, reminders, and reports.

The agent is designed around two user jobs:

- **Attending:** "Help me make sense of my invitations, find what I can attend, plan travel, choose gifts, and remind me before each event."
- **Hosting:** "Help me plan a festival party from venue and theme through food, guests, budget, tasks, and follow-ups."

In one sentence: **FestiSync Agent converts conversations and invitations into reliable event plans that stay consistent across turns.**

### 1.2 Problem Statement

Event and festival planning is fragmented and repetitive:

- Invitations arrive as PDFs, messages, emails, images, and forwarded text.
- Dates live in calendars, travel estimates in maps, budgets in spreadsheets, gifts in notes, and reminders in someone's memory.
- Attendees need to compare overlapping events and decide what is feasible.
- Hosts repeat the same planning work for venue, theme, food quantities, entertainment, guest lists, RSVP, tasks, shopping, and budgets.
- Generic chat assistants can generate suggestions, but they do not reliably perform structured actions, preserve state, or keep a calendar, guest list, and budget consistent.
- LLM-only agents can fail when a model is unavailable, slow, or unauthorized, and can claim actions happened when no tool actually succeeded.

The agent must be conversational like an assistant and dependable like a planning application.

### 1.3 Product Goals

| Goal | Description |
| --- | --- |
| **G1: Conversational action** | Let users describe what they need in natural language and have the agent perform the right structured operation. |
| **G2: Persistent context** | Keep events, plans, guests, budgets, reminders, preferences, and session history available across turns. |
| **G3: Complete attendee support** | Extract invitations, detect conflicts, estimate travel, find free slots, prepare gifts, and schedule reminders. |
| **G4: Complete host support** | Create a usable starting plan and help manage venue, theme, food, entertainment, guests, tasks, shopping, gifts, expenses, and reports. |
| **G5: Trustworthy execution** | Perform mutations only through validated tools, return tool traces, use drafts for extracted data, and confirm sensitive or destructive actions. |
| **G6: Resilience** | Keep the core planner usable without an LLM, and fail open when optional external services are missing or unavailable. |
| **G7: Extensibility** | Provide a discoverable tool registry and clean domain boundaries so new planning capabilities can be added without redesigning the agent. |

### 1.4 Non-Goals

The following are outside the scope of this PRD:

- Real-money payments, ticket sales, vendor bookings, or a vendor marketplace.
- Multi-user shared workspaces, real-time co-editing, or shared live sessions.
- Direct SMS, WhatsApp, or push notification delivery. Email delivery is supported only through an optional configured provider.
- An anonymous Secret Santa name-draw, private wishlist exchange, or gift-exchange matching engine.
- Authoritative verification of festival observance dates. Festival information is a planning aid.
- Visual UI design, account lifecycle management, subscriptions, or billing.
- Automated live weather, flight, or traffic data beyond an optional configured routing service.

### 1.5 Definition of Success

The agent is successful when a user can make a request such as "Plan a Diwali party for 20 people with a budget of INR 20,000" or "Add my dentist appointment and remind me a day before," and the agent:

1. Understands the intent and selects the correct tools.
2. Executes validated operations against persistent state.
3. Returns a clear reply backed by actual tool results.
4. Preserves the data so later requests can read, update, or extend it.
5. Still completes deterministic core flows when no LLM is available.

---

## 2. Target Users and Use Cases

### 2.1 Personas

| Persona | Description | Primary Agent Needs |
| --- | --- | --- |
| **Busy Attendee** | A student or professional invited to several events, dinners, and celebrations | Extract invitation details, save events, detect clashes, estimate travel, find free slots, choose gifts, get reminders |
| **Festival Host** | Someone hosting Diwali, Holi, Christmas, a birthday, or a family gathering | Create a plan, choose venue and theme, estimate food, plan entertainment, manage guests, budget, shopping, and tasks |
| **Family Coordinator** | A family member managing visits and celebrations across several days | Day plans, schedules, guest RSVPs, check-ins, reminders, and expense tracking |
| **Solo Organizer** | A host planning without an event manager or co-planner | Guided recommendations, checklists, starting plans, budget summaries, and post-event reports |

### 2.2 Primary User Journeys

| Journey | Start | Agent Actions | Outcome |
| --- | --- | --- | --- |
| **Invitation to calendar** | A user uploads or pastes an invitation | Extract a draft, surface warnings, save after confirmation | A confirmed, timezone-aware event in the user's calendar |
| **Plan my attendance** | A user has multiple events | Check conflicts, find free slots, estimate travel, produce a day plan and preparation list | A feasible attendance plan with reminders |
| **Host an event** | A user gives occasion, date, headcount, and budget | Create a plan, suggest venue, theme, food, entertainment, gifts, dress code, budget breakdown, checklist, and timeline | A stored plan with a linked event and reminders |
| **Run the guest list** | A plan has a guest list | Track RSVPs, generate invitation previews, optionally send email, check guests in, and undo mistakes | Accurate attendance and check-in state |
| **Track money and work** | A plan is in progress | Add tasks, shopping items, gifts, expenses, and splits | A current budget summary and execution checklist |
| **Wrap up** | The event is over | Produce a post-event report with attendance, actual spend, and follow-up ideas | A reusable record for the next occasion |

### 2.3 Representative Requests

- "Add a dentist appointment on 20 December 2026 at 5pm."
- "Find a free 90-minute slot tomorrow and estimate travel to a 7pm dinner."
- "I have three weddings on the same day. Which ones can I attend?"
- "Plan a Diwali party for 20 people with a budget of INR 20,000 at Home."
- "Use a traditional theme, vegetarian food, and add a few games."
- "Add Asha, Rohan, and Meera as guests and mark Asha as accepted."
- "Check Asha in, then undo it."
- "Split a 4,500 rupee expense equally between Asha, Rohan, and Meera."
- "Send me a digest for the next week."
- "Create a post-event report for the Diwali party."

---

## 3. How the Agent Works

### 3.1 Architecture

```mermaid
flowchart LR
    CLIENT["Client application<br/>chat or file upload"] --> API["Agent API<br/>chat · extraction · tools"]
    API --> ORCH["Conversation orchestration<br/>heuristic · optional LLM · auto fallback"]
    ORCH --> TOOLS["Tool registry and domain tools<br/>67 validated tools<br/>calendar · plans · guests · tasks<br/>shopping · gifts · finance · reports"]
    TOOLS --> STATE[("Per-user state<br/>and sessions")]
    ORCH --> REPLY["Reply · tool calls<br/>actions · attachments"]
    API -. Optional .-> SERVICES["Storage · email · memory<br/>inference · extraction"]
```

The agent is a stateful tool-using service behind an HTTP API. It accepts a user message and optional attachments, decides which registered tools to call, executes them against the user's stored data, and returns a reply with a transparent record of what happened.

### 3.2 Conversation Lifecycle

1. **Receive request:** The client sends `user_id`, a message, an optional existing `session_id`, optional inline attachments, optional timezone, and optional locale.
2. **Load context:** The agent loads the user's state document and the requested session history.
3. **Plan the turn:** The configured planning mode selects tool calls and arguments.
   - The LLM path asks the model which tools to call.
   - The heuristic path recognises supported intents deterministically and selects tools directly.
4. **Execute tools:** Each tool validates arguments, reads or mutates domain records, and returns a structured result. Invalid calls produce explicit errors rather than silent changes.
5. **Persist changes:** Successful mutations and the conversation turn are saved to the user's state.
6. **Respond:** The agent returns `session_id`, `reply`, `tool_calls`, `actions`, and `attachments`. `tool_calls` records tool names, arguments, success status, results, and errors; `actions` contains structured records of created or changed domain data.
7. **Recover on failure:** If the LLM fails, times out, or is unavailable, the agent can fall back to the deterministic planner and add a note about the fallback.
8. **Bound the turn:** Tool execution stops after the configured maximum number of steps to prevent runaway loops.

### 3.3 Planning Modes and Fallback

| Mode | Behaviour | Use |
| --- | --- | --- |
| **`heuristic`** | Rule-based intent parsing and tool selection. No LLM required. | Default safe path; demo and offline use |
| **`openai`** | Uses an OpenAI-compatible chat-completions endpoint | Deployments that configure an alternate LLM |
| **`bedrock`** | Uses Amazon Bedrock for reasoning and vision | Deployments with authorized Bedrock access |
| **`auto`** | Chooses an available configured provider and falls back to heuristic when none is usable | Convenient deployment default |

**Provider requirements:**

- The agent must remain fully functional for core deterministic flows with no LLM installed or configured.
- The active provider and provider errors must be visible through the agent health/status interface.
- A fallback reply must clearly indicate when the deterministic planner was used after an LLM failure.
- Tool results, not model claims, are the source of truth. The agent must never report that an event was added, a plan saved, or a conflict checked unless the corresponding tool returned success.

### 3.4 State and Memory

- State is scoped by `user_id`; conversations are scoped by `user_id` plus `session_id`.
- The state document contains:
  - Calendar events and recurring series
  - Hosting plans
  - Guests, RSVPs, check-in state, and invitation delivery state
  - Tasks, shopping items, gifts, and expenses
  - Reminders
  - Preferences and local memories
  - Session history and conversation metadata
- Resetting a session removes conversation history for that session but does not delete events, plans, or other domain records.
- Personal preferences and memories persist across sessions and inform recommendations.
- Optional external memory integration can save and recall user memories when configured.
- The default conversation history limit is 40 messages per session, and the default maximum tool steps per turn is 8; both are configurable.

### 3.5 Document and Multimodal Extraction

- Clients can upload files to the extraction endpoint or attach them inline to a chat turn.
- Extraction returns a structured **draft**, the extracted source text, source type, warnings, a suggested confirmation message, and any additional events found.
- **Extraction never auto-saves an event.** The user must confirm the draft or send the suggested message.
- Text, HTML, ICS, PDF, and DOCX inputs work without an LLM where text can be extracted locally.
- Image and audio inputs require a configured multimodal provider for vision and/or transcription; without one, the agent returns a clear warning or error rather than inventing event details.
- If an invitation omits a year and the inferred date is already in the past, the parser rolls the date forward to the next plausible occurrence and reports the inference.
- Multiple events and multiple invitations can be extracted and analysed together.

### 3.6 Optional Services and Failure Behaviour

The agent integrates with external capabilities through optional adapters:

- Model providers for reasoning and multimodal extraction.
- Object storage for user-scoped artifacts and exports.
- Email delivery for invitations and digests.
- External memory and operations workers.
- External authentication for bearer-token protection.

Except for authentication when explicitly required, these integrations fail open: missing configuration or service errors are reported in the result without breaking core chat, calendar, plan, guest, task, and budget tools. When authentication is required and the identity configuration is missing, the agent fails closed and rejects protected requests.

---

## 4. Functional Requirements

Priority: **Must** requirements are required for the MVP. **Should** requirements are targeted for the next hardening release. All listed requirements are agent behaviour, not UI behaviour. Requirements marked **Implemented** are present in the current agent; **Next** requirements are planned.

### 4.1 Conversation and Orchestration

| ID | Priority | Status | Requirement | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| **FR-01** | Must | Implemented | Maintain multi-turn sessions keyed by `user_id` and `session_id`, and provide history retrieval and session reset. | A follow-up with the same session sees prior context; resetting a session does not remove stored events or plans. |
| **FR-02** | Must | Implemented | Execute all data mutations through registered, validated tools; never claim success unless the tool succeeded. | Tool failures appear in the reply and `tool_calls`; no success action is emitted for failed calls. |
| **FR-03** | Must | Implemented | Support heuristic, OpenAI-compatible, and Bedrock planning modes plus automatic selection and fallback. | Core deterministic flows work with no LLM; LLM failures fall back without crashing the turn. |
| **FR-04** | Must | Implemented | Bound tool execution per turn and return a tool-call trace. | No turn exceeds the configured maximum steps; each tool call includes name, arguments, ok/error, and result. |
| **FR-05** | Should | Next | Support user-facing clarification when intent or required details are ambiguous. | The agent asks a focused question instead of guessing destructive or date-sensitive details. |

### 4.2 Calendar, Attendance, and Festivals

| ID | Priority | Status | Requirement | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| **FR-06** | Must | Implemented | Create, read, update, list, search, and delete calendar events with timezone-aware timestamps. | Events survive subsequent requests; date/time filters and queries return matching records. |
| **FR-07** | Must | Implemented | Detect event conflicts, find free slots, build a day plan, estimate travel time, and suggest alternative slots. | Overlapping events are identified with conflict details; free-slot queries respect duration and date range; travel output is labelled as an estimate. |
| **FR-08** | Must | Implemented | Support recurring events and series management, duplicate detection, schedule summaries, bulk creation with preview/confirm, and ICS export. | A recurring series can be updated, skipped, or deleted; bulk creation previews before committing; ICS export produces valid calendar content. |
| **FR-09** | Must | Implemented | Provide festival listing, lookup, festival-to-calendar marking, and festival guides with overview, food, decor, gifts, and preparation guidance. | Upcoming festival queries return dates; guides return structured planning content and include a date-verification caveat for movable festivals. |

### 4.3 Hosting Plans

| ID | Priority | Status | Requirement | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| **FR-10** | Must | Implemented | Create, retrieve, list, update, and delete hosting plans with occasion, date, headcount, budget, venue, and related context. | A plan persists and is retrievable; deletion requires confirmation and reports whether the linked event was also deleted. |
| **FR-11** | Must | Implemented | When a plan is created, generate a useful starting point: venue suggestions, theme, dress code, food estimate, games/entertainment, gift ideas, budget breakdown, invitation draft, checklist, and preparation timeline. | A single plan request returns a populated starting plan, not an empty shell. |
| **FR-12** | Must | Implemented | Link a new plan to a four-hour calendar event and default reminders one day and two hours before the event. | The linked event and reminders are readable through the event and reminder APIs. |
| **FR-13** | Must | Implemented | Suggest and compare venues, suggest themes and dress codes and apply them, and plan food quantities with groceries and preparation timing. | Venue comparison returns trade-offs; food planning scales with headcount; selected theme and dress code can be saved to the plan. |
| **FR-14** | Must | Implemented | Plan entertainment/games and produce a category-level budget breakdown. | Recommendations fit the occasion, audience, and budget; breakdown totals equal the planned budget. |

### 4.4 Guests, RSVP, Check-In, and Invitations

| ID | Priority | Status | Requirement | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| **FR-15** | Must | Implemented | Add, update, list, filter, and search guests linked to an event or plan; deduplicate by name or contact details. | Adding the same guest again updates rather than duplicates; guest lists filter by status, event, or plan. |
| **FR-16** | Must | Implemented | Record RSVP status, check guests in by guest ID or check-in code, and undo check-ins. | Declined guests cannot be checked in; undo clears check-in state without deleting the guest. |
| **FR-17** | Must | Implemented | Generate guest invitation previews/messages and support confirmed email delivery when an email sender is configured. | Preview generation never sends email; sending requires explicit confirmation; unconfigured or failed delivery is reported as not sent, never as sent. |

### 4.5 Tasks, Shopping, Gifts, and Finance

| ID | Priority | Status | Requirement | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| **FR-18** | Must | Implemented | Provide task management linked to an event or plan, including add, list, update, complete/reopen, and delete. | Task state changes persist and tasks can be filtered by event, plan, or status. |
| **FR-19** | Must | Implemented | Provide shopping list management with quantities, categories, status, estimated and actual cost tracking, and summary output. | Shopping summaries total planned, purchased, and remaining items correctly. |
| **FR-20** | Must | Implemented | Generate gift recommendations based on recipient, occasion, and budget; track gifts, status, and summary totals. | Recommendations respect the stated budget range; gift records can be created, updated, listed, and summarised. |
| **FR-21** | Must | Implemented | Track expenses with estimated vs actual cost and paid/unpaid state; produce budget summaries and split expenses equally or by weights. | Totals and remaining budget reconcile with recorded expenses; split shares sum to the total; settlements are shown when payer data is supplied. |

### 4.6 Reminders, Digests, and Reports

| ID | Priority | Status | Requirement | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| **FR-22** | Must | Implemented | Create absolute reminders or reminders relative to an event/plan; list, update, postpone, snooze, reschedule, complete, dismiss, and delete reminders. | Trigger times are computed in the user's timezone and state changes persist. |
| **FR-23** | Must | Implemented | Generate a daily or weekly digest, a proactive brief for the next N days, and a post-event report. | Digest and brief include upcoming events, conflicts, priorities, budgets, and due reminders; the report summarises attendance, spend, gifts, and follow-ups. |
| **FR-24** | Should | Next | Deliver reminders and digests automatically on a schedule when notification channels are configured. | Configured channels receive scheduled notifications; delivery status is recorded. |

### 4.7 Personalisation, Memories, and Extraction

| ID | Priority | Status | Requirement | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| **FR-25** | Must | Implemented | Store and manage user preferences and memories; use them for personalised recommendations and plans. | Preferences and memories survive sessions; clearing a preference field works; recommendations reflect saved context. |
| **FR-26** | Must | Implemented | Extract structured event drafts from text, HTML, ICS, PDF, and DOCX uploads; accept inline chat attachments. | A draft is returned with source and warnings; no event is saved until confirmed. |
| **FR-27** | Must | Implemented | Support image and audio extraction when a multimodal provider is configured, with graceful failure otherwise. | Provider-backed inputs return drafts; unsupported/unconfigured inputs return a clear warning without hallucinated details. |
| **FR-28** | Must | Implemented | Extract multiple events from a single input and analyse multiple invitations for feasibility. | Multi-event output returns a list of drafts; analysis identifies conflicts and travel issues using stored events. |

### 4.8 Interfaces, Integrations, and Guardrails

| ID | Priority | Status | Requirement | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| **FR-29** | Must | Implemented | Expose tool discovery, health/status, OpenAPI documentation, chat, extraction, sessions, and structured convenience endpoints that call the same tools as chat. | Tool listing reports 67 tools; convenience operations are reflected in subsequent chat turns and vice versa. |
| **FR-30** | Must | Implemented | Provide optional artifact storage, email delivery, operations worker, external memory, external inference, and authentication adapters without making them hard dependencies. | Core agent works when optional services are unconfigured; status output reports configuration state. |
| **FR-31** | Must | Implemented | Validate request and tool inputs, enforce configurable upload limits (default 15 MB), and return structured errors. | Invalid payloads return clear error messages; oversized files are rejected. |
| **FR-32** | Must | Implemented | Enforce per-user data scoping and support optional bearer-token authentication on protected agent routes. | When auth is required, missing/invalid tokens are rejected; no user can read or mutate another user's state through normal tool use. |
| **FR-33** | Should | Next | Provide authenticated data export and complete deletion of a user's agent data. | A user can export and delete all of their stored state and artifacts. |

---

## 5. Interfaces and Data Contracts

### 5.1 HTTP Endpoints

The agent exposes a main conversational API, an extraction API, discovery/status endpoints, session endpoints, and structured endpoints over the same domain tools.

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/` | GET | Service identity and active provider |
| `/health` | GET | Health, provider, store, tool count, and integration status |
| `/docs` | GET | OpenAPI/Swagger documentation |
| `/agent/tools` | GET | List registered tools with descriptions, schemas, and required fields |
| `/agent/chat` | POST | Main conversational turn |
| `/agent/extract` | POST | Multipart file extraction |
| `/agent/extract-multiple` | POST | Extract multiple events from one input |
| `/agent/invitations/analyze` | POST | Analyse invitation feasibility against calendar |
| `/agent/sessions/{session_id}` | GET / DELETE | Read or reset a session |
| `/agent/events` | GET / POST / PATCH / DELETE | Event CRUD and queries |
| `/agent/plans` | GET / GET by ID | Retrieve stored hosting plans |
| `/agent/reminders`, `/agent/reminders/schedule`, `/agent/reminders/{reminder_id}` | GET / POST / PATCH | Reminder listing, scheduling, and updates |
| `/agent/festivals`, `/agent/festival-guide` | GET | Festival lookup and guide |
| `/agent/calendar/*` | GET / POST / PATCH | Recurring series, alternatives, summary, duplicates, ICS, bulk creation |
| `/agent/guests/*` | GET / POST / PATCH | Guests, RSVP, check-in, invitations, send |
| `/agent/venues/compare`, `/agent/theme/plan`, `/agent/food/plan`, `/agent/entertainment/plan` | POST | Plan-generation convenience endpoints |
| `/agent/tasks/*` | GET / POST / PATCH / DELETE | Task operations |
| `/agent/shopping/*` | GET / POST / PATCH | Shopping items and summaries |
| `/agent/gifts/*` | GET / POST / PATCH | Gift recommendations, records, and summaries |
| `/agent/expenses/*`, `/agent/budget/summary` | GET / POST / PATCH | Expenses, budget summaries, and splits |
| `/agent/preferences`, `/agent/memories`, `/agent/recommendations`, `/agent/brief`, `/agent/digest`, `/agent/post-event` | GET / POST / PUT | Personalisation, memory, recommendations, and reports |
| Optional integration routes under `/agent/aws/*`, `/agent/auth/me` | GET / POST / DELETE | Artifact storage, operations invocation, runtime and memory helpers, inference, authentication status, and integration status |

Request and response payloads are defined by the agent's OpenAPI schema; convenience endpoints reuse the same tool implementations and therefore the same validation and state.

### 5.2 Chat Contract

**Request fields:**

| Field | Required | Description |
| --- | --- | --- |
| `user_id` | Yes | Identifies the owning user state; max length enforced |
| `message` | No | Natural-language user message; may be empty when attachments carry the request |
| `session_id` | No | Continues an existing conversation; omitted starts a new session |
| `attachments` | No | Inline files with filename, MIME type, and base64 data |
| `timezone` | No | IANA timezone for interpreting dates and showing times |
| `locale` | No | Language/region hint |

**Response fields:**

| Field | Description |
| --- | --- |
| `session_id` | Session identifier to reuse on the next turn |
| `reply` | User-facing response |
| `tool_calls` | Each call: `name`, `arguments`, `ok`, `result`, `error` |
| `actions` | Structured records of successful side effects such as event, plan, guest, reminder, expense, or report changes |
| `attachments` | Any extracted or generated attachment metadata returned with the turn |

### 5.3 Extraction Contract

The extraction response contains:

- `draft`: structured event fields such as title, start/end, location, category, and description.
- `raw_text`: extracted source text where available.
- `source`: source type or processing path.
- `warnings`: inferences, uncertainties, or unsupported-input notices.
- `suggested_message`: a ready-to-send chat message that confirms the draft.
- `events`: array used when more than one event is found.

### 5.4 State Entities

| Entity | Key Fields | Linking |
| --- | --- | --- |
| **Event** | `id`, `title`, `start`, `end`, `location`, `category`, `description`, `status`, `options`, `tags` | May link to a plan via `plan_id`; attendees copied from guest list |
| **Plan** | `id`, `occasion`, `date`, `start_time`, `venue`, `headcount`, `budget`, `currency`, `theme`, `dress_code`, recommendations, checklist, timeline | Linked to an event, guests, tasks, shopping, gifts, expenses, reminders |
| **Guest** | `id`, `name`, `email`, `contact`, `status`, `checked_in`, `checkin_code`, `invited`, `delivery_status` | Linked to event or plan |
| **Task** | `id`, `title`, `status`, due date, notes | Linked to event or plan |
| **Shopping item** | `id`, `item_name`, `category`, `quantity`, `estimated_cost`, `actual_cost`, `status` | Linked to event or plan |
| **Gift** | `id`, recipient, occasion, budget, product, `status`, price | Linked to event or plan |
| **Expense** | `id`, description, category, estimated/actual cost, paid state, payer, split participants | Linked to event or plan or occasion |
| **Reminder** | `id`, title, `trigger_at`, `minutes_before`, repeat, status, channel | Optional link to event or plan |
| **Preference / Memory** | Preference keys and free-text memories | Owned by user; reused across sessions |
| **Session** | `session_id`, messages, timestamps | Owned by user; reset does not delete domain data |

### 5.5 Defaults and Limits

| Setting | Default |
| --- | --- |
| Timezone | `Asia/Kolkata` |
| Currency | `INR` |
| Maximum tool steps per chat turn | 8 |
| Stored session history | 40 messages |
| Upload size limit | 15 MB |
| Supported text/document inputs | Text, HTML, ICS, PDF, DOCX |
| Provider-dependent inputs | Images and audio require a configured multimodal provider |

---

## 6. Non-Functional Requirements

| ID | Category | Requirement | Target / Acceptance |
| --- | --- | --- | --- |
| **NFR-01** | Reliability | Core deterministic planning works without an LLM or optional external service. | All core-event, plan, guest, task, gift, budget, reminder, and extraction flows pass in offline/heuristic mode. |
| **NFR-02** | Truthfulness | The agent must not fabricate successful actions or hide tool failures. | No success action for a failed tool call; tool errors are visible in `tool_calls` and reflected in the reply. |
| **NFR-03** | Performance | Routine reads and writes should feel immediate. | CRUD convenience endpoints: p95 under 1 second (target). Heuristic chat turn: p95 under 3 seconds (target). LLM chat turn: p95 under 8 seconds (target, provider-dependent). |
| **NFR-04** | Scalability | The service must support concurrent users and sessions without cross-user interference. | Stateless request handling; per-user state isolation; concurrent writes for the same user do not corrupt state or report false success. |
| **NFR-05** | Security | All tool inputs and uploaded files must be validated; the agent must not expose credentials, secrets, or raw internal errors to users. | Invalid inputs and oversized uploads are rejected; secrets are read from runtime configuration and never included in responses or logs. |
| **NFR-06** | Privacy | User data must be scoped to the authenticated or supplied identity and retained only as required for planning. | Every read and write is user-scoped; optional bearer authentication fails closed when required and misconfigured; production deployments enable authentication. |
| **NFR-07** | Safety and confirmation | Destructive operations and external delivery require explicit intent or confirmation. | Event, plan, and reminder deletion respect confirmation flags; email sending requires `confirm=true`; unconfigured delivery is reported honestly. |
| **NFR-08** | Usability | Replies must be concise, specific, timezone-aware, and honest about estimates and uncertainty. | Dates use human-readable local times; travel and festival information is labelled where uncertainty exists; extraction warnings are shown before confirmation. |
| **NFR-09** | Observability | Agent operations must be diagnosable without reproducing the issue. | Structured logs include trace, session, and user identifiers; health/status reports provider, tool count, store state, and integration state. |
| **NFR-10** | Maintainability | Tools and domains must be discoverable, validated, and testable independently. | Every tool exposes name, description, parameters, and required fields; adding a tool requires registration and tests, not changes to the conversation loop. |
| **NFR-11** | Portability and cost awareness | The agent must run in local, serverless, and container environments and avoid mandatory model spend. | Configuration-driven provider and storage choices; deterministic mode requires no model calls; optional integrations can be disabled without code changes. |

---

## 7. Success Metrics

| Area | Metric | Launch Target | How Measured |
| --- | --- | --- | --- |
| **Conversational execution** | Share of benchmark requests that select and successfully execute expected tools | At least 95% for supported deterministic intents | Evaluation suite of representative requests and expected tool traces |
| **Truthfulness** | False-success rate: turns claiming a mutation that no successful tool performed | 0 | Automated trace assertions and manual review |
| **Invitation capture** | Extracted draft acceptance or light-edit rate on a test invitation set | At least 80% | Human review of draft vs source invitations |
| **Time to value** | Median time from invitation upload to saved event | Under 2 minutes | Instrumented chat/extraction events |
| **Hosting activation** | Median turns to create a plan with venue/theme/food/budget context | 5 turns or fewer | Session analytics |
| **Reliability** | Core deterministic flow pass rate | 100% in release regression | Automated test suite and end-to-end harness |
| **Resilience** | Turns completed when LLM is unavailable | 100% for deterministic intents | Forced-fallback test run |
| **Latency** | p95 latency for CRUD, heuristic chat, and LLM chat | Under 1s / 3s / 8s respectively | Server-side timing metrics |
| **Safety** | Sensitive actions without required confirmation | 0 | Test assertions on delete and email flows |
| **Privacy** | Cross-user access through normal tool calls | 0 | Isolation tests with multiple users and sessions |
| **Engagement** | Sessions containing at least two substantive turns | At least 50% of test cohort sessions | Session analytics (pilot target) |

---

## 8. Assumptions, Dependencies, and Constraints

### 8.1 Assumptions

- Each request represents one user; state is keyed by `user_id` and not shared across users.
- The client supplies a stable `user_id`; production clients derive it from an authenticated identity.
- Common deterministic requests are expressed in English; locale is passed through for future multilingual behaviour.
- Users confirm extracted drafts before they become saved events.
- Users understand that travel, budget, venue, gift, and festival guidance is planning assistance rather than a binding quote, booking, or official observance date.
- Optional external services may be disabled, misconfigured, or temporarily unavailable.

### 8.2 Dependencies

| Dependency | Required? | Purpose | If Unavailable |
| --- | --- | --- | --- |
| Python HTTP runtime and agent service | Yes | Serves the API and runs the agent | Agent cannot run |
| Deterministic planner and tool registry | Yes | Core planning without external models | Agent cannot complete core flows |
| Persistent state store | Yes for multi-request use | Stores events, plans, sessions, and preferences | In-memory fallback may be used for ephemeral or test use |
| LLM provider (OpenAI-compatible or Bedrock) | No | Flexible natural-language reasoning and generation | Heuristic planner handles supported intents |
| Multimodal provider capability | No | Vision and audio transcription for extraction | Text/PDF/DOCX inputs still work; media inputs return warnings |
| Routing service | No | Travel-time estimates | Built-in estimate fallback is used |
| Email provider | No | Invitation and digest delivery | Previews and local records still work; sending reports not configured |
| Object storage | No | User-scoped artifacts, exports, presigned downloads | Non-storage flows continue; artifact calls report unavailable |
| External memory or inference services | No | Optional memory recall/save and external model endpoints | Local memory and core tools continue |
| Identity provider / JWT verification | Required in production | Protects protected `/agent/*` routes | Public demo mode only when authentication is explicitly disabled |

### 8.3 Constraints

- No payment processing, vendor booking, or live inventory is available.
- No live weather, flight, or traffic data is included by default; travel figures are estimates.
- The heuristic planner covers a curated set of intents and is not a general-purpose language model.
- Image and audio extraction cannot work without a configured multimodal provider.
- Festival dates, especially movable festivals, are informational and must be verified by the user before commitments.
- State isolation depends on identity being enforced by the calling application or optional authentication.
- Email delivery depends on an external configured sender identity and is subject to that provider's verification rules.

---

## 9. Risks and Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| **LLM unavailable, slow, or unauthorized** | Complex requests fail or degrade | Automatic fallback to heuristic planner for supported intents; expose provider status; keep core flows LLM-free |
| **Model claims an action that did not occur** | User trusts a false event, email, or plan change | Tool-gated execution; reply generated from tool results; zero tolerance for false-success metrics |
| **Extraction misreads a date, venue, or title** | Wrong calendar entry or plan | Draft-first flow; show raw text and warnings; require confirmation; roll forward omitted past years transparently |
| **Travel estimates are inaccurate** | User arrives late or leaves too early | Use routing adapter when configured; label estimates; add buffers; show assumptions |
| **Guest check-in mistakes or duplicate guests** | Incorrect attendance counts | Support undo; deduplicate guests by name/contact; prevent check-in for declined guests |
| **Email sent without intent or reported as sent when not** | Embarrassment or false assurance | Explicit confirmation; recipient validation; per-recipient delivery status; never mark unconfigured delivery as sent |
| **Budget or split calculation errors** | Financial confusion | Separate estimated, actual, and paid totals; test equal and weighted splits; show assumptions and settlements |
| **Privacy leak through caller-supplied `user_id` or missing auth** | Cross-user data exposure | Require authentication in production; scope all operations by authenticated identity; fail closed when auth is required but misconfigured |
| **Festival date inaccuracy** | Plans created for the wrong day | Mark festival guides informational; require confirmation for movable festivals; use verified date source before authoritative use |
| **Unbounded tool loops or runaway model calls** | Latency and cost spikes | Limit tool steps per turn; configurable history and upload limits; expose timeout/error paths |
| **Scope creep across too many domains** | Shallow behaviour and fragile tools | Keep a structured tool registry, domain ownership, test coverage, and explicit out-of-scope boundaries |

---

## 10. Release Scope and Roadmap

| Phase | Scope | Exit Criteria |
| --- | --- | --- |
| **Phase 1: MVP** | Multi-turn chat, 67 tools, heuristic and optional LLM modes, draft-first extraction, per-user state, summaries/reports, optional integrations | Core flows pass regression; tool discovery reports complete schemas; deterministic mode works offline; API contracts documented |
| **Phase 2: Production hardening** | Enforced authentication, concurrency-safe state writes, richer evaluation harness, user data export/deletion, clearer ambiguity handling, multilingual NLU, verified festival date source | Auth fails closed; isolation and concurrency tests pass; evaluation thresholds in Section 7 are met; privacy operations verified |
| **Phase 3: Expansion** | Scheduled notification delivery, shared/multi-user plans, richer multimodal understanding, live travel/weather adapters, payments or vendor integrations where justified | New capabilities have explicit requirements, safety controls, and no regression in core planning metrics |

**MVP definition of done:**

- A new user can complete the core attendee journey: extract invitation, confirm event, check conflicts, add reminder.
- A new user can complete the core host journey: create plan, get venue/theme/food/budget suggestions, add guests, track tasks/expenses, and generate a brief or post-event report.
- All mutations are traceable to validated tools.
- Core deterministic flows work with no LLM configured.
- Errors and unconfigured optional features are reported honestly.

---

## 11. Worked Examples

Set a base URL for the examples:

```bash
export AGENT_URL="http://localhost:8000"
```

### 11.1 Example 1: Create an Event from Chat

```bash
curl -s -X POST "$AGENT_URL/agent/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "demo-user-001",
    "session_id": "demo-session-001",
    "message": "Add a dentist appointment on 20 December 2026 at 5pm",
    "timezone": "Asia/Kolkata"
  }'
```

Abridged response:

```json
{
  "session_id": "demo-session-001",
  "reply": "Added \"dentist appointment\" to your calendar for 20 Dec 2026, 5:00 PM.",
  "tool_calls": [
    {
      "name": "create_event",
      "arguments": {
        "user_id": "demo-user-001",
        "title": "dentist appointment",
        "start": "2026-12-20T17:00:00+05:30"
      },
      "ok": true,
      "error": null
    }
  ],
  "actions": [
    {
      "type": "event",
      "tool": "create_event",
      "event": {
        "title": "dentist appointment",
        "start": "2026-12-20T17:00:00+05:30"
      }
    }
  ],
  "attachments": []
}
```

The event is now retrievable with:

```bash
curl -s "$AGENT_URL/agent/events?user_id=demo-user-001"
```

### 11.2 Example 2: Extract an Invitation Without Auto-Saving

```bash
curl -s -X POST "$AGENT_URL/agent/extract" \
  -F "file=@diwali-invite.pdf;type=application/pdf" \
  -F "hint=Diwali party invitation" \
  -F "timezone=Asia/Kolkata"
```

Abridged observed result for a text invitation without a year:

```text
draft.title    = "Diwali party"
draft.start    = "2027-11-10T19:00:00+05:30"
draft.location = "Taj Hotel"
source         = "pdf"
raw_text       = extracted invitation text
warnings       = any inference or uncertainty notes, if present
suggested_message = "Add this event: Diwali party on 2027-11-10T19:00:00+05:30."
```

Because 10 November 2026 had already passed when the invitation was processed, the parser inferred the next occurrence in 2027. **No event was saved.** To save it, the user sends the suggested message through `/agent/chat`, or asks directly:

> "Add Diwali party on 10 November 2027 at 7pm at Taj Hotel."

That turn calls `create_event` and returns an event action and confirmation.

### 11.3 Example 3: Host a Diwali Party

Turn 1:

```bash
curl -s -X POST "$AGENT_URL/agent/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "host-user-001",
    "session_id": "host-session-001",
    "message": "Plan a Diwali party for 20 people with a budget of INR 20000 on 20 December 2026 at Home",
    "timezone": "Asia/Kolkata"
  }'
```

The agent calls `create_plan` and returns a populated plan. Behind the scenes, `create_plan`:

- builds venue, theme, dress code, food, games, gift, budget, invitation, checklist, and timeline suggestions;
- stores the plan;
- creates a linked four-hour calendar event; and
- creates two reminders: one day before and two hours before.

Turn 2:

```bash
curl -s -X POST "$AGENT_URL/agent/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "host-user-001",
    "session_id": "host-session-001",
    "message": "Use a traditional theme, plan vegetarian food, and add a few games",
    "timezone": "Asia/Kolkata"
  }'
```

Expected tool activity:

| User intent | Tool | Effect |
| --- | --- | --- |
| Choose a theme | `plan_theme` / `suggest_theme` | Theme options returned and selected theme saved to plan |
| Plan food | `plan_food` / `suggest_food` | Quantities, groceries, and prep timeline updated |
| Plan entertainment | `plan_entertainment` / `suggest_games` | Games and schedule suggestions added to plan |

Retrieve stored plans:

```bash
curl -s "$AGENT_URL/agent/plans?user_id=host-user-001"
```

Abridged plan shape:

```json
{
  "count": 1,
  "plans": [
    {
      "id": "plan-id",
      "occasion": "Diwali party",
      "date": "2026-12-20",
      "venue": "Home",
      "headcount": 20,
      "budget": 20000,
      "currency": "INR",
      "theme": "Traditional"
    }
  ]
}
```

### 11.4 Example 4: Guests, RSVP, Check-In, and Invitations

Add guests with contact details:

```bash
curl -s -X POST "$AGENT_URL/agent/guests" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "host-user-001",
    "plan_id": "plan-id",
    "guests": [
      {"name": "Asha", "email": "asha@example.com"},
      {"name": "Rohan", "email": "rohan@example.com"},
      {"name": "Meera", "email": "meera@example.com"}
    ]
  }'
```

Mark Asha accepted and check her in through chat:

```json
{
  "user_id": "host-user-001",
  "message": "Mark Asha as accepted and check her in",
  "timezone": "Asia/Kolkata"
}
```

This selects `update_rsvp` and `checkin_guest`. Repeating the check-in with `undo=true` — for example, "Undo Asha check-in" — clears check-in state without deleting the guest. Declined guests cannot be checked in.

Generate invitation previews without sending:

```bash
curl -s -X POST "$AGENT_URL/agent/guests/invitations" \
  -H "Content-Type: application/json" \
  -d '{"user_id": "host-user-001", "plan_id": "plan-id"}'
```

Send only with confirmation when an email sender is configured:

```bash
curl -s -X POST "$AGENT_URL/agent/guests/invitations/send" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "host-user-001",
    "plan_id": "plan-id",
    "channel": "email",
    "confirm": true
  }'
```

If the sender is not configured, the result reports `sent: 0` with per-guest `not_configured` status. It never reports delivery that did not happen.

### 11.5 Example 5: Expenses, Budget, and Equal Split

Record an actual expense:

```bash
curl -s -X POST "$AGENT_URL/agent/expenses" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "host-user-001",
    "plan_id": "plan-id",
    "description": "Sweets and snacks",
    "category": "food",
    "estimated_cost": 4500,
    "actual_cost": 4500,
    "paid": true
  }'
```

Split 4,500 equally across three people:

```bash
curl -s -X POST "$AGENT_URL/agent/expenses/split" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "host-user-001",
    "total": 4500,
    "people": ["Asha", "Rohan", "Meera"]
  }'
```

Abridged result:

```json
{
  "ok": true,
  "total": 4500,
  "total_label": "₹4,500",
  "split_between": 3,
  "shares": [
    {"name": "Asha", "share": 1500, "share_label": "₹1,500"},
    {"name": "Rohan", "share": 1500, "share_label": "₹1,500"},
    {"name": "Meera", "share": 1500, "share_label": "₹1,500"}
  ],
  "settlements": []
}
```

`total` can be omitted when `plan_id` or `event_id` is supplied, in which case the recorded actual total or budget is used. Weighted splits use `shares` as proportional weights; `paid_by` produces settlement lines.

Read the budget summary:

```bash
curl -s "$AGENT_URL/agent/budget/summary?user_id=host-user-001&plan_id=plan-id"
```

### 11.6 Example 6: Attendance Feasibility and Travel Estimate

```bash
curl -s -X POST "$AGENT_URL/agent/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "guest-user-001",
    "message": "Find a free 90 minute slot tomorrow and estimate travel from my office to a 7pm dinner at Taj Hotel",
    "timezone": "Asia/Kolkata"
  }'
```

Expected tool activity:

| Tool | Result |
| --- | --- |
| `find_free_slots` | Available 90-minute windows for the requested day, excluding saved events |
| `estimate_travel` | Estimated travel minutes and leave-by guidance; labelled as an estimate and using a routing adapter if configured |
| `analyze_invitations` | When invitation details are in context, identifies conflicts and feasibility concerns |

For a multi-invitation scenario, the client can call `POST /agent/invitations/analyze` directly with the invitation text or extracted drafts and the user's existing calendar.

---

## Appendix A: Registered Tools (67)

The following is the complete unique tool catalogue, grouped by domain. Descriptions and JSON schemas are available at `GET /agent/tools`.

| Domain | Tools |
| --- | --- |
| **Calendar, festivals, and attendance (20)** | `create_event`, `update_event`, `delete_event`, `list_events`, `search_events`, `detect_conflicts`, `find_free_slots`, `plan_day`, `estimate_travel`, `create_recurring_event`, `manage_recurring_series`, `find_alternative_slots`, `schedule_summary`, `detect_duplicate_events`, `bulk_create_events`, `export_calendar_ics`, `mark_festival`, `list_festivals`, `festival_lookup`, `festival_guide` |
| **Plans, venues, theme, food, and entertainment (16)** | `create_plan`, `update_plan`, `get_plan`, `list_plans`, `delete_plan`, `suggest_venue`, `compare_venues`, `suggest_theme`, `plan_theme`, `suggest_food`, `plan_food`, `suggest_games`, `plan_entertainment`, `suggest_gifts`, `suggest_dress_code`, `budget_breakdown` |
| **Guests and invitations (6)** | `manage_guests`, `update_rsvp`, `checkin_guest`, `generate_guest_invitations`, `send_invitations`, `generate_invitation` |
| **Tasks, shopping, gifts, and finance (9)** | `manage_tasks`, `manage_shopping`, `shopping_summary`, `recommend_gifts`, `manage_gifts`, `gift_summary`, `manage_expenses`, `budget_summary`, `split_expenses` |
| **Reminders and reports (7)** | `create_reminder`, `list_reminders`, `schedule_reminders`, `manage_reminder`, `notification_digest`, `proactive_brief`, `post_event_report` |
| **Personalisation and ingestion (6)** | `manage_preferences`, `manage_memory`, `personalized_recommendations`, `parse_event_text`, `extract_multiple_events`, `analyze_invitations` |
| **Optional integration tools (3)** | `aws_integration_status`, `cloud_operation`, `cloud_memory` |

---

## Appendix B: Glossary

| Term | Definition |
| --- | --- |
| **Agent** | The conversational planning service that interprets requests, selects tools, persists data, and replies |
| **Tool** | A named, schema-validated operation the agent can execute, such as `create_event` or `split_expenses` |
| **Tool call trace** | The record of tool names, arguments, success/error status, and results returned with a chat turn |
| **Action** | A structured, client-consumable record of a successful side effect, such as a created event or updated guest |
| **Session** | A conversation thread scoped to a user; resetting it does not delete saved domain records |
| **Plan** | A structured hosting record containing occasion, date, headcount, budget, venue, recommendations, and links to related records |
| **Draft** | An extracted event proposal that requires confirmation before it becomes a saved event |
| **Heuristic planner** | The deterministic intent parser and tool selector that works without an LLM |
| **Provider** | The configured reasoning mode: heuristic, OpenAI-compatible, or Bedrock |
| **State** | The per-user persisted collection of events, plans, guests, tasks, shopping, gifts, expenses, reminders, preferences, memories, and sessions |
| **Fail-open** | An optional integration failing or being unconfigured does not block core planning operations |
| **Fail-closed** | A required security control, such as authentication when required, rejects requests if it cannot be enforced |
