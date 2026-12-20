# Jashn-Mate development and deployment

## Deployment target

- AWS account `026586941792`, region `ap-south-1`.
- Application stack `jashn-mate-events`. Separate delivery bootstrap stack `jashn-mate-deployment-bootstrap`.
- Repository `aryan24cse109-dev/Jashn-Mate`, deployment branch `main`.
- Local developer profile `festisync`, IAM user `festisync-developer`.

### One-time bootstrap

Run these commands manually as an authorized provisioning operator. Use a separate operator profile with the required bootstrap permissions. The developer profile is intended for application deploys after bootstrap and does not need administrator access. Verify the account returned below before continuing.

```bash
export AWS_REGION=ap-south-1
export BOOTSTRAP_PROFILE=your-authorized-operator-profile
export BOOTSTRAP_STACK=jashn-mate-deployment-bootstrap

aws sts get-caller-identity --profile "$BOOTSTRAP_PROFILE" --region "$AWS_REGION"
aws iam get-open-id-connect-provider \
  --open-id-connect-provider-arn arn:aws:iam::026586941792:oidc-provider/token.actions.githubusercontent.com \
  --profile "$BOOTSTRAP_PROFILE"
```

If the provider exists, leave `ProvisionGitHubOidcProvider=false` and confirm its client IDs include `sts.amazonaws.com`. An authorization failure does not establish that a provider is absent. Use `true` only when the provider is confirmed missing. GitHub must use its standard branch-based subject. The deploy role trusts only `repo:aryan24cse109-dev/Jashn-Mate:ref:refs/heads/main` and audience `sts.amazonaws.com`. Assigning a GitHub Actions environment to the job changes that subject unless OIDC is configured accordingly. Protect `main` and require review for backend, infrastructure, and workflow changes. [GitHub OIDC for AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)

```bash
export CREATE_GITHUB_PROVIDER=false
export APPLICATION_API_ID=''                    # Existing ApiId if the HTTP API already exists
export ALLOWED_BEDROCK_RESOURCE_ARNS='<exact model or profile ARNs, comma-separated>'
export ALLOWED_SES_IDENTITY_ARN=''               # Optional verified SES identity ARN
export ALLOWED_NOTIFICATION_FROM=''              # Optional verified sender address

aws cloudformation deploy \
  --profile "$BOOTSTRAP_PROFILE" --region "$AWS_REGION" \
  --stack-name "$BOOTSTRAP_STACK" --template-file infrastructure/bootstrap.yaml \
  --capabilities CAPABILITY_NAMED_IAM --no-fail-on-empty-changeset \
  --parameter-overrides \
  "ProvisionGitHubOidcProvider=$CREATE_GITHUB_PROVIDER" \
  "ApplicationApiId=$APPLICATION_API_ID" \
  "AllowedBedrockResourceArns=$ALLOWED_BEDROCK_RESOURCE_ARNS" \
  "AllowedSesIdentityArn=$ALLOWED_SES_IDENTITY_ARN" \
  "AllowedNotificationFrom=$ALLOWED_NOTIFICATION_FROM"

aws cloudformation describe-stacks \
  --profile "$BOOTSTRAP_PROFILE" --region "$AWS_REGION" --stack-name "$BOOTSTRAP_STACK" \
  --query 'Stacks[0].Outputs'
```

The bootstrap owns the encrypted, versioned artifact bucket, the runtime permissions boundary, and the two named deployment roles. It attaches `JashnMateApplicationDeployment` to the existing developer and GitHub role. They can write under the application artifact prefix and deploy SAM change sets for this stack using the named CloudFormation execution role. Direct application resource administration, bootstrap updates, and stack deletion require separate operator access. Review the developer's existing group, inline, and managed policies and remove unrelated grants through the provisioning process. The bootstrap additively attaches its policy.

The CloudFormation role manages resources owned by the application template and can pass only the named roles to their designated services. Each application role has the bootstrap boundary. Runtime Bedrock, Transcribe, Textract, Location, CloudWatch Logs, and optional SES access is granted through those bounded roles. Bedrock and SES use the exact operator-approved ARNs. Textract and Transcribe operations that do not accept resource ARNs are restricted by region, with an additional S3 destination restriction for starting transcription jobs.

