# FestiSync AWS Infrastructure

FestiSync is a winter/festive-season event-planning agent: one person (a host or attendee) gets one moment back (a Diwali party, a winter birthday, a family get-together) by chatting with an agent that turns invitations and plans into a working calendar, budget, guest list and reminder flow.

Every AWS integration is optional and fail-open unless `AGENT_COGNITO_REQUIRED=true` is explicitly set. With no AWS credentials or resources the agent still runs with the deterministic offline planner and local JSON/in-memory store. The AWS services below are wired in layers so the demo can run locally and the same code can be deployed serverlessly or on containers.

## AWS service coverage (Winter Hackathon "Build with AWS" list)

| AWS service / tool | Role in FestiSync | Where implemented | Deploy template |
| --- | --- | --- | --- |
| **AWS Lambda** | Agent API runtime (`handler.handler`) and operations worker (`ops_worker.lambda_handler`) | `backend/agent/handler.py`, `infrastructure/ops_worker.py` | `template.yaml`, `ecs-fargate.yaml`, `compute-alternatives.yaml` |
| **Amazon API Gateway** | HTTP API entry point for all `/agent/*` routes | `template.yaml` (`ApiRoot`, `ApiProxy`) | `template.yaml` |
| **Amazon DynamoDB** | Default serverless agent state store (`AGENT_STORE_BACKEND=dynamodb`) | `festi_agent/dynamo_store.py` | `template.yaml` |
| **Amazon S3** | Artifact/export/report storage and presigned downloads; ops worker calendar export | `festi_agent/aws_services.py` (`S3ArtifactStore`), `/agent/aws/s3/*` | `template.yaml` |
| **Amazon SES** | Invitation, digest and reminder email delivery | `festi_agent/aws_services.py`, `infrastructure/ops_worker.py` | `template.yaml` |
| **Amazon Bedrock** | Optional LLM provider and vision model | `festi_agent/llm.py`, `festi_agent/extract.py` | `template.yaml` |
| **Amazon Bedrock AgentCore** | Optional runtime/gateway invocation, memory recall/save, observability-friendly logs | `festi_agent/aws_services.py` (`AgentCoreAdapter`), `festi_agent/core.py` | `template.yaml` |
| **Amazon SageMaker AI** | Optional real-time endpoint inference (`/agent/aws/sagemaker/predict`, `SageMakerAdapter`) | `festi_agent/aws_services.py` | `template.yaml` |
| **Amazon Cognito** | Optional JWT authentication for `/agent/*` using user-pool JWKS | `festi_agent/cognito.py`, `app.py` middleware | set Cognito parameters on `template.yaml` |
| **Amazon RDS** | Optional Aurora PostgreSQL Serverless v2 state store through the RDS Data API | `festi_agent/rds_store.py`, `AGENT_STORE_BACKEND=rds` | `rds.yaml` |
| **Amazon ECS Fargate** | Optional container deployment of the FastAPI agent | `backend/agent/Dockerfile` | `ecs-fargate.yaml` |
| **Amazon EC2** | Optional single-instance Docker deployment | Docker image + user data | `compute-alternatives.yaml` |
| **Amazon Lightsail** | Optional low-cost single-instance Docker deployment | Docker image + user data | `compute-alternatives.yaml` |
| **AWS Amplify** | Optional hosting for the Next.js frontend in `frontend/` | frontend app (no frontend code changed by backend work) | `amplify.yaml` |
| **Amazon CloudWatch** | Structured JSON logs from API/worker/Lambda for observability | `festi_agent/aws_services.py`, `infrastructure/ops_worker.py`, CloudWatch log group in ECS template | `template.yaml` / `ecs-fargate.yaml` |
| **AWS SAM CLI** | Build/deploy the main serverless stack | `template.yaml` | local CLI / CI |
| **LocalStack / Finch (optional)** | Local emulation/container tooling for demos without cloud credentials | standard AWS SDK endpoints/config | deploy same templates locally |

Other open-source hackathon options (Strands Agents, PartyRock, OpenSearch, Cedar, Firecracker) are not required by this Python/FastAPI agent; the agent, planner and document parsing are local Python, and AWS services are additive rather than hard dependencies.

## Main serverless deployment

```bash
sam build --template infrastructure/template.yaml --base-dir infrastructure
sam deploy --guided --template-file .aws-sam/build/template.yaml \
  --parameter-overrides Stage=dev Provider=auto BedrockEnabled=true \
  AgentCoreEnabled=false CognitoRequired=false
```

