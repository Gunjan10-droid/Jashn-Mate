# In-place AWS recovery for Jashn-Mate

These commands are for an authorized operator. This audit did not execute a change set, update either stack, or make any live resource changes. Coordinate a deployment freeze until the manual recovery completes. The inspected `festisync` session resolved to the account root principal. Use an approved bootstrap operator for IAM changes and a named, scoped deploy principal for the application where available. Verify the account and principal before proceeding.

## 1. Preflight and update bootstrap

Run from the repository root. The source and packaged templates use the existing logical IDs and the same artifacts bucket. Use existing parameter values, including the Groq secret ARN, Cognito, and OIDC ownership. The API ID must be blank until AWS assigns an ID to the failed API. If the stack already has a successfully provisioned API, use its actual ID and investigate any mismatch before continuing.

~~~bash
set -euo pipefail
export AWS_PROFILE=festisync AWS_REGION=ap-south-1 AWS_PAGER=
BOOT=jashn-mate-bootstrap
APP=jashn-mate-events
ROLE=arn:aws:iam::026586941792:role/JashnMateCloudFormationRole
WORK=$(mktemp -d)
aws sts get-caller-identity
test "$(aws sts get-caller-identity --query Account --output text)" = 026586941792
aws cloudformation describe-stacks --stack-name "$BOOT" \
  --query 'Stacks[0].{Status:StackStatus,ApiId:Parameters[?ParameterKey==`ApplicationApiId`]|[0].ParameterValue}'
aws cloudformation describe-stacks --stack-name "$APP" \
  --query 'Stacks[0].{Status:StackStatus,Reason:StackStatusReason,Role:RoleARN}'
aws cloudformation describe-stack-resource --stack-name "$APP" --logical-resource-id EventApi \
  --query 'StackResourceDetail.{Id:PhysicalResourceId,Status:ResourceStatus}'
aws cloudformation list-stack-resources --stack-name "$APP" > "$WORK/app-resources-before.json"

aws cloudformation describe-stacks --stack-name "$BOOT" \
  --query 'Stacks[0].Parameters[].{ParameterKey:ParameterKey,UsePreviousValue:`true`}' \
  --output json > "$WORK/bootstrap-previous.json"
BOOT_CS="bootstrap-in-place-$(date -u +%Y%m%d%H%M%S)"
aws cloudformation create-change-set --stack-name "$BOOT" --change-set-name "$BOOT_CS" \
  --change-set-type UPDATE --template-body file://infrastructure/bootstrap.yaml \
  --parameters "file://$WORK/bootstrap-previous.json" --capabilities CAPABILITY_NAMED_IAM
aws cloudformation wait change-set-create-complete --stack-name "$BOOT" --change-set-name "$BOOT_CS"
aws cloudformation describe-change-set --stack-name "$BOOT" --change-set-name "$BOOT_CS" \
  --query 'Changes[].ResourceChange.[Action,LogicalResourceId,ResourceType,Replacement]' --output table
~~~

Expect up to six new customer-managed policies on a stack that predates this refactor, plus in-place policy or attachment changes. The execution role, OIDC role and provider identities should remain the same. Stop if any existing resource would be removed or replaced. After approving the preview, run:

~~~bash
aws cloudformation execute-change-set --stack-name "$BOOT" --change-set-name "$BOOT_CS"
aws cloudformation wait stack-update-complete --stack-name "$BOOT"
aws iam list-attached-role-policies --role-name JashnMateCloudFormationRole
aws iam simulate-principal-policy --policy-source-arn "$ROLE" --action-names apigateway:PUT \
  --resource-arns arn:aws:apigateway:ap-south-1::/apis \
  --query 'EvaluationResults[0].EvalDecision' --output text
~~~

Continue only after the simulation returns `allowed` while the API ID is blank. The profile running the simulation needs IAM read/simulation permissions. Wait for IAM propagation if attachments are present and the first simulation is stale.

## 2. Retry the existing application with rollback disabled

The audited application status was `UPDATE_FAILED` and `EventApi` had no physical ID. AWS supports an in-place update change set in this state when successfully provisioned resources were preserved. Stop if the application is now in another state and reassess instead of invoking rollback or deletion. Use the existing application's parameters and check that Groq remains active. The parameter file contains references and configuration. Keep it local and never store secret contents in it.

~~~bash
test "$(aws cloudformation describe-stacks --stack-name "$APP" \
  --query 'Stacks[0].StackStatus' --output text)" = UPDATE_FAILED
BUCKET=$(aws cloudformation describe-stacks --stack-name "$BOOT" \
  --query 'Stacks[0].Outputs[?OutputKey==`DeploymentArtifactBucketName`]|[0].OutputValue' --output text)
aws cloudformation describe-stacks --stack-name "$APP" \
  --query 'Stacks[0].Parameters[]' --output json > "$WORK/app-previous.json"
python3 - "$WORK/app-previous.json" "$WORK/app-parameters.json" <<'PY'
import json, sys
with open(sys.argv[1]) as source:
    params = {p["ParameterKey"]: p["ParameterValue"] for p in json.load(source)}
assert not any(value == "****" for value in params.values()), "Masked parameter requires operator review"
assert params["AiProvider"] == "groq"
assert params["GroqModelId"] == "openai/gpt-oss-120b"
assert params["ProvisionNavigationMapKey"] == params["BedrockWebGrounding"] == "false"
with open(sys.argv[2], "w") as target:
    json.dump([{"ParameterKey": key, "ParameterValue": value} for key, value in params.items()], target)
