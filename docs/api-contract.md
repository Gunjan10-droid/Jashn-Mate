# Dashboard API contract

The Events backend serves `GET /dashboard`. See the [Phase 2 setup and event API](development-guide.md) for authentication, write endpoints, and deployment.

## Request

Use `GET {NEXT_PUBLIC_API_BASE_URL}/dashboard` with `Accept: application/json`. The service must derive the account from a validated access token and scope every read to that account. The frontend sends a Cognito access token obtained through the connected account flow. Demo sign-in cannot access the Events API.

A cross-origin deployment must allow the frontend origin and the authorization header in CORS. Return `Cache-Control: private, no-store` for account responses. The browser maintains a short-lived in-memory cache scoped to the mounted session.

## Success

Return HTTP 200 with an application/json body. Counts describe a single snapshot across the account, even if the event and activity lists are capped.

```json
{
  "data": {
    "statistics": {
      "totalEvents": 5,
      "upcomingEvents": 3,
      "completedEvents": 2,
      "pendingEvents": 2
    },
    "upcomingEvents": [
      {
        "id": "evt_21",
        "name": "Winter dinner",
        "category": "Celebration",
        "startsAt": "2026-12-23T19:00:00+05:30",
        "venue": "Cedar House",
        "giftRequired": true,
        "status": "planned"
      }
    ],
    "nextFestival": null,
    "gifts": { "required": 2, "planned": 1, "purchased": 1 },
    "recentActivity": [
      {
        "id": "act_42",
        "type": "event.created",
        "title": "Winter dinner",
        "occurredAt": "2026-12-18T10:15:00Z"
      }
    ]
  }
}
```

| Field | Definition |
| --- | --- |
| `statistics.totalEvents` | All saved events in the account, including completed and cancelled events. Omit deleted events. |
| `statistics.upcomingEvents` | Planned events starting at or after the snapshot instant. |
| `statistics.completedEvents` | Events with completed status, independent of their scheduled time. |
| `statistics.pendingEvents` | Planned events with no saved plan, independent of their scheduled time. This count can overlap upcoming events. |
| `upcomingEvents` | A bounded list of upcoming events ordered by ascending `startsAt`, with stable IDs. Use `null` when a venue is missing. Return status `pending` or `planned`. |
| `nextFestival` | The next verified local calendar date including today, represented as `YYYY-MM-DD`, or `null`. Supply dates for movable festivals only once verified. The frontend can fall back to dated entries in the repository catalog. |
| `gifts` | Required, planned, and purchased counts across upcoming events that require gifts. A required event with no gift record contributes one pending item. An event can have multiple gift items. |
| `plannedFestivalActivities` | Number of saved activities in festival plans. |
| `upcomingReminders` | Up to five upcoming account reminders ordered by scheduled time. |
| `recentActivity` | A bounded list ordered newest first, backed by real account activity. Use stable IDs and title text. |

`startsAt` and `occurredAt` include a UTC offset or `Z`. Event and activity times are displayed in the browser’s time zone. Festival dates are date-only and the countdown uses calendar days. Return zero counts, empty arrays, and a nullable festival when appropriate for a new account. Gift counts and statistics are non-negative integers.

Supported activity types are `event.created`, `event.updated`, `event.completed`, `event.cancelled`, `event.deleted`, `plan.created`, and `plan.updated`.

## Errors

Return an application/json envelope with an appropriate HTTP status. Include a stable machine-readable code and a request ID for support. Validation errors may include structured field details. Keep messages suitable for clients and omit stack traces and private data.

```json
{
  "error": {
    "code": "AUTH_REQUIRED",
    "message": "A valid API session is required.",
    "requestId": "req_5a17"
  }
}
```

| Status | Meaning |
| --- | --- |
| `400`, `422` | Request validation failed |
| `401` | Missing, expired, or invalid authentication |
| `403` | Valid session lacks permission |
| `429` | Service rate limit reached |
| `5xx` | Dashboard aggregation or dependency failed |

The API client also classifies cancellation, timeout, network failure, invalid JSON, and schema mismatch. Dashboard reads retry once for transient transport failures or HTTP 500, 502, 503, and 504. User-initiated retry is available in the error state.

## Entity responsibilities

- **Events** supply the dates, venues, event category, gift requirement, and event lifecycle statistics.
- **Plans** supply planning state and plan activity. Demo mode can also show creation activity from browser-local Festival Celebration plans. Those entries carry a “This browser” label.
- **Gifts** supply item-level requirements and purchase status and are linked to events.
- **Reminders** can contribute delivery activity after notification services are implemented.

## Integrated write and session contracts

Requests from Next.js use the same-origin workspace gateway. It forwards a Cognito access token to the API Gateway JWT authorizer. Each Node Lambda derives the owner from the verified subject and accepts only access tokens. Success uses the data envelope and errors contain code, message, request ID and optional details. Authenticate before ownership checks, reject stale writes with 409, and use If-Match on versioned deletes.

| Route | Contract |
| --- | --- |
| GET/POST /events and GET/PATCH/DELETE /events/{eventId} | Create accepts event, sourceType and a UUID requestId. Writes use a version and save UTC instants from the event day, time and IANA zone. The event form supports an optional pickup location. |
| PATCH /events/{eventId}/plan | Versioned edits include attendance, optional departure override, travel data, activities, gift flag and notes. Overrides must precede attendance. |
| POST /uploads/presign, POST /events/extract and GET /events/extract/{jobId} | Owned private upload, text with optional stable request ID or approved upload ID. Poll for structured draft, notes transcript or terminal failure. No implicit event creation. |
| GET /calendar, GET /festivals and GET/PUT /festivals/{festivalId}/plan | Same account events and verified catalog. Celebration plans may mark a gift as required. |
| GET/POST /gifts, GET /gifts/targets and PATCH/DELETE /gifts/{giftId} | Records target an eventId or festivalId and year. Creation supports requestId. A purchase updates the existing gift and disables its participation in reminders. |
| POST /navigation/geocode, /navigation/route and /navigation/arrival | Verified AWS places/routes, bounds-checked coordinates, and accurate arrival fixes for an owned saved destination. |
| GET/POST /reminders, PATCH/DELETE /reminders/{reminderId}, GET /notifications and PATCH /notifications/{notificationId} | Reminder preferences and history are per subject. Notice updates accept read state. Weekly summaries and celebration gifts use profile/gift preferences. |
| GET /me and PATCH /me/preferences | Versioned display name, default pickup, IANA zone, browser alerts and reminder defaults. |
| POST /assistant/turns | Accepts id, sessionId, target, message and mode (chat, research or draft). Context is reloaded from stored application data. The assistant response includes visible text, provider sources where available, or a preview and draftId. |
| GET/DELETE /assistant/sessions/{sessionId} and POST /assistant/drafts/{draftId}/confirm | Owned conversation reads/deletes. Saving a draft requires confirm:true and a matching target version, and is atomic and retry-safe. |

The standalone Python agent has a different storage and API contract and is outside the workspace deployment.