Main-stack outputs include the API URL, agent Lambda ARN, operations worker ARN, DynamoDB table name and S3 bucket name. The template creates:
- `AgentApiFunction` — FastAPI via Mangum behind API Gateway HTTP API.
- `OpsWorkerFunction` — Lambda operations worker.
- `AgentStateTable` — DynamoDB table (`pk`/`sk`) used by the state-document store.
- `ArtifactsBucket` — encrypted, versioned, public-access-blocked S3 bucket.

Set `SesSender` to a verified SES identity, `CorsOrigins` to the frontend origin in production, and `SageMakerEndpointName` / `AgentCore*` / `Cognito*` parameters as needed. For RDS instead of DynamoDB, deploy `rds.yaml`, collect its `ClusterArn` and `SecretArn`, and pass `StoreBackend=rds`, `RdsClusterArn`, `RdsSecretArn`, `RdsDatabase` to the main template; grant the agent role `rds-data:ExecuteStatement` and `secretsmanager:GetSecretValue`.

## Container deployments

1. Build and push the agent image from `backend/agent/` (for example to ECR).
2. **ECS Fargate**: deploy `ecs-fargate.yaml` with `ImageUri`, `VpcId`, `SubnetIds`, and optional Bedrock/AgentCore/OpenAI parameters. It creates the Fargate cluster, task definition, service, CloudWatch log group and task role.
3. **EC2 or Lightsail**: deploy `compute-alternatives.yaml` with `ComputeMode=EC2` or `ComputeMode=Lightsail` and `ImageUri`. For EC2, pass `VpcId`; the instance gets an IAM role for AWS integrations. For Lightsail, attach credentials/role separately if you need cloud services; otherwise it can run the offline planner.
4. **Amplify frontend**: deploy `amplify.yaml` with the repository URL/token and optional `AgentApiUrl` to host the Next.js frontend. Point frontend `NEXT_PUBLIC_AGENT_API_URL` at the API Gateway/ALB/instance URL.
5. **RDS-backed persistence**: deploy `rds.yaml` with your VPC/subnets and set the main stack's `StoreBackend=rds` and RDS ARNs.

## Ops worker operations

Event shape: `{"operation": "<name>", "payload": {...}}`.

| Operation | Purpose |
| --- | --- |
| `health`, `ping` | Worker health check |
| `calendar` | Build an `.ics` export; uploads to `OPS_EXPORT_BUCKET`/S3 when configured |
| `gift` / `gifts` | Summarise gift totals and pending purchases |
| `event` | Validate and acknowledge an event job |
| `budget` | Summarise expenses against a budget |
| `reminder` | Validate a reminder job |
| `send_email` / `email` / `notification` | Send via Amazon SES (`SES_SENDER` / `OPS_SES_SENDER`) |

Unknown operations return HTTP 400 with the list of supported operations.

## AgentCore, Cognito and environment notes

- **Bedrock**: set `AGENT_BEDROCK_ENABLED=true` and `AGENT_BEDROCK_MODEL_ID`; IAM needs `bedrock:InvokeModel*`.
- **AgentCore**: set `AGENT_AGENTCORE_ENABLED`, `AGENT_AGENTCORE_RUNTIME_ARN` or `AGENT_AGENTCORE_GATEWAY_URL`, and/or `AGENT_AGENTCORE_MEMORY_ID`. Missing permissions/configuration return `configured: false` or an error without breaking chat.
- **S3**: set `AGENT_S3_BUCKET`; artifacts are stored under `AGENT_S3_PREFIX/<sanitized-user-id>/<key>`. Use `/agent/aws/s3/artifacts` or `POST /agent/aws/s3/artifacts` + `GET /agent/aws/s3/artifacts/{key}` (presigned URL).
- **SageMaker**: set `AGENT_SAGEMAKER_ENDPOINT_NAME` and call `POST /agent/aws/sagemaker/predict` with `{"user_id": "...", "input": {...}}`.
- **Cognito**: set `AGENT_COGNITO_USER_POOL_ID` and `AGENT_COGNITO_APP_CLIENT_ID` (and optional region). Every `/agent/*` route then requires `Authorization: Bearer <access-token>`; `/health`, `/`, docs and `/agent/auth/me` handling are described in `festi_agent/cognito.py` and `app.py`. Set `AGENT_COGNITO_REQUIRED=true` to fail closed when the pool/client are missing.
- **Observability**: structured JSON logs include `service`, `event`, `session_id`, `user_id` and `trace_id` and are compatible with CloudWatch Logs / AgentCore observability ingestion.

See `backend/agent/.env.example` for the full variable list and `backend/agent/README.md` for the 67 registered tools and API endpoints.

## Integrated workspace

The primary deployable workspace is the Node application in template.yaml. The standalone FestiSync examples above refer to the original agent template at c115b82. They are not the active workspace deployment. Follow the [workspace deployment guide](../docs/development-guide.md) for the separate bootstrap, provider and application stack.