For a first HTTP API import, API Gateway assigns the ID during deployment. An empty `ApplicationApiId` allows regional API Gateway v2 management while the ID is unknown. After the first successful deploy, re-run the bootstrap update as the operator with the application's `ApiId` output to restrict management to that API. If an API already exists, use its ID from the start. An intentional API replacement requires an operator-reviewed bootstrap update. The deployment roles do not administer the OIDC provider, Cognito, SES identities, bootstrap policies, or IAM users. [CloudFormation service-role access](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/control-access-with-iam.html) · [API Gateway v2 IAM resources](https://docs.aws.amazon.com/service-authorization/latest/reference/list_apigatewayv2.html)

### GitHub repository variables

Set these in **Settings → Secrets and variables → Actions → Variables**. All values are configuration and no static AWS access keys are needed. Keep the deployment workflow disabled until the failed stack is resolved and bootstrap is ready.

| Variable | Required | Source or value |
| --- | --- | --- |
| `AWS_GITHUB_DEPLOY_ROLE_ARN` | Yes | Bootstrap output `GitHubDeployRoleArn` |
| `AWS_CLOUDFORMATION_ROLE_ARN` | Yes | Bootstrap output `CloudFormationExecutionRoleArn` |
| `AWS_DEPLOYMENT_ARTIFACT_BUCKET` | Yes | Bootstrap output `DeploymentArtifactBucketName` |
| `AWS_RUNTIME_BOUNDARY_ARN` | Yes | Bootstrap output `RuntimePermissionsBoundaryArn` |
| `COGNITO_ISSUER` | Yes | Existing user pool issuer, such as `https://cognito-idp.ap-south-1.amazonaws.com/<pool-id>` |
| `COGNITO_APP_CLIENT_ID` | Yes | Existing public app client's ID |
| `FRONTEND_ORIGIN` | Yes | Exact frontend origin with scheme and optional port, without a path or trailing slash |
| `BEDROCK_MODEL_ID` | Yes | Existing Converse-compatible model or inference profile ID |
| `BEDROCK_RESOURCE_ARNS` | Yes | Exact comma-separated approved model/profile ARNs from bootstrap, including cross-region destination model ARNs when required |
| `BEDROCK_REGION` | No | Region serving the configured inference target. Empty uses `ap-south-1`. |
| `COGNITO_USERINFO_ORIGIN` | For SES | Existing HTTPS Cognito managed-login origin used to verify recipient email |
| `NOTIFICATION_FROM` | For SES | Verified sender. Match bootstrap `AllowedNotificationFrom`. |
| `NOTIFICATION_IDENTITY_ARN` | For SES | Verified SES identity ARN. Match bootstrap `AllowedSesIdentityArn`. |
| `NOTIFICATION_SES_REGION` | No | SES identity region. Empty uses `ap-south-1`. |
| `PROVISION_NAVIGATION_MAP_KEY` | No | `true` to let the application manage its restricted map-only key. Defaults to `false`. |

The workflow uses OIDC and runs on manual dispatch from `main` and qualifying pushes to `main`. It validates and builds only the application template. It runs the backend test script when present, otherwise Node's test discovery. There are currently no checked-in backend test files. Runs share one deployment concurrency group and an empty change set is successful. OIDC and CloudFormation credentials are temporary and used only for the application deploy.

Keep the existing Cognito pool and client. Enable authorization-code flow and `openid`, `email`, and `profile` scopes. Allow the client to read the necessary profile attributes. Register the exact frontend `/login/connect` callback and root sign-out URL. Confirm the AWS services and specified Bedrock model or inference profile are available in the chosen regions before deployment. If API Gateway asks for its service-linked role in an uninitialized account, have the operator provision it separately. [Bedrock inference prerequisites](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-prereq.html)

### Local developer deployment

Use the same named stack, artifact prefix and CloudFormation role. Use the `festisync` profile and verify its identity. Put the application parameter names from `infrastructure/template.yaml` in a local JSON object called `application-params.json` outside the repository. Use the values listed above, including `RuntimePermissionsBoundaryArn`. Set optional parameters to their documented defaults to clear previously configured features.

```bash
export PARAMETER_FILE=/absolute/path/to/application-params.json
export AWS_DEPLOYMENT_ARTIFACT_BUCKET=jashn-mate-deploy-artifacts-026586941792-ap-south-1
export AWS_CLOUDFORMATION_ROLE_ARN=arn:aws:iam::026586941792:role/JashnMateCloudFormationRole

aws sts get-caller-identity --profile festisync --region ap-south-1
sam validate --lint --template-file infrastructure/template.yaml --region ap-south-1
sam build --template-file infrastructure/template.yaml
sam deploy --profile festisync --region ap-south-1 \
  --template-file .aws-sam/build/template.yaml --stack-name jashn-mate-events \
  --s3-bucket "$AWS_DEPLOYMENT_ARTIFACT_BUCKET" --s3-prefix jashn-mate-events \
  --role-arn "$AWS_CLOUDFORMATION_ROLE_ARN" --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides "file://$PARAMETER_FILE" --no-fail-on-empty-changeset
```

