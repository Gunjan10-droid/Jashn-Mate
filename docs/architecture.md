# Jashn-Mate architecture

Next.js 16.5.3 keeps the static layout, narrow runtime Suspense boundaries, session-scoped React Query caches and lazy calendar/map widgets. The server exchanges Cognito Google authorization codes with PKCE and state, and keeps session material in encrypted HTTP-only cookies. The same-origin workspace gateway forwards a Cognito access token to API Gateway. Lambda handlers derive ownership from the verified subject. Local demo mode requires an explicit opt-in and development build.

Events, activity, gifts, preferences, celebration plans, reminders, notices and assistant data use the retained Events and Workspace tables. Version checks and transactions protect concurrent changes and confirmed writes. Calendar and planner views share persisted event IDs and a verified festival catalog. DynamoDB streams reconcile event/gift changes. EventBridge Scheduler polls the sparse due index and invokes the notice dispatcher. SES is optional.

Text extraction, OCR, transcription and planning share the configurable Groq/Bedrock adapter. Jobs use private S3 staging and Step Functions. Extraction returns a draft for editable review. The assistant uses owned application records and requires explicit confirmation before it updates an event, festival plan or gift. The standalone Python agent and its optional storage templates are a separate contract and are outside the deployed Node workspace.

~~~mermaid
flowchart LR
  B[Browser] --> W[Next.js session and workspace gateway]
  W --> C[Cognito and Google]
  W --> A[JWT-authorized HTTP API]
  A --> L[Node workspace handlers]
  L --> D[(Events and Workspace tables)]
  L --> X[Private uploads and extraction]
  X --> T[Textract or Transcribe]
  X --> P[Groq or Bedrock]
  L --> P
  L --> G[Amazon Location]
  D --> R[Streams and Scheduler]
  R --> N[In-app notices and optional SES]
~~~

See [API contract](api-contract.md), [deployment guide](development-guide.md) and [AI provider migration](ai-provider-migration.md).
