# Final deployment runbook

Use an authorized operator after release review. The audited `festisync` profile resolved to the account root. Use approved scoped credentials for actual deployment. Keep production changes and billable tests paused until explicitly approved. [Production integration report](production-integration-report.md)

## Verify and review Git

~~~bash
cd ~/projects/Jashn-Mate
git branch --show-current
git status --short
git -c core.whitespace=cr-at-eol diff --check
git diff --stat
git diff -- infrastructure/bootstrap.yaml infrastructure/template.yaml .github/workflows/deploy-backend.yml
(cd backend && npm test)
(cd frontend && npm run lint)
sam validate --lint --template-file infrastructure/bootstrap.yaml --region ap-south-1
sam validate --lint --template-file infrastructure/template.yaml --region ap-south-1
~~~

Review the Amplify adapter manifest, lockfile and `frontend/amplify.jsonc` separately. Those changes were already in the worktree. Include only approved changes in the commit. For the integration changes:

~~~bash
git add -- .github/workflows/deploy-backend.yml backend/agent/tests/test_api.py \
  backend/events/extraction-api.mjs backend/events/extraction-jobs.mjs backend/events/extraction-worker.mjs \
  backend/events/media-extraction.mjs backend/events/pdf-invitation.mjs backend/shared/ai.mjs \
  backend/package.json backend/package-lock.json backend/ai.env.example backend/tests/fixtures/media-fixtures.mjs \
  backend/reminders/dispatch.mjs backend/test/application.test.mjs \
  frontend/src/app/api/workspace/'[...path]'/route.js frontend/src/components/events/InvitationInput.js \
  frontend/src/components/reminders/Notifications.js frontend/src/hooks/useDashboard.js \
  frontend/src/hooks/useWorkspace.js frontend/src/services/events.service.js \
  infrastructure/checks/application-template.mjs infrastructure/template.yaml \
  docs/production-integration-report.md docs/final-deployment-runbook.md docs/ai-provider-migration.md
git diff --cached --check
git diff --cached --stat
git commit -m "Harden production extraction and gate infrastructure deployment"
git push origin main
~~~

If reviewed and required, stage `infrastructure/bootstrap.yaml` and its [recovery notes](aws-in-place-recovery.md) with the infrastructure change. Review the underlying update separately from application deployment. A push no longer initiates AWS deployment in the corrected workflow. For the team PR, supply the verified upstream repo and inspect the resulting PR before requesting review:

~~~bash
TEAM_REPO='<verified-owner>/<verified-team-repository>'
gh pr create --repo "$TEAM_REPO" --base main --head aryan24cse109-dev:main \
  --draft --title "Integrate Jashn-Mate production hardening" \
  --body "See docs/production-integration-report.md and docs/final-deployment-runbook.md for evidence and release gates."
~~~

## AWS bootstrap and application review

~~~bash
export AWS_PROFILE=festisync AWS_REGION=ap-south-1 AWS_PAGER=
BOOT=jashn-mate-bootstrap
APP=jashn-mate-events
aws sts get-caller-identity
aws cloudformation describe-stacks --stack-name "$BOOT" --query 'Stacks[0].StackStatus'
aws cloudformation describe-stacks --stack-name "$APP" --query 'Stacks[0].{Status:StackStatus,Role:RoleARN}'
aws cloudformation list-stack-resources --stack-name "$APP" > /tmp/jashn-mate-before.json
~~~