### Recovering a failed application stack

Inspect the actual deployed stack before deleting anything. Use the provisioning operator for recovery. Save the processed template and the full list of physical IDs. Inventory the retained tables and take backups of any data-bearing resources whose retention is uncertain.

```bash
aws cloudformation describe-stacks --profile "$BOOTSTRAP_PROFILE" --region ap-south-1 --stack-name jashn-mate-events
aws cloudformation describe-stack-events --profile "$BOOTSTRAP_PROFILE" --region ap-south-1 --stack-name jashn-mate-events
aws cloudformation list-stack-resources --profile "$BOOTSTRAP_PROFILE" --region ap-south-1 --stack-name jashn-mate-events
aws cloudformation get-template --profile "$BOOTSTRAP_PROFILE" --region ap-south-1 \
  --stack-name jashn-mate-events --template-stage Processed
```

- **`UPDATE_ROLLBACK_COMPLETE`** can accept an application update in place. For `UPDATE_ROLLBACK_FAILED`, resolve the failing resource and complete the rollback first. If the existing stack still has legacy SAM-generated role names, review the migration change set with the operator. The new role definitions retain the logical IDs where applicable, but new role names can require replacement. The operator's role must be able to retire the old roles during that one-time migration. Check that the tables, buckets, and API have no unintended replacements before execution.
- **`ROLLBACK_COMPLETE`** requires deleting the failed initial stack before reusing its name. Verify that the deployed template actually retains any data-bearing resources and that any non-retained data is safely backed up before authorizing a normal delete. The repository template itself cannot protect resources from an earlier deployed template.
- **`DELETE_FAILED`** allows the operator to retry deletion with `--retain-resources` and the confirmed logical IDs of resources to keep. This flag applies only in `DELETE_FAILED`. Leave retained resources intact. Never empty a data-bearing bucket to make the stack delete succeed. [CloudFormation deletion and retained resources](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/troubleshooting.html#troubleshooting-errors-delete-stack-fails)
- **Before reenabling CI**, import any surviving application tables into `jashn-mate-events` under their original logical IDs, or complete an operator-reviewed restore and verify the data before switching traffic. Use an import-only change set with the actual physical table names, original schemas, and `DeletionPolicy: Retain`. A normal create against an empty stack will create empty tables and will not pick up orphaned data. The current template retains `EventsTable` and `WorkspaceTable`. Cognito is external to the application stack. [Import existing resources](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/resource-import-existing-stack.html)

### Frontend environment

Copy [the example](../frontend/.env.example) to `frontend/.env.local` for local use, or set the values in the frontend hosting environment. Public values are inlined at build time.

| Variable | Source or value |
| --- | --- |
| `NEXT_PUBLIC_API_BASE_URL` | Application stack output `ApiBaseUrl` |
| `NEXT_PUBLIC_COGNITO_DOMAIN` | Existing HTTPS Cognito managed-login origin |
| `NEXT_PUBLIC_COGNITO_CLIENT_ID` | Same public app client ID used in `COGNITO_APP_CLIENT_ID` |
| `NEXT_PUBLIC_LOCATION_REGION` | Application stack output `LocationRegion` |
| `NEXT_PUBLIC_LOCATION_MAP_KEY` | Optional browser map-only, referrer-restricted key. If the stack created it, retrieve it using `NavigationMapKeyName` in the Location console. |
| `NEXT_PUBLIC_LOCAL_WORKSPACE` | `true` only for the demo development workspace. Omit or use `false` for the live app. |

Only public configuration belongs in `NEXT_PUBLIC_*`. Keep AWS credentials, Cognito client secrets, and privileged keys out of the frontend.

## Event API

All routes take a Cognito access token. The verified subject scopes event and extraction data. Success uses `{ "data": ... }` and application errors use `{ "error": { "code": "...", "message": "...", "requestId": "..." } }`. API Gateway can reject a token before the Lambda handler runs.

| Route | Request and response |
| --- | --- |
| `GET /events` | All saved events ordered by start instant |
| `POST /events` | `{event, sourceType, requestId}`. The UUID request ID makes creation safe to retry. |
| `GET /events/{eventId}` | One owned event |
| `PATCH /events/{eventId}` | Current `version` and `event`, `status`, or both |
| `DELETE /events/{eventId}` | Current numeric version in the `If-Match` header |
| `PATCH /events/{eventId}/plan` | `{version, giftRequired, plan}`. Plan contains `attendanceTime`, `activities`, `notes`, and `checklist`. |
| `POST /uploads/presign` | `{sourceType, contentType, size}`. Returns an upload ID, S3 URL, and form fields for a private presigned POST. |
| `POST /events/extract` | `{sourceType: "text", text}` or `{sourceType, uploadId}` after completing S3 upload. Returns a job without waiting for extraction. |
| `GET /events/extract/{jobId}` | Job status and, when successful, structured fields for review |
| `GET /dashboard` | [Dashboard counts and account activity](api-contract.md) |

An event includes name, category, host, relationship, local date and times, time zone, venue, address, description, nullable gift requirement, and source. End time is optional and must be after start time on the same date. The server calculates absolute instants in the event time zone. An ambiguous clock time during a daylight-saving overlap uses its earliest occurrence. Reopen stale records after an HTTP 409.

Upload forms expire after five minutes. JPEG and PNG uploads are limited to 8 MiB. PDF and supported audio uploads are limited to 20 MiB. Step Functions waits between service checks and ends jobs after approximately 30 minutes. S3 lifecycle and DynamoDB TTL remove temporary inputs and results. The stack retains the events table on deletion.

## Manual checks

1. Open `/login/connect` and sign in with Cognito. Create an event manually and check the details, search, filters, and sort order. Edit and complete it, then confirm the dashboard counts and activity update.
2. Open Event Planning, save attendance time, activities, notes, checklist items, and the gift requirement. Reopen the plan to verify persistence.
3. Try each extraction source with an invitation missing some fields. Check the processing state, resolve the missing fields in the confirmation form, and save. Try an unsupported or oversized file.
4. Sign in with a different account and verify it cannot open the first account’s event or extraction-job URLs. Delete the event with its owner and confirm the dashboard refresh.

## Local workspace

1. Set `NEXT_PUBLIC_LOCAL_WORKSPACE=true` in `frontend/.env.local` and run `npm run dev` in `frontend`.
2. Use demo sign-in. Create an event manually, set its gift requirement and travel preferences, then open Calendar, Planner, Gifts and Dashboard. Reload to confirm the records persist for that demo account.
3. Save a festival plan and a gift. Change gift status and check the dashboard and daily gift reminder. Save a route under Navigation and try **Simulate arrival**. In Reminders, choose **Run due reminders (demo)** to deliver schedules already due.
4. With a live account, verify microphone transcription, real geocoding and navigation with consent, reminder delivery, and cross-account ownership. Local routes and notices are labeled demonstrations. Live extraction and email are unavailable in the local workspace.

## Workspace API and infrastructure

All following routes use the existing JWT authorizer. Calendar and planner reuse the Events API for user-created events.

| Resource | Routes |
| --- | --- |
| Calendar and festivals | `GET /calendar`, `GET /festivals?year=YYYY`, `GET /festivals/{festivalId}/plan?year=YYYY`, `PUT /festivals/{festivalId}/plan?year=YYYY` |
| Events | Existing event CRUD and `PATCH /events/{eventId}/plan` with optional travel, budget and attendance fields. |
| Gifts | `GET /gifts`, `POST /gifts`, `PATCH /gifts/{giftId}`, `DELETE /gifts/{giftId}` |
| Navigation | `POST /navigation/geocode`, `POST /navigation/route`, `POST /navigation/arrival` |
| Reminders | `GET /reminders`, `POST /reminders`, `PATCH /reminders/{reminderId}`, `DELETE /reminders/{reminderId}` |
| Notifications | `GET /notifications`, `PATCH /notifications/{notificationId}` |

Deploy updates to the existing `jashn-mate-events` stack. The added retained workspace table stores plans, gifts, reminders, notices and arrival acknowledgements per subject. A sparse due-time index powers the EventBridge Scheduler dispatcher. Streams reconcile event and gift changes and cancel obsolete reminders. One-time and daily schedules are stored as user-owned records and evaluated by the one-minute dispatcher. In-app dispatch uses conditional writes to avoid duplicates. SES retries explicit throttling. If an SES attempt ends without a reliable outcome, delivery stays unconfirmed to avoid a second send.

- Set `ProvisionNavigationMapKey=true` to provision an optional map-only key with an allowed frontend referrer. Retrieve its value through the Location console using the `NavigationMapKeyName` output. Alternatively provide an existing map-only key. Without a key, the UI can display route geometry without street tiles. Select an AWS region and Location provider that supports the required routing area and travel modes. [Amazon Location key restrictions](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-properties-location-apikey-apikeyrestrictions.html)
- Optional SES requires `NotificationFrom`, `NotificationIdentityArn`, `CognitoUserInfoOrigin`, and optionally `NotificationSesRegion`. The Cognito client must expose `email` and `email_verified`. SES must authorize the sending identity and recipients for the account’s sandbox or production access level. The backend only sends to an opted-in user’s verified email.

Festival dates use the [IIRS holiday calendar](https://www.iirs.gov.in/holidaycalender/), [CAG 2026 calendar](https://cag.gov.in/en/pages/single/page-defence-new-delhi-holidaylist), and [Delhi 2027 gazette](https://egazette.gov.in/WriteReadData/2026/278817.pdf#page=4). Movable dates are supplied for 2026 and 2027. Lunar dates outside that coverage and observances that depend on local moon sighting are omitted until verified.

The AI/Santa owner can read `getAssistantRequest()` from `frontend/src/lib/assistant-contract.js` and return `publishAssistantSuggestion(requestId, output)` from the same browser tab. The contract validates account, target, fields and same-day event membership. Suggestions appear on the relevant form for review and only persist after the user saves. The assistant module is still a placeholder; the workspace supplies no simulated suggestions.

## Integrated release setup

The primary application template is infrastructure/template.yaml. The application contract check rejects bootstrap resources before the deployment workflow requests AWS credentials. Preserve existing application logical/physical IDs, review change sets for table and API replacement, and inventory retained tables before recovering a failed stack. Legacy browser festival records are preserved in browser storage but are not automatically imported. The old festival route now opens the canonical planner.

Use Node 22.13+ or the existing Node 24 installation. For offline checks run npm ci then npm test from backend, and npm ci then npm run lint from frontend. The Python development suite runs from backend/agent after installing requirements-dev.txt into an isolated virtual environment. For local frontend practice set NEXT_PUBLIC_LOCAL_WORKSPACE=true in a development server. It is ignored in production.

For a connected run, copy frontend/.env.example to .env.local, configure the API base URL and existing Cognito managed-login domain/client ID, set APP_ORIGIN to the actual frontend origin, and supply a server-only SESSION_SECRET of at least 32 random characters. Deploy the frontend over HTTPS. Configure the existing public Cognito client for Google, authorization-code grant, openid/email/profile, token revocation and refresh-token rotation with a grace period appropriate for concurrent requests. Register APP_ORIGIN/api/session/callback and the origin’s root logout URL. WORKSPACE_API_BASE_URL may override the server-side upstream.

For the active rollout set the repository variable AI_PROVIDER=groq, GROQ_SECRET_ARN to the exact approved secret ARN, and optionally GROQ_MODEL_ID (default openai/gpt-oss-120b). Bootstrap takes AllowedGroqSecretArn. Store the raw key as a server-side secret string. An ARN is configuration and the key value must never be a repository variable. A staging-only process may use GROQ_API_KEY from its local environment. BEDROCK_MODEL_ID, BEDROCK_RESOURCE_ARNS and BEDROCK_REGION are Bedrock settings only. BEDROCK_WEB_GROUNDING requires an approved US profile and boundary permission. The older Bedrock-only examples apply only to Bedrock. Use disabled when running manual flows without a model. See [AI provider configuration and migration](ai-provider-migration.md).

After an approved staging deployment, sign in with two Google users, test protected direct links and logout, create and confirm each media input, check planner/calendar/dashboard updates, set and purchase an event and celebration gift, verify settings and reminder transitions, and exercise an assistant preview and explicit save. Validate real Location routes on an HTTPS device and SES before claiming end-to-end delivery. No browser push is configured; browser alerts require an open dashboard and device permission.

Use the existing developer deployment role and dedicated artifact bucket. The workflow is hard-gated to the configured fork and main branch. If deploying from the team repository, the owner must coordinate the workflow repository gate and bootstrap OIDC subject first. Deploying, changing cloud resources and data migrations require separate authorization.
