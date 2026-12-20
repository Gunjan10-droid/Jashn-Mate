# Migrate Jashn-Mate from Groq to Amazon Bedrock

## Active integration

The production decision is `AI_PROVIDER=groq`, model `openai/gpt-oss-120b` at `https://api.groq.com/openai/v1/chat/completions`. The Node fetch adapter and AWS SDK Converse adapter share `infer()` in `backend/shared/ai.mjs`. Use the server-only `GROQ_API_KEY` for a local process or the exact `GROQ_SECRET_ARN` on Lambda. Store the raw key as a Secrets Manager secret string, never as a template parameter value or repository variable. The ARN is configuration. The service caches the value for five minutes.

`backend/events/extraction-worker.mjs` sends text, Amazon Transcribe output or Amazon Textract OCR text to structured inference. GPT-OSS receives no image, PDF or audio bytes. `backend/assistant/handler.mjs` supplies owned context for planning. Explicit research uses `tool_choice: "required"` and `tools: [{type:"browser_search"}]` in a separate chat completion without structured output. Send only the public query to that tool. Retain returned reference text and render separate links when HTTPS source annotations are provided. Another call generates a strict JSON draft, which the backend validates against domain schemas. Explicit confirmation checks ownership/version and atomically records both the application write and saved draft. [Groq Browser Search](https://console.groq.com/docs/tool-use/built-in-tools/browser-search) · [Groq Structured Outputs](https://console.groq.com/docs/structured-outputs)

## Target

Nova 2 Lite base ID is `amazon.nova-2-lite-v1:0`. AWS documents `global.amazon.nova-2-lite-v1:0` from Mumbai for ordinary inference, subject to global routing approval. US Web Grounding requires `us.amazon.nova-2-lite-v1:0` at a supported US source endpoint such as `us-east-1`. Model IAM must allow `bedrock:InvokeModel` on the exact inference profile and required destination foundation-model ARNs. Grounding also needs `bedrock:InvokeTool` on `arn:aws:bedrock::<account-id>:system-tool/amazon.nova_grounding`. No streaming action is required by this implementation. It uses Converse text input and parses text and citation blocks. Retain Transcribe and Textract, and always validate generated JSON. [Model card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-lite.html) · [Web Grounding](https://docs.aws.amazon.com/nova/latest/nova2-userguide/web-grounding.html) · [Cross-Region inference](https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html)

Marketplace entitlement where applicable, workload IAM/SCP, and account eligibility are independent. The reported “Operation not allowed” account restriction remains with AWS Support. A listed model/profile does not establish successful invocation.

## Migration after approval

1. Obtain AWS Support status, approved geography, staging role and a spend cap. Choose source region and profile for the intended feature.
2. Inspect the exact resource graph using an operator role with `bedrock:GetInferenceProfile`:
   ~~~sh
   aws bedrock get-inference-profile --profile festisync --region "$MODEL_REGION" \
     --inference-profile-identifier "$PROFILE_ID" \
     --query '{profile:inferenceProfileArn,models:models[*].modelArn}'
   ~~~
   Restrict both policies to the returned profile and appropriate destination model ARNs. Check IAM/SCP at every destination.
3. Using the staging runtime permission set, smoke-test with synthetic prompts:
   ~~~sh
   aws bedrock-runtime converse --profile festisync --region "$MODEL_REGION" \
     --model-id "$PROFILE_ID" --messages '[{"role":"user","content":[{"text":"Return a short greeting."}]}]'
   ~~~
   For approved US grounding, add `--tool-config '{"tools":[{"systemTool":{"name":"nova_grounding"}}]}'` for a public current-fact query and inspect citation blocks. These are proposed commands, not live-verified commands.
4. Set bootstrap `AllowedBedrockResourceArns`, and `AllowBedrockGrounding=true` only if approved. Keep the Groq credential scope for rollback. Review the bootstrap change set separately.
5. Set GitHub variables `AI_PROVIDER=bedrock`, `BEDROCK_MODEL_ID`, `BEDROCK_REGION`, `BEDROCK_RESOURCE_ARNS` and optionally `BEDROCK_WEB_GROUNDING=true`. The workflow passes matching SAM configuration. In a local mocked process set equivalent runtime variables. Do not commit secrets or add a second database.
6. Run the backend tests and SAM validation. Review the application change set, confirm no unintended resource replacements and deploy only with separate authorization.
7. Verify conversation, text and OCR/transcript extraction, gift recommendations, and event/gift confirmation with two staging accounts. Check false and repeated confirmation, expired sessions, unavailable model, malformed output and 429. Verify grounded sources if enabled and clear unavailable status otherwise. Compare timings and volume against approved limits.

| Actual path | Responsibility | Migration change |
| --- | --- | --- |
| `backend/shared/ai.mjs` | Provider selection, model calls and sources | Configuration only. Modify only if verified provider behavior needs a contract change. |
| `infrastructure/bootstrap.yaml` | Model/secret permission ceiling | Parameter update for approved model ARNs and optional grounding. |
| `infrastructure/template.yaml` | Lambda configuration and scoped roles | Application parameters only. |
| `.github/workflows/deploy-backend.yml` | Input validation and deployment | Repository variables only. |
| `backend/events/extraction-worker.mjs` | Content normalization, OCR, transcription | No change. |
| `backend/assistant/handler.mjs` | Authorized context, schema and confirmation | No change. |
| `frontend/src/components/assistant/AssistantPage.js` | User-visible suggestions and consent | No change. |

Review provider retention, data transfer, search disclosure, request cost and quota before rollout. Limit research to public facts and keep raw tokens, invitations and addresses out of logs. Configure vendor and AWS budget and rate-limit controls. The app uses bounded histories and calls, and does not switch providers when a call fails. [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) · [Groq spend controls](https://console.groq.com/docs/spend-limits)

To roll back, restore `AI_PROVIDER=groq` and the approved Groq model/secret configuration in an application-only change set. Do not restore tables or replay existing confirmations. Run a conversation, a research request and a draft confirmation smoke. Use `disabled` to preserve manual workflows if neither service is available.