Both audited stacks were `UPDATE_COMPLETE`. If the bootstrap needs the pending managed-policy update, use the [bootstrap preview and parameter preservation commands](aws-in-place-recovery.md#1-preflight-and-update-bootstrap). Keep the deployed API ID `succm7s060`, OIDC ownership, execution role and bucket. Stop on any removal or replacement of existing resources. Review DynamoDB point-in-time recovery and retained table identities with the operator. Never substitute the bootstrap template for the application template.

Check repository variables against the live application and bootstrap outputs. Required values are `AWS_GITHUB_DEPLOY_ROLE_ARN`, `AWS_CLOUDFORMATION_ROLE_ARN`, `AWS_DEPLOYMENT_ARTIFACT_BUCKET`, `AWS_RUNTIME_BOUNDARY_ARN`, `COGNITO_ISSUER`, `COGNITO_APP_CLIENT_ID`, and `FRONTEND_ORIGIN=https://jashn-mate.amplify.app`. Set `AI_PROVIDER=groq`, `GROQ_MODEL_ID=openai/gpt-oss-120b`, and `GROQ_SECRET_ARN` to the exact approved ARN. Keep `PROVISION_NAVIGATION_MAP_KEY=false` and `BEDROCK_WEB_GROUNDING=false`. Preserve existing SES user-info origin, sender, identity ARN and region. Bedrock-only values are optional for Groq. Store no credential values in repository variables. The OIDC subject stays restricted to the fork and main branch.

### Multimodal provider configuration

Configure the following repository variables under **Settings → Secrets and variables → Actions → Variables**. The manual workflow passes the corresponding SAM parameters to the reviewed change set. The worker and assistant receive environment variables with the repository names. Backend deployment applies these settings. The frontend uses its existing connection settings.

| Variable | Production value or source | SAM parameter | Sensitive | Reuse |
| --- | --- | --- | --- | --- |
| `AI_PROVIDER` | `groq` | `AiProvider` | No | Existing, assistant only |
| `GROQ_MODEL_ID` | `openai/gpt-oss-120b` | `GroqModelId` | No | Existing, assistant only |
| `GROQ_SECRET_ARN` | `arn:aws:secretsmanager:ap-south-1:026586941792:secret:jashn-mate/groq-api-key-zjyC65` | `GroqSecretArn` | ARN only | Existing, must match bootstrap |
| `EVENT_EXTRACTION_PROVIDER` | `groq` | `EventExtractionProvider` | No | New, defaults to Groq |
| `EVENT_EXTRACTION_MODEL_ID` | `openai/gpt-oss-120b`, or leave empty for that default | `EventExtractionModelId` | No | New optional override |
| `IMAGE_EXTRACTION_PROVIDER` | `groq` | `ImageExtractionProvider` | No | New, defaults to Groq |
| `GROQ_VISION_MODEL_ID` | `qwen/qwen3.8-27b` | `GroqVisionModelId` | No | New, defaults to this model |
| `AUDIO_TRANSCRIPTION_PROVIDER` | `groq` | `AudioTranscriptionProvider` | No | New, defaults to Groq |
| `GROQ_TRANSCRIPTION_MODEL_ID` | `whisper-large-v3-turbo` | `GroqTranscriptionModelId` | No | New, defaults to this model |
| `PDF_EXTRACTION_PROVIDER` | `pdf-parser-groq-vision` | `PdfExtractionProvider` | No | New, defaults to the local PDF path |
| `BEDROCK_MODEL_ID` | Leave empty for Groq | `BedrockModelId` | No | Existing, optional |
| `BEDROCK_REGION` | Leave empty for the stack region | `BedrockRegion` | No | Existing, optional |
| `BEDROCK_RESOURCE_ARNS` | Leave empty for Groq | `BedrockResourceArns` | No | Existing, optional |
| `BEDROCK_WEB_GROUNDING` | `false` | `BedrockWebGrounding` | No | Existing |
| `PROVISION_NAVIGATION_MAP_KEY` | `false` | `ProvisionNavigationMapKey` | No | Existing |

The existing Secrets Manager credential passed live Groq capability checks. It can stay in its current JSON format with one Groq key value. Raw key secret strings are supported as well. `GROQ_API_KEY` is sensitive and only available as a local backend-process override. There is no new vendor key and no Groq variable in Amplify. Existing Worker and Assistant roles passed IAM simulation on the exact secret ARN, including their current boundary. The multimodal updates require no bootstrap change. The pending review-only approval policy change remains a separate release prerequisite if absent.

In Amplify preserve `APP_ORIGIN`, `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_COGNITO_DOMAIN`, `NEXT_PUBLIC_COGNITO_CLIENT_ID`, `NEXT_PUBLIC_LOCAL_WORKSPACE`, `NEXT_PUBLIC_LOCATION_REGION`, the existing optional `NEXT_PUBLIC_LOCATION_MAP_KEY` and `WORKSPACE_API_BASE_URL`, and server-only `SESSION_SECRET`. Keep the current sources and values in the [Amplify section](#amplify-frontend). Deploy backend first. Deploy frontend to make the new cancellation control available.

### Preview and approve the application update

The workflow validates, builds SAM, packages artifacts and creates the update change set. It never executes it. The corrected bootstrap additionally withholds ExecuteChangeSet from GitHub OIDC and moves it to JashnMateApplicationChangeSetApproval for the approved developer. Review and apply the bootstrap first if that policy is absent. The AWS CLI receives a correctly structured CloudFormation parameter file. Use the exact change-set name reported in the run:

~~~bash
gh workflow run deploy-backend.yml --repo aryan24cse109-dev/Jashn-Mate --ref main
gh run list --repo aryan24cse109-dev/Jashn-Mate --workflow deploy-backend.yml --limit 3
CS='<reviewed-samcli-deploy-change-set-name>'
aws cloudformation describe-change-set --stack-name "$APP" --change-set-name "$CS" \
  --query 'Changes[].ResourceChange.[Action,LogicalResourceId,ResourceType,Replacement]' --output table
~~~

Review the actual diff with the owner. Confirm no table, API, bucket, function, execution role or state machine replacement. After separate execution approval:

~~~bash
aws cloudformation execute-change-set --stack-name "$APP" --change-set-name "$CS" --disable-rollback
aws cloudformation wait stack-update-complete --stack-name "$APP"
aws cloudformation list-stack-resources --stack-name "$APP" > /tmp/jashn-mate-after.json
aws cloudformation describe-stacks --stack-name "$APP" \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiBaseUrl` || OutputKey==`ApiId`]'
~~~

If a change set ends in failure, inspect `describe-stack-events` and use the documented [in-place recovery procedure](aws-in-place-recovery.md). Keep successfully provisioned resources and issue a new reviewed update after fixing the cause. Do not delete, recreate, or manually roll back the data stack. If a no-change preview occurs, do not execute an old change set.

## Amplify frontend

Confirm the existing Amplify Gen 3 app and production environment. Use the approved existing `frontend/amplify.jsonc`. Do not initialize a new app.

~~~bash
aws amplifygen3 env list --app jashn-mate --profile festisync --region ap-south-1
aws amplifygen3 var set APP_ORIGIN https://jashn-mate.amplify.app --app jashn-mate --env production
aws amplifygen3 var set NEXT_PUBLIC_API_BASE_URL https://succm7s060.execute-api.ap-south-1.amazonaws.com --app jashn-mate --env production
aws amplifygen3 var set NEXT_PUBLIC_LOCAL_WORKSPACE false --app jashn-mate --env production
aws amplifygen3 var set NEXT_PUBLIC_LOCATION_REGION ap-south-1 --app jashn-mate --env production
~~~

Preserve the existing managed-login `NEXT_PUBLIC_COGNITO_DOMAIN` and public `NEXT_PUBLIC_COGNITO_CLIENT_ID`. Use the same existing pool/client registered for `https://jashn-mate.amplify.app/api/session/callback` and root logout. Preserve server-only `SESSION_SECRET`. Only if missing or a rotation has been approved, run `aws amplifygen3 var set SESSION_SECRET --secret --app jashn-mate --env production` and enter the value in the hidden prompt. Changing it invalidates prior sessions. Never use a `NEXT_PUBLIC_` prefix for it, include it in `amplify.jsonc`, or copy it to output artifacts.

Preserve `NEXT_PUBLIC_LOCATION_MAP_KEY` only for the intended browser key. Review the key's action/resource scope and retain the exact production referrers. Remove Places and Routes access from the browser key with separate operator approval and a render smoke test. Leave `WORKSPACE_API_BASE_URL` unset unless an approved upstream override is required. Once backend verification passes, separately approve the Amplify redeployment:

~~~bash
(cd frontend && aws amplifygen3 deploy --app jashn-mate --env production --profile festisync --region ap-south-1)
~~~

## Approved live verification

1. Obtain approval for synthetic production writes and Groq usage. Sign in with two isolated accounts. Check deep links, refresh, logout and denial of other-account events, jobs, plans and drafts.
2. Submit the same synthetic invitation as text, a clear JPG or PNG, a selectable multipage PDF, and a scanned PDF. Include an explicit year, start and end times, venue and organizer. Verify that omitted fields stay blank, that only scanned pages use vision, and that the draft remains editable. The native Textract and Transcribe jobs should remain idle in this configuration.
3. Record a short browser invitation and upload a WAV or M4A. Check English, Hindi and mixed speech. Confirm preview, transcription, progress and cleanup. Cancel a queued or processing job and confirm it creates no event. Test the planner's voice notes and apply the resulting transcript explicitly.
4. Confirm one extracted event, then verify dashboard and calendar refresh, event details, text and voice planning, assistant event context, gift eligibility, navigation address, reminder scheduling and persisted settings. Confirm assistant-generated event and gift drafts explicitly and retry confirmation once to check idempotency.
5. Run a public Groq research query with source evidence. Verify safe media validation with a corrupted synthetic file. Check request IDs and redacted worker stages without collecting invitation data.
6. Verify Maps and GPS from an HTTPS device, a controlled gift reminder, weekly summary, purchase cancellation and notifications. Use a verified SES sandbox recipient. Compare stack resource identities, error rate and queue age before opening the release gate.

AWS native service entitlement is a prerequisite only when intentionally selecting the native alternatives. See [provider migration](ai-provider-migration.md).

[Amplify Gen 3 deploy](https://docs.aws.amazon.com/cli/latest/reference/amplifygen3/deploy.html) · [Amplify environment variables](https://docs.aws.amazon.com/amplify/latest/userguide/environment-variables.html)