PY
node infrastructure/checks/application-template.mjs
sam build --cached --template-file infrastructure/template.yaml
sam package --template-file .aws-sam/build/template.yaml \
  --output-template-file "$WORK/app-packaged.yaml" --region "$AWS_REGION" --profile "$AWS_PROFILE" \
  --s3-bucket "$BUCKET" --s3-prefix "$APP"
APP_CS="samcli-deploy-recover-$(date -u +%Y%m%d%H%M%S)"
aws cloudformation create-change-set --stack-name "$APP" --change-set-type UPDATE \
  --change-set-name "$APP_CS" --template-body "file://$WORK/app-packaged.yaml" \
  --role-arn "$ROLE" --capabilities CAPABILITY_NAMED_IAM --parameters "file://$WORK/app-parameters.json"
aws cloudformation wait change-set-create-complete --stack-name "$APP" --change-set-name "$APP_CS"
aws cloudformation describe-change-set --stack-name "$APP" --change-set-name "$APP_CS" \
  --query 'Changes[].ResourceChange.[Action,LogicalResourceId,ResourceType,Replacement]' --output table
~~~

Review the update change set before approving execution. A new `EventApi`, its stage, and Lambda invoke permissions are expected when the API has no physical ID. Stop if the preview removes or replaces an existing table, bucket, function, workflow, role, or other successfully provisioned resource. The failed API may leave partial API Gateway state that CloudFormation does not expose as a physical ID. Investigate any suspected orphan separately without deleting it.

~~~bash
aws cloudformation execute-change-set --stack-name "$APP" --change-set-name "$APP_CS" --disable-rollback
aws cloudformation wait stack-update-complete --stack-name "$APP"
aws cloudformation describe-stacks --stack-name "$APP" \
  --query 'Stacks[0].{Status:StackStatus,Outputs:Outputs}'
aws cloudformation describe-stack-events --stack-name "$APP" --max-items 30 \
  --query 'StackEvents[?contains(ResourceStatus,`FAILED`)].[Timestamp,LogicalResourceId,ResourceStatusReason]' \
  --output table
aws cloudformation list-stack-resources --stack-name "$APP" > "$WORK/app-resources-after.json"
~~~

## 3. Pin the API and check live behavior

Once `ApiId` is available, narrow the bootstrap permission to it. Repeat the bootstrap preview/update above, generating its parameters with this override before creating a fresh change set. Keep every other value, particularly `ProvisionGitHubOidcProvider`.

~~~bash
API_ID=$(aws cloudformation describe-stacks --stack-name "$APP" \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiId`]|[0].OutputValue' --output text)
[[ "$API_ID" =~ ^[a-z0-9]+$ && "$API_ID" != None ]]
python3 - "$WORK/bootstrap-previous.json" "$API_ID" <<'PY'
import json, sys
path, api_id = sys.argv[1:]
with open(path) as source:
    params = json.load(source)
params = [p for p in params if p["ParameterKey"] != "ApplicationApiId"]
params.append({"ParameterKey": "ApplicationApiId", "ParameterValue": api_id})
with open(path, "w") as target:
    json.dump(params, target)
PY
~~~

Confirm the existing stack resources retained their physical IDs. In staging, smoke-test an authenticated API request, extraction job creation and workflow progression, a scheduled reminder and a weekly summary. Confirm access to the exact Groq secret, the intended KMS key if applicable, and the expected SES identity/recipient configuration. Only resume GitHub deployments after reviewing the fork and branch OIDC trust and the resulting deployment variables.

### Permission scope and audit notes

| Surface | Scope and lifecycle |
| --- | --- |
| HTTP API and SAM-generated stage | Documented POST/PUT import and exact regional collection; API and stage update, read and cleanup; encoded and decoded tag paths. After commissioning, collection writes are off and resource writes are pinned to the recorded API ID and descendants. |
| Lambda, invoke permissions and mappings | Application functions only. Mapping mutations are tied to the reconciliation function and tag mutations to the two stack-tagged mappings. Regional mapping inventory and account/region mapping tag reads are read-only. No VPC, layer, container, or customer KMS permissions are included for the present application. |
| DynamoDB and S3 | Lifecycle allowed on application name prefixes only. Retained event/workspace tables cannot be deleted by the execution role. The execution role reads only the application's deployment artifact prefix. Invitations bucket config/tag permissions are distinct from runtime object access. |
| Step Functions and Scheduler | Existing generated `ExtractionWorkflow-*` identity preserved, alongside the older stack-prefixed shape. Runtime StartExecution uses the deployed state machine reference plus the boundary. Scheduler permissions use the existing exact schedule name and service-specific PassRole. |
| IAM and optional services | Current roles stay on the application IAM path with the exact boundary and constrained service passes. Exact legacy root-path names permit lookup and cleanup only, including detaching the approved basic Lambda log policy. Optional Maps remains off, and existing Cognito, Groq, SES, Bedrock and OIDC inputs are preserved. |
| External constraints | IAM simulation cannot establish provider context, service control policies or resource control policies in every case, resource policies, quota availability, or IAM propagation. Verify these on the next approved stack operation. No runtime execution or service invocation was performed as part of validation. |

[AWS failed-stack recovery](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/stack-failure-options.html) · [API Gateway V2 IAM reference](https://docs.aws.amazon.com/service-authorization/latest/reference/list_apigatewayv2.html) · [IAM policy size limits](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_iam-quotas.html)
