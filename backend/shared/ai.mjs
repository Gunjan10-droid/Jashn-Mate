import { BedrockRuntimeClient, ConverseCommand } from "@aws-sdk/client-bedrock-runtime";
import { GetSecretValueCommand, SecretsManagerClient } from "@aws-sdk/client-secrets-manager";
import { HttpError } from "./http.mjs";

const groqEndpoint = "https://api.groq.com/openai/v1/chat/completions";
const groundingTool = "nova_grounding";
let cachedSecret;

export function aiConfiguration(env = process.env) {
  const provider = env.AI_PROVIDER || "disabled";
  if (!["groq", "bedrock", "disabled"].includes(provider)) throw unavailable();
  return {
    provider,
    model: provider === "groq" ? env.GROQ_MODEL_ID || "openai/gpt-oss-120b" : env.BEDROCK_MODEL_ID,
    region: env.BEDROCK_REGION,
    grounding: env.BEDROCK_WEB_GROUNDING === "true",
  };
}

function unavailable() {
  return new HttpError(503, "AI_UNAVAILABLE", "AI is unavailable. Try again later or continue manually.");
}

async function groqKey() {
  if (process.env.GROQ_API_KEY && !process.env.AWS_LAMBDA_FUNCTION_NAME) return process.env.GROQ_API_KEY;
  const arn = process.env.GROQ_SECRET_ARN;
  if (!arn) throw unavailable();
  if (cachedSecret?.arn === arn && cachedSecret.expires > Date.now()) return cachedSecret.value;
  const client = new SecretsManagerClient({});
  const response = await client.send(new GetSecretValueCommand({ SecretId: arn }), {
    abortSignal: AbortSignal.timeout(5000),
  });
  if (!response.SecretString?.trim()) throw unavailable();
  cachedSecret = { arn, value: response.SecretString.trim(), expires: Date.now() + 300_000 };
  return cachedSecret.value;
}

function sourceList(items) {
  const byUrl = new Map();
  for (const item of items ?? []) {
    try {
      const source = item?.url_citation ?? item;
      const url = new URL(source.url);
      if (url.protocol !== "https:" || url.username || url.password) continue;
      byUrl.set(url.href, { url: url.href, title: String(source.title || url.hostname).slice(0, 250) });
    } catch {
      // Ignore malformed source metadata.
    }
  }
  return [...byUrl.values()].slice(0, 12);
}

async function groq(config, { system, input, schema, research }) {
  const response = await fetch(groqEndpoint, {
    method: "POST",
    headers: { Authorization: "Bearer " + await groqKey(), "Content-Type": "application/json" },
    redirect: "error",
    signal: AbortSignal.timeout(research ? 22_000 : 18_000),
    body: JSON.stringify({
      model: config.model,
      messages: [{ role: "system", content: system }, { role: "user", content: input }],
      max_completion_tokens: research ? 3000 : 2400,
      reasoning_effort: "low",
      ...(schema && { response_format: { type: "json_schema", json_schema: { name: "workspace_result", strict: true, schema } } }),
      ...(research && { tool_choice: "required", tools: [{ type: "browser_search" }] }),
    }),
  });
  if (response.status === 429) throw new HttpError(429, "AI_RATE_LIMITED", "The AI service is at its request limit. Try again later.");
  if (!response.ok) throw unavailable();
  const data = await response.json();
  const message = data.choices?.[0]?.message;
  return { text: message?.content, sources: sourceList(message?.annotations), provider: "groq" };
}

async function bedrock(config, { system, input, schema, research }) {
  if (research && !config.grounding) {
    throw new HttpError(503, "RESEARCH_UNAVAILABLE", "Live research is not configured for this Bedrock deployment.");
  }
  const client = new BedrockRuntimeClient({ region: config.region });
  const result = await client.send(new ConverseCommand({
    modelId: config.model,
    system: [{ text: system + (schema ? "\nReturn only JSON matching this schema: " + JSON.stringify(schema) : "") }],
    messages: [{ role: "user", content: [{ text: input }] }],
    inferenceConfig: { maxTokens: 3200 },
    ...(research && { toolConfig: { tools: [{ systemTool: { name: groundingTool } }] } }),
  }), { abortSignal: AbortSignal.timeout(22_000) });
  const blocks = result.output?.message?.content ?? [];
  return {
    text: blocks.map((block) => block.text ?? block.citationsContent?.content?.map(({ text }) => text).join("") ?? "").join(""),
    sources: sourceList(blocks.flatMap((block) => (block.citationsContent?.citations ?? [])
      .map((citation) => ({ ...citation.location?.web, title: citation.title })))),
    provider: "bedrock",
  };
}

export async function infer(request) {
  try {
    const config = aiConfiguration();
    if (request.research && request.schema) throw new Error("Research must run separately from structured inference.");
    if (!config.model) throw unavailable();
    const result = await (config.provider === "groq" ? groq(config, request) : bedrock(config, request));
    if (typeof result.text !== "string" || !result.text.trim()) throw unavailable();
    if (request.schema) {
      try {
        return JSON.parse(result.text.trim().replace(/^~~~(?:json)?\s*|\s*~~~$/gi, ""));
      } catch {
        throw new HttpError(502, "AI_INVALID_OUTPUT", "The AI service returned an unreadable result.");
      }
    }
    return result;
  } catch (error) {
    if (error instanceof HttpError) throw error;
    if (error.name === "ThrottlingException") {
      throw new HttpError(429, "AI_RATE_LIMITED", "The AI service is at its request limit. Try again later.");
    }
    console.warn("AI request failed", { name: error.name });
    throw unavailable();
  }
}
