# Jashn-Mate production integration report

## Release decision

The Groq multimodal implementation is ready for review. The deployed application still needs the approved change set and signed-in smoke tests. The previous production audit found the following. The correction is ready for review and controlled staging. Textract rejects this account or session with `SubscriptionRequiredException`. A deployed worker also logged that exception for audio, before recording a Transcribe job ID. The worker did not log its stage in the deployed version, so the audio call that threw remains unverified. PDF uses the same Textract integration as the observed image path. No successful production PDF or text extraction was observed.

The audited project is `~/projects/Jashn-Mate` on WSL. Both stacks were `UPDATE_COMPLETE`. The live API is `succm7s060` and Groq `openai/gpt-oss-120b` is configured. The live extraction worker was last modified at 10:15:45 UTC on December 20, before these local changes. Existing Amplify adapter/configuration and prior infrastructure changes were preserved. The production portal was reached at `https://jashn-mate.amplify.app`. The previous audit made no deployment or production writes. The follow-up reused the existing Groq credential in memory for four authorized synthetic requests. It disclosed no key value and submitted no private records.

## Issue matrix and implementation order

The order was to locate the live media failure, correct the lifecycle and isolation, fix deployment review and adjacent defects, then run consolidated verification.

| ID | Severity and module | Root cause and evidence | Resolution or next verification |
| --- | --- | --- | --- |
| 1 | Native adapter restriction · Textract | At 12:38:57 UTC the worker logged `SubscriptionRequiredException` for image. A read-only Textract `ListAdapters` call returned the same exception. Both image and PDF use async document detection. | The prepared production configuration uses Groq Vision and local PDF parsing. Check AWS service eligibility before re-enabling the Textract adapter. |
| 2 | Native adapter restriction · Transcribe | At 12:36:54 UTC the worker logged `SubscriptionRequiredException` for audio before a provider ID was recorded. Read-only Transcribe list succeeded with no jobs. No matching start event was available from the queried CloudTrail history. | The prepared production configuration uses Groq Whisper. Identify the native audio failure before selecting Transcribe again. |
| 3 | High · extraction failure visibility | Two workflow executions were `SUCCEEDED` while the two job rows were `failed`. Neither row had a provider ID. Old logs only captured exception name and source type. | `backend/events/extraction-worker.mjs`, `extraction-jobs.mjs`, and `infrastructure/template.yaml` report a safe coded error, correlate job/stage/provider request ID, and mark Step Functions terminal failures. Conditional saves prevent a failed concurrent callback from masking a successful result. |
| 4 | High · extraction isolation and retry | Step Functions execution names were the client-selected text UUID in a machine-wide namespace. A finished job no longer held text for mismatch detection. | `extraction-api.mjs` scopes new execution names to subject and job, and retains a private text digest for idempotency. Existing execution names stay compatible. Offline tests cover same-owner retry, cross-owner names, and changed payload rejection. |
| 5 | Medium · upload compatibility | Some browsers omit MIME type. M4A MIME was treated as MP4 despite a supported distinct Transcribe format. | `events.service.js`, `InvitationInput.js`, API and worker handle known extension fallbacks and M4A format. Presign fields, exact size, ETag and byte validation remain in force. Browser codec/GPS acceptance still needs device tests. |
| 6 | Medium · polling and document bounds | Document pagination was not explicitly limited if a provider provided a cycling token. Processing polled as often as queuing. | Bounded document pagination and slower active processing polls, while keeping job deadlines, page/text limits, and explicit confirmation. Synthetic multipage and delayed polling tests pass. |
| 7 | High · release workflow | The existing workflow both used a version-dependent SAM JSON parameter file argument and executed on main pushes without review. | `.github/workflows/deploy-backend.yml` is manual and preview-only. It packages with SAM and uses native CloudFormation parameters JSON, checks the packaged application template, and produces an unexecuted change set. The fork/main OIDC trust is unchanged. Bootstrap assigns execution to the developer approval policy rather than GitHub OIDC. |
| 8 | High · festival and digest runtime permissions | Existing DynamoDB transactions and weekly summaries need a workspace condition check and a subject-scoped event query. The pending local infrastructure correction includes just those grants. | Preserved the role-only changes in `infrastructure/template.yaml` and split deployment policies in `bootstrap.yaml`. Read-only simulation of all four corresponding permissions on the current live runtime roles returned allowed. Verify the workflows with real records only during an approved staging smoke. |
| 9 | Medium · notifications | SES is sandboxed. Previously a deterministic SES rejection was displayed as unconfirmed, and accepted mail was displayed as sent without the distinction. | `dispatch.mjs` records explicit rejection. `Notifications.js` differentiates queued, accepted, rejected and unconfirmed. In-app notices remain independent. Approved SES smoke requires verified recipients. |
| 10 | Medium · navigation browser credentials | Existing key has production referrer restrictions but allows additional Places and Routes actions. Those operations use the authorized Lambda path in this app. | Keep `ProvisionNavigationMapKey=false`. Operator narrows the intended browser key to a Maps-only policy supported by Location and tests style, tiles, glyphs and sprites. Actual positioning/rerouting/arrival remains a live device test. |
| 11 | Medium · dashboard/cache | Workspace mutations could invalidate dashboard twice. Focus did not refresh a stale dashboard after asynchronous reminder reconciliation. | `useWorkspace.js` deduplicates dashboard invalidation and `useDashboard.js` allows stale refresh on focus. Offline tests cover calendar synchronization and account-scoped aggregates. |
| 12 | Medium · API diagnostics | Workspace gateway discarded upstream request IDs. | Preserve the diagnostic ID on the same-origin response in `app/api/workspace/[...path]/route.js`. No request bodies, OAuth tokens, presigns or invitation text go into the new diagnostics. |
| 13 | Medium · legacy Python verification | The Python test used a date that rolled into the past on December 20 in the configured zone. | Use a future relative invitation in the test. Final Python suite passes. The standalone agent is not a deployed SAM workspace component. |
| 14 | External/optional · Cognito rotation and Bedrock | Cognito public client allows Google, code grant, correct callbacks/logout and revocation, but has no configured rotation setting in the inspected metadata. Bedrock access restriction remains open. | Retain Groq. Review refresh-token rotation with the owner and test concurrent refresh/revocation between two approved staging accounts. [Provider migration](ai-provider-migration.md) documents eventual Bedrock approval and rollback. |

