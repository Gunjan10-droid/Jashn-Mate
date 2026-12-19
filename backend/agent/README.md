# FestiSync AI Agent

Standalone AI agent service for FestiSync. It is designed for the FestiSync frontend and AWS deployment while remaining self-contained in `backend/agent/`. It does not include a web page.

The agent handles two flows:

- **Attending**: add or import invite details, extract multiple invitations at once, find clashes, travel legs and free time, recommend feasible event combinations, and build a day itinerary with leave-by times.
- **Hosting**: plan a party or event end-to-end with venue comparison, theme and dress code, food quantities/recipes/grocery and prep timelines, games/entertainment, gift recommendations and tracking, shopping lists, budgets and expense splits, guest lists with RSVP/check-in/invitations, tasks, reminders, digests, post-event reports and proactive briefs.

It also supports calendar CRUD, search, recurrence, recurring-series edits, alternative slots, duplicate detection/merge, bulk event creation, ICS import/export, festival lookup/guides/marking, event reminders, personalized recommendations, preference/memory storage, and multimodal input (text, PDF, DOCX, ICS/calendar, HTML, images, audio). Optional AWS integrations for Bedrock, AgentCore, Lambda operations, SES email and structured CloudWatch/AgentCore observability are fail-open: with no AWS configuration the deterministic offline planner remains fully functional.

## Quick start

From `backend/agent/`:

```bash
pip install -r requirements.txt
cp .env.example .env
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

With no model credentials, the service runs in deterministic offline mode (`heuristic`). Open `http://localhost:8000/docs` for Swagger UI.

Run tests:

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Configuration

Environment variables use the `AGENT_` prefix. See `.env.example`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `AGENT_PROVIDER` | `auto` | `auto`, `openai`, `bedrock`, or `heuristic` |
| `AGENT_OPENAI_API_KEY` | — | Enables OpenAI (or OpenAI-compatible) provider |
| `AGENT_OPENAI_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible endpoint |
| `AGENT_OPENAI_MODEL` | `gpt-4o-mini` | Tool-calling model |
| `AGENT_OPENAI_VISION_MODEL` | `gpt-4o-mini` | Image/screenshot extraction |
| `AGENT_OPENAI_TRANSCRIBE_MODEL` | `whisper-1` | Audio transcription |
| `AGENT_BEDROCK_ENABLED` | `false` | Force Bedrock provider |
| `AGENT_BEDROCK_MODEL_ID` | `amazon.nova-pro-v1:0` | Bedrock model |
| `AGENT_BEDROCK_REGION` | `us-east-1` | Bedrock region |
| `AGENT_TIMEZONE` | `Asia/Kolkata` | Default timezone |
| `AGENT_CURRENCY` | `INR` | Currency for budgets/cards |
| `AGENT_STORE_PATH` | `data/agent_store.json` | JSON store path; set to `""` for in-memory |
| `AGENT_CORS_ORIGINS` | `*` | Comma-separated allowed origins |
| `AGENT_OSRM_BASE_URL` | — | Optional OSRM server for travel estimates |
| `AGENT_AWS_REGION` | `ap-south-1` | Default region for shared AWS clients |
| `AGENT_AGENTCORE_ENABLED` | `false` | Enable optional Bedrock AgentCore integrations |
| `AGENT_AGENTCORE_REGION` | `us-east-1` | AgentCore region |
| `AGENT_AGENTCORE_MEMORY_ID` | — | AgentCore memory resource ID for recall/save |
| `AGENT_AGENTCORE_RUNTIME_ARN` / `AGENT_AGENTCORE_GATEWAY_URL` | — | Optional AgentCore runtime ARN or gateway URL |
| `AGENT_OPS_LAMBDA_NAME` | — | Optional AWS Lambda operations worker name |
| `AGENT_OPS_LAMBDA_REGION` | `AGENT_AWS_REGION` | Operations worker region |
| `AGENT_SES_SENDER` | — | Verified Amazon SES sender for invitation/reminder email |
| `AGENT_SES_REGION` | `AGENT_AWS_REGION` | SES region |
| `AGENT_LOG_LEVEL` | `INFO` | Structured log level |
| `AGENT_STORE_BACKEND` | `auto` | `auto`, `json`, `dynamodb`, `rds`, or `memory` |
| `AGENT_DYNAMODB_TABLE` | — | DynamoDB state-document table (auto-selects DynamoDB) |
| `AGENT_DYNAMODB_REGION` | `AGENT_AWS_REGION` | DynamoDB region |
| `AGENT_DYNAMODB_STATE_KEY` | `STATE` | DynamoDB partition key for the state document |
| `AGENT_RDS_CLUSTER_ARN` / `AGENT_RDS_SECRET_ARN` | — | Aurora PostgreSQL cluster and secret for RDS Data API persistence |
| `AGENT_RDS_DATABASE` | `festsync` | Aurora database name |
| `AGENT_RDS_REGION` | `AGENT_AWS_REGION` | RDS Data API region |
| `AGENT_S3_BUCKET` | — | Amazon S3 bucket for artifacts, exports, reports and receipts |
| `AGENT_S3_REGION` | `AGENT_AWS_REGION` | S3 region |
| `AGENT_S3_PREFIX` | `agent` | Root prefix inside the artifacts bucket |
| `AGENT_S3_PRESIGN_SECONDS` | `3600` | Presigned download URL lifetime |
| `AGENT_COGNITO_USER_POOL_ID` / `AGENT_COGNITO_APP_CLIENT_ID` | — | Enable optional Amazon Cognito JWT verification on `/agent/*` |
| `AGENT_COGNITO_REGION` | `AGENT_AWS_REGION` | Cognito user-pool region |
| `AGENT_COGNITO_REQUIRED` | `false` | Fail closed when auth is required but Cognito is not configured |
| `AGENT_SAGEMAKER_ENDPOINT_NAME` | — | Optional Amazon SageMaker AI real-time inference endpoint |
| `AGENT_SAGEMAKER_REGION` | `AGENT_AWS_REGION` | SageMaker region |

Provider selection: `auto` picks OpenAI when `AGENT_OPENAI_API_KEY` is set, Bedrock when `AGENT_BEDROCK_ENABLED=true` or AWS credentials are present, otherwise `heuristic`. If a configured provider fails during a chat request, the built-in planner handles the turn.

## API

All JSON endpoints accept/return JSON. `user_id` scopes stored data; `session_id` keeps chat history and pending questions.

- `GET /health` — provider and tool status
- `GET /agent/tools` — tool schemas and descriptions
- `POST /agent/chat` — main conversational endpoint
- `POST /agent/extract` — multipart file extraction (`file`, optional `hint`, optional `timezone`)
- `GET /agent/sessions/{session_id}?user_id=...` / `DELETE` same — history and reset
- `GET /agent/events?user_id=...&from=&to=&category=&q=` — list/search events
- `POST /agent/events` — create event (`user_id` required in payload)
- `PATCH /agent/events/{event_id}` — update event (`user_id` required in payload)
- `DELETE /agent/events/{event_id}?user_id=...` — delete event
- `GET /agent/plans?user_id=...`, `GET /agent/plans/{plan_id}?user_id=...`
- `GET /agent/reminders?user_id=...`
- `GET /agent/festivals?days=365`
- `GET /agent/festival-guide?name=Diwali&year=...` — festival guide, food, decor, gifts, prep checklist
- `POST /agent/calendar/recurring`, `PATCH /agent/calendar/recurring/{series_id}` — create/list/update/skip/delete recurring series
- `POST /agent/calendar/bulk` — preview/confirm bulk event creation
- `GET /agent/calendar/alternatives`, `/agent/calendar/summary`, `/agent/calendar/duplicates`, `/agent/calendar/ics`
- `POST /agent/extract-multiple`, `/agent/invitations/analyze` — multi-event drafts and feasibility analysis
- `GET/POST /agent/guests`, `PATCH /agent/guests/{id}`, `POST /agent/guests/rsvp`, `/checkin`, `GET /agent/guests/checkin/{code}`, `/invitations`, `/invitations/send`
- `GET/POST /agent/tasks`, `PATCH/DELETE /agent/tasks/{id}`
- `POST /agent/venues/compare`, `/agent/food/plan`, `/agent/entertainment/plan`, `/agent/theme/plan`, `/agent/gifts/recommend`
- `GET/POST /agent/gifts`, `PATCH /agent/gifts/{id}`, `GET /agent/gifts/summary`
- `GET/POST /agent/shopping`, `PATCH /agent/shopping/{id}`, `GET /agent/shopping/summary`
- `GET/POST /agent/expenses`, `PATCH /agent/expenses/{id}`, `GET /agent/budget/summary`, `POST /agent/expenses/split`
- `GET/PUT /agent/preferences`, `GET/POST /agent/memories`
- `POST /agent/recommendations`, `GET /agent/brief`, `GET /agent/digest`, `POST /agent/post-event`
- `POST /agent/reminders/schedule`, `PATCH /agent/reminders/{id}`
- `GET /agent/aws/status`, `POST /agent/aws/operation`, `/agent/aws/runtime`, `GET/POST /agent/aws/memory`
- `GET /agent/auth/me` — Cognito authentication status/claims (when configured)
- `POST/GET /agent/aws/s3/artifacts`, `GET/DELETE /agent/aws/s3/artifacts/{key}` — S3 upload/list/presigned-download/delete
- `POST /agent/aws/sagemaker/predict` — optional SageMaker AI real-time inference

### Chat request

```json
{
  "user_id": "user_123",
  "session_id": "optional-session-id",
  "message": "Plan a birthday party for 20 people with budget 10000 on 25 Dec in Pune",
  "attachments": [
    {
      "filename": "invite.pdf",
      "mime_type": "application/pdf",
      "data_base64": "..."
    }
  ],
  "timezone": "Asia/Kolkata"
}
```

`session_id` is generated when omitted. Attachments support plain base64 or data URLs.

### Chat response

```json
{
  "session_id": "optional-session-id",
  "reply": "Human-readable answer",
  "tool_calls": [
    {"name": "create_plan", "arguments": {"occasion": "birthday"}, "ok": true, "result": {}, "error": null}
  ],
  "actions": [
    {"type": "event", "tool": "create_plan", "event": {}},
    {"type": "plan", "tool": "create_plan", "plan": {}}
  ],
  "attachments": [
    {"filename": "invite.pdf", "source": "pdf", "chars": 320, "warnings": []}
  ]
}
```

`actions` are optional frontend side effects. Types include `event`, `event_deleted`, `deleted`, `plan`, `reminder`, `invitation` (with `html`, `text`, `template`), `guest`, `task`, `shopping`, `gift`, `expense`, `memory`, `preferences`, `report`, `invitations`, and `invitations_sent`. Existing action shapes are unchanged; unknown new action types can be ignored by older frontend builds.

## Supported requests

- `Add meeting with Rahul tomorrow at 4 pm`
- `Add Diwali Party on 20 Dec 2026 at 7 pm at Home`
- `Extract multiple events: 1. Dinner on 20 Dec 2026 at 7 pm at Home. 2. Lunch on 21 Dec 2026 at 12 pm at Office.`
- `Analyze these invitations for feasibility: ...`
- `Find alternative slots for meeting with Rahul`
- `Schedule weekly team call for 5 weeks with a reminder 30 minutes before`
- `Export my calendar as ICS`
- `Add guest Asha with email asha@example.com to the Diwali party`
- `RSVP accepted for Asha` / `Check in Asha`
- `Add task order mithai due 19 Dec for Diwali party` / `Show my tasks` / `complete task order mithai`
- `Add Diyas 6 to shopping list for Diwali party` / `show shopping summary`
- `Recommend a gift for Mom who loves cooking under ₹3000`
- `Track gift Silk scarf for Mom` / `gift summary`
- `Add expense 4500 for sweets to Diwali party` / `show budget summary` / `split 4500 between A, B and C`
- `Compare venues Home and Royal Banquet for 20 guests`
- `Plan food for Diwali party for 20 vegetarians` / `Plan entertainment for Diwali party` / `Plan a theme for Diwali party at home`
- `Remember that Mom loves silk scarves` / `What do you remember about me?`
- `Personalized recommendations for Diwali` / `Proactive planning brief for 30 days` / `Weekly digest` / `Post-event report for Diwali party`
- `Explain AWS integration status` / `Run cloud operation calendar` / `Check cloud memory`
- `show my events`
- `move meeting with Rahul to tomorrow at 5 pm`
- `delete meeting with Rahul` (then reply `yes`)
- `Can I manage all my events tomorrow?`
- `How long from Home to Taj Hotel if I need to reach by 7 pm?`
- `find free slots tomorrow`
- `When is Diwali?`
- `mark Diwali on my calendar`
- `Plan a birthday party for 20 people with budget 10000 on 25 Dec in Pune`
- `suggest a place`
- `change budget to 15000`
- `change theme to Bollywood Retro`
- `make the venue Taj Hotel`
- `show invitation`
- `set a reminder for the birthday plan 2 hours before`
- `show my reminders`
- `delete the birthday plan`

During a plan conversation, the agent first asks for missing occasion/date/headcount/budget. It then asks whether a venue is known, or suggests venues when the user says `suggest`. The venue suggestion list excludes virtual/video-call options unless the user asks for something online.

## Multimodal input

`POST /agent/extract` accepts one uploaded file and returns a structured draft, raw extracted text, source, warnings, and a suggested chat message. Chat attachments can also be sent inline in `POST /agent/chat`.

- Text/Markdown/CSV/JSON/HTML: extracted directly.
- ICS calendar files: parsed into summary/start/end/location text and exact ICS date-times are trusted when saving the event.
- PDF: extracted with `pypdf`; scanned/image-only PDFs return a warning.
- DOCX: extracted with optional `python-docx`.
- Images: sent to the configured vision model (OpenAI or Bedrock). In offline mode a warning explains that no vision model is configured.
- Audio/video: transcribed with OpenAI speech-to-text. Bedrock audio is not supported; a warning suggests using OpenAI.

Unreadable attachments return a clear warning instead of being silently ignored.

## Tools

67 tools are registered in `festi_agent/tools.py` (28 core + 39 extended feature tools):

- **Calendar and events**: `create_event`, `update_event`, `delete_event`, `list_events`, `search_events`, `mark_festival`, `list_festivals`, `festival_lookup`, `detect_conflicts`, `find_free_slots`, `plan_day`, `estimate_travel`, `create_recurring_event`, `manage_recurring_series`, `find_alternative_slots`, `schedule_summary`, `detect_duplicate_events`, `bulk_create_events`, `export_calendar_ics`, `analyze_invitations`, `extract_multiple_events`, `festival_guide`.
- **Plans, venues, food and entertainment**: `create_plan`, `update_plan`, `get_plan`, `list_plans`, `delete_plan`, `suggest_venue`, `compare_venues`, `suggest_theme`, `plan_theme`, `suggest_food`, `plan_food`, `suggest_games`, `plan_entertainment`, `suggest_gifts`, `suggest_dress_code`, `budget_breakdown`.
- **Guests and tasks**: `manage_guests`, `update_rsvp`, `checkin_guest`, `generate_guest_invitations`, `send_invitations`, `manage_tasks`.
- **Shopping, gifts and finance**: `manage_shopping`, `shopping_summary`, `recommend_gifts`, `manage_gifts`, `gift_summary`, `manage_expenses`, `budget_summary`, `split_expenses`.
- **Personalization and reports**: `manage_preferences`, `manage_memory`, `personalized_recommendations`, `proactive_brief`, `notification_digest`, `post_event_report`.
- **Invitations and reminders**: `generate_invitation`, `schedule_reminders`, `manage_reminder`, `create_reminder`, `list_reminders`.
- **Documents/extraction**: `parse_event_text`, `extract_multiple_events`, `analyze_invitations`.
- **Optional AWS**: `aws_integration_status`, `cloud_operation`, `cloud_memory`.

Tool results are fail-open for AWS: missing credentials, boto3, SES sender, Lambda name or AgentCore config returns a clear `configured: false`/error instead of throwing. AgentCore recall/save is attempted only when memory is configured, and structured JSON `chat_start`/`chat_complete`/`cloud_operation` logs are emitted for observability.

## AWS deployment

`handler.py` exposes a Mangum handler (`handler.handler`) for API Gateway HTTP API + AWS Lambda. Package the `backend/agent/` directory with dependencies (for example via a Lambda container image built from `Dockerfile`, or a zip built in a Lambda-compatible environment).

Set at least:

```text
AGENT_PROVIDER=heuristic   # or openai / bedrock
AGENT_STORE_PATH=/tmp/agent_store.json   # or a mounted persistent path
AGENT_CORS_ORIGINS=*
```

The JSON store is local to the process/filesystem. For serverless production, use the DynamoDB backend (`AGENT_STORE_BACKEND=dynamodb` + `AGENT_DYNAMODB_TABLE`) or the RDS Data API backend (`AGENT_STORE_BACKEND=rds` + the two ARNs). `Dockerfile` builds a FastAPI container exposing port 8000.

Optional infrastructure templates live in `infrastructure/`:

- `infrastructure/template.yaml` — main SAM template: API Gateway HTTP API, agent Lambda, operations worker Lambda, DynamoDB state table, S3 artifacts bucket, IAM for DynamoDB/S3/SES/Bedrock/AgentCore/SageMaker/RDS, and optional SageMaker/Cognito/RDS settings.
- `infrastructure/ecs-fargate.yaml` — ECS Fargate deployment of the agent container.
- `infrastructure/compute-alternatives.yaml` — optional single-instance EC2 or Lightsail deployment of the container image.
- `infrastructure/rds.yaml` — optional Aurora PostgreSQL Serverless v2 cluster for the RDS Data API backend.
- `infrastructure/amplify.yaml` — optional AWS Amplify Hosting for the Next.js frontend.
- `infrastructure/ops_worker.py` — Lambda worker for calendar ICS export to S3, budget/gift/event/reminder jobs and SES email operations.
- `infrastructure/README.md` — AWS coverage matrix, deployment steps and operation details.

Set `AGENT_OPS_LAMBDA_NAME` to enable `cloud_operation`; set `AGENT_S3_BUCKET`, `AGENT_AGENTCORE_*`, `AGENT_SES_SENDER`, `AGENT_SAGEMAKER_ENDPOINT_NAME` and `AGENT_COGNITO_*` for the corresponding optional integrations. Every integration is fail-open except explicitly required Cognito auth: with no AWS credentials the offline heuristic agent and local store remain fully functional. No AWS resources are created automatically by the application itself.

## Notes and limits

- General travel estimates are deterministic approximations unless `AGENT_OSRM_BASE_URL` is configured; responses label them as estimates.
- Festival dates for fixed festivals are exact; lunar dates are tabulated for 2025–2028 and marked approximate where regional variation applies.
- The heuristic parser is designed for English event and party phrasing. Complex free-form phrasing benefits from a configured LLM provider.
- Frontend integration files are owned by other project contributors; this folder intentionally contains only the agent service and tests.