The matrix tracks 14 findings. Nine received local corrections, one was confirmed already permitted on live roles, and four need an external decision or approved verification. SES sandbox delivery remains limited to eligible recipients.

## Live evidence and coverage

- API Gateway reported JWT on all 34 routes, including presign, start, and job status. Anonymous direct `GET /events` returned HTTP 401. In the browser, the signed-out production event creation URL redirected to Google sign-in and preserved the return path. No signed-in browser test was performed.
- API Gateway and S3 CORS include the exact production origin. Upload POST and configured headers were inspected. S3 public access is blocked. Workflow execution evidence locates the observed failures after API submission rather than before the worker.
- The workspace table is active with `DueIndex`, all three tables have TTL on `expiresAt`, and the event/workspace streams are enabled. The minute-based Scheduler is enabled. SES sending is enabled in sandbox. Groq secret metadata presents `AWSCURRENT` without a custom KMS key. The original production audit read metadata only. The follow-up retrieved the credential in memory and validated the exact ARN with read-only IAM simulation for both Lambda roles.
- Core Node tests verify owner-scoped event CRUD, validation, overlap, calendar, gift creation/purchase, reminder reconciliation, dashboard aggregation, navigation validation, settings, AI provider switching and confirmed save. Signed-in Google login/refresh/logout, actual deployed extraction steps, GPS and device support, email delivery, and cross-feature browser behavior require the approved smoke checklist.
- Live cloud state after any future change set, organizational policies, quotas, propagation, and AWS-managed transform simulation limits still require operational verification. No authorization was inferred from a successful template lint.

## Live Groq capability checks

The authenticated model catalog returned HTTP 200 and listed `qwen/qwen3.8-27b`, `whisper-large-v3-turbo` and `openai/gpt-oss-120b`. The default Python transport returned HTTP 403 from the edge. An explicit application user agent and JSON Accept header resolved it. The adapter sends those headers.

| Synthetic capability | Model | Result |
| --- | --- | --- |
| OCR from PNG containing DINNER | `qwen/qwen3.8-27b` | HTTP 200, correct visible word |
| English WAV from local speech synthesis | `whisper-large-v3-turbo` | HTTP 200, expected venue word |
| Strict JSON text extraction | `openai/gpt-oss-120b` | HTTP 200, expected event name and date |
| Public NASA browser search | `openai/gpt-oss-120b` | HTTP 200, answer, provider metadata and inline references |

Responses showed a 100 request-per-day limit, and the chat models reported an 8,000 token-per-minute limit. The audio hourly budget and actual organization limits are available in Groq Console. English audio inference was live. Hindi and mixed-language transcript handling, PDF parsing and scanning, and event confirmation were tested offline. The live calls exercised Groq directly. Signed-in deployment testing remains pending. [Groq rate limits](https://console.groq.com/docs/rate-limits)

## Verification

| Check | Result |
| --- | --- |
| Node backend tests | 22 passed, 0 failed. Covered direct and native dispatch, text, image, selectable and scanned PDFs, WAV and WebM transport, Hindi and mixed transcript handling, guarded confirmation, cancellation and late-result disposal, ownership, invalid output, 429, timeout, and retry deduplication. Existing planner, gift, reminder, navigation, dashboard, calendar, assistant and settings tests passed. |
| Relevant Python agent tests | 52 passed, 0 failed. One existing Starlette test-client deprecation warning. |
| Frontend lint and production build | ESLint and Next.js 16.5.3 passed. Dynamic event, planner and navigation routes kept partial prerendering. |
| SAM lint and package | Application and bootstrap SAM lint passed. SAM 1.175.0 built the arm64 Lambda target with Node 22.24.0. Both application template contract checks passed. The packaged worker loaded PDFium WASM, parsed selectable text, and rendered a scanned page under Node 22. |
| GitHub workflow configuration | Parameter defaults, invalid-provider rejection, and required-secret detection passed locally. The existing review-only workflow was not dispatched. |
| Runtime IAM | Read-only AWS IAM simulation returned allowed for the exact Groq secret ARN on both live runtime roles and their permissions boundary. Deployed invocation after review remains pending. |
| MediaRecorder container | Local headless Chromium using synthetic microphone data produced a 4,272-byte WebM recording with the EBML signature and an Opus track. Safari/Firefox device behavior and signed-in browser submission still need smoke testing. |

The next live test requires deployment approval and authorized synthetic usage. Use isolated accounts and cover text, images, both PDF paths, browser recording, and uploaded audio. Follow the [final deployment runbook](final-deployment-runbook.md).
