import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import http from "node:http";
import https from "node:https";
import { beforeEach, mock, test } from "node:test";
import { BedrockRuntimeClient, ConverseCommand } from "@aws-sdk/client-bedrock-runtime";
import { GeoPlacesClient } from "@aws-sdk/client-geo-places";
import { GeoRoutesClient } from "@aws-sdk/client-geo-routes";
import { SFNClient, StartExecutionCommand } from "@aws-sdk/client-sfn";
import { DeleteCommand, GetCommand, PutCommand, QueryCommand, TransactWriteCommand, UpdateCommand } from "@aws-sdk/lib-dynamodb";
import { eventConflicts } from "../shared/calendar.mjs";

Object.assign(process.env, {
  AWS_REGION: "ap-south-1",
  EVENTS_TABLE: "test-events",
  WORKSPACE_TABLE: "test-workspace",
  JOBS_TABLE: "test-jobs",
  AI_PROVIDER: "bedrock",
  BEDROCK_REGION: "ap-south-1",
  BEDROCK_MODEL_ID: "offline-model",
  EXTRACTION_WORKFLOW: "offline-extraction",
});

function rejectNetwork() {
  assert.fail("Network access is disabled in backend tests.");
}

mock.method(http, "request", rejectNetwork);
mock.method(https, "request", rejectNetwork);
mock.method(globalThis, "fetch", rejectNetwork);

const { database, getItem } = await import("../shared/dynamo.mjs");
const { handler: events } = await import("../events/handler.mjs");
const { handler: planner } = await import("../planner/handler.mjs");
const { handler: festivals } = await import("../festival/handler.mjs");
const { handler: gifts } = await import("../gifts/handler.mjs");
const { handler: reminders } = await import("../reminders/handler.mjs");
const { reconcileForEvent } = await import("../reminders/reconcile.mjs");
const { handler: navigation } = await import("../navigation/handler.mjs");
const { handler: extraction } = await import("../events/extraction-api.mjs");
const { handler: assistant } = await import("../assistant/handler.mjs");
const { handler: profile, defaultPreferences } = await import("../profile/handler.mjs");
const { infer } = await import("../shared/ai.mjs");
const { routeProgress } = await import("../shared/travel.mjs");
const { nextWeeklyDigest } = await import("../shared/reminder-rules.mjs");
const { handler: extractionWorker } = await import("../events/extraction-worker.mjs");

const tables = new Map();
const keyFor = ({ userId, sk, id }) => JSON.stringify([userId, sk ?? id]);
const conditionalError = () => Object.assign(new Error("Conditional check failed"), { name: "ConditionalCheckFailedException" });

function tableFor(name) {
  assert.ok(name.startsWith("test-"), "Only test tables are allowed.");
  if (!tables.has(name)) tables.set(name, new Map());
  return tables.get(name);
}

function resolveField(field, input) {
  return input.ExpressionAttributeNames?.[field] ?? field;
}

function conditionMatches(input) {
  if (!input.ConditionExpression) return true;
  const previous = tableFor(input.TableName).get(keyFor(input.Key ?? input.Item));
  const condition = input.ConditionExpression;
  if (condition.startsWith("attribute_not_exists(")) return !previous;
  if (condition.startsWith("attribute_exists(")) return Boolean(previous);
  const [field, value] = condition.split(" = ");
  assert.ok(field && value, "Unsupported condition: " + condition);
  return Boolean(previous) && previous[resolveField(field, input)] === input.ExpressionAttributeValues[value];
}

function write(action, input) {
  const table = tableFor(input.TableName);
  if (action === "Put") table.set(keyFor(input.Item), structuredClone(input.Item));
  if (action === "Delete") table.delete(keyFor(input.Key));
}

mock.method(database, "send", async (command) => {
  const input = command.input;
  if (command instanceof TransactWriteCommand) {
    const writes = input.TransactItems.map((item) => Object.entries(item)[0]);
    const failures = writes.map(([, operation]) => !conditionMatches(operation));
    if (failures.includes(true)) throw Object.assign(new Error("Transaction cancelled"), {
      name: "TransactionCanceledException",
      CancellationReasons: failures.map((failed) => ({ Code: failed ? "ConditionalCheckFailed" : "None" })),
    });
    for (const [action, operation] of writes) write(action, operation);
    return {};
  }

  const table = tableFor(input.TableName);
  if (command instanceof GetCommand) return { Item: structuredClone(table.get(keyFor(input.Key))) };
  if (command instanceof QueryCommand) {
    const { ":user": owner, ":prefix": prefix } = input.ExpressionAttributeValues;
    const rows = [...table.values()].filter((item) => item.userId === owner && item.sk.startsWith(prefix));
    rows.sort((a, b) => a.sk.localeCompare(b.sk) * (input.ScanIndexForward === false ? -1 : 1));
    return { Items: structuredClone(rows.slice(0, input.Limit ?? rows.length)) };
  }
  if (!conditionMatches(input)) throw conditionalError();
  if (command instanceof PutCommand) write("Put", input);
  else if (command instanceof DeleteCommand) write("Delete", input);
  else if (command instanceof UpdateCommand) {
    const key = keyFor(input.Key);
    const next = { ...table.get(key) };
    const [assignments, removed] = input.UpdateExpression.slice(4).split(" REMOVE ");
    for (const assignment of assignments.split(", ")) {
      const [field, value] = assignment.split(" = ");
      next[resolveField(field, input)] = input.ExpressionAttributeValues[value];
    }
    if (removed) delete next[resolveField(removed, input)];
    table.set(key, structuredClone(next));
    return { Attributes: next };
  } else {
    assert.fail("Unmocked DynamoDB command: " + command.constructor.name);
  }
  return {};
});

beforeEach(() => tables.clear());

const user = "user-a";
const other = "user-b";
const details = {
  name: "Dinner", category: "Celebration", hostName: "Mira", relationship: "Friend",
  date: "2050-12-24", startTime: "19:00", endTime: "20:00", timeZone: "Asia/Kolkata",
  venue: "Cedar House", address: "", description: "", giftRequired: false,
};
const giftDetails = {
  name: "Book", category: "Books", plannedBudget: 200, actualAmount: null,
  preference: "online", store: "", deadline: null, status: "planned", notes: "",
};

async function request(handler, routeKey, { owner = user, token = "access", body, path, headers, query } = {}) {
  const result = await handler({
    routeKey, pathParameters: path, queryStringParameters: query, headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    requestContext: { requestId: "offline-test", authorizer: owner && { jwt: { claims: { sub: owner, token_use: token } } } },
  });
  return { status: result.statusCode, ...JSON.parse(result.body) };
}

function createBody(overrides = {}) {
  return { event: { ...details, ...overrides }, requestId: randomUUID(), sourceType: "manual" };
}

async function create(overrides, owner) {
  const result = await request(events, "POST /events", { body: createBody(overrides), owner });
  assert.equal(result.status, 201);
  return result.data;
}

test("events support idempotent creation, retrieval, versioned edits, and deletion", async () => {
  const body = createBody();
  const created = await request(events, "POST /events", { body });
  assert.equal(created.status, 201);
  assert.equal(created.data.startsAt, "2050-12-24T13:30:00.000Z");
  assert.equal((await request(events, "POST /events", { body })).status, 200);

  const path = { eventId: created.data.id };
  assert.equal((await request(events, "GET /events/{eventId}", { path })).data.name, details.name);
  assert.equal((await request(events, "GET /events")).data.length, 1);
  const edit = await request(events, "PATCH /events/{eventId}", {
    path, body: { version: 1, event: { ...details, name: "Family dinner" } },
  });
  assert.equal(edit.status, 200);
  assert.equal(edit.data.version, 2);
  assert.equal(edit.data.name, "Family dinner");
  assert.equal((await request(events, "DELETE /events/{eventId}", { path, headers: { "if-match": "1" } })).status, 409);
  assert.equal((await request(events, "DELETE /events/{eventId}", { path, headers: { "if-match": "2" } })).status, 200);
  assert.equal((await request(events, "GET /events/{eventId}", { path })).status, 404);
});

test("event input validation rejects blank names, reversed times, and nonexistent local times", async () => {
  for (const overrides of [{ name: " " }, { endTime: "18:00" }]) {
    const result = await request(events, "POST /events", { body: createBody(overrides) });
    assert.equal(result.status, 422);
    assert.equal(result.error.code, "VALIDATION_ERROR");
  }
  const nonexistent = await request(events, "POST /events", {
    body: createBody({ date: "2026-03-08", startTime: "02:30", endTime: null, timeZone: "America/New_York" }),
  });
  assert.equal(nonexistent.error.code, "INVALID_SCHEDULE");
  assert.deepEqual((await request(events, "GET /events")).data, []);
});

test("only the verified access-token subject can read or mutate private records", async () => {
  const event = await create();
  const path = { eventId: event.id };
  assert.equal((await request(events, "GET /events", { owner: null })).status, 401);
  assert.equal((await request(events, "GET /events", { token: "id" })).status, 401);
  assert.deepEqual((await request(events, "GET /events", { owner: other })).data, []);
  assert.equal((await request(events, "GET /events/{eventId}", { path, owner: other })).status, 404);
  assert.equal((await request(events, "PATCH /events/{eventId}", { path, owner: other, body: { version: 1, status: "completed" } })).status, 404);
  assert.equal((await request(events, "POST /events", { owner: other, body: { ...createBody(), userId: user } })).status, 422);
});

test("event planning stores attendance and detects overlaps without flagging adjacent or cancelled events", async () => {
  const first = await create();
  const overlap = await create({ startTime: "19:30", endTime: "20:00" });
  await create({ startTime: "20:00", endTime: "21:00" });
  const cancelled = await create({ startTime: "19:15", endTime: "19:45" });
  await request(events, "PATCH /events/{eventId}", { path: { eventId: cancelled.id }, body: { version: 1, status: "cancelled" } });

  const path = { eventId: first.id };
  const body = { version: 1, giftRequired: true, plan: { attendanceTime: "18:45", activities: ["Dinner"], notes: "", checklist: [] } };
  const saved = await request(planner, "PATCH /events/{eventId}/plan", { path, body });
  assert.equal(saved.status, 200);
  assert.deepEqual((await request(events, "GET /events/{eventId}", { path })).data.plan, body.plan);
  assert.equal((await request(planner, "PATCH /events/{eventId}/plan", { path, body })).status, 409);
  assert.deepEqual(eventConflicts((await request(events, "GET /events")).data), [[first.id, overlap.id]]);
});

test("calendar reads the same event records after creation, rescheduling, and removal", async () => {
  const event = await create();
  const calendar = () => request(festivals, "GET /calendar", { query: { year: "2050" } });
  const path = { eventId: event.id };
  assert.deepEqual((await calendar()).data.events.map(({ id }) => id), [event.id]);
  assert.equal((await request(events, "PATCH /events/{eventId}", {
    path, body: { version: 1, event: { ...details, date: "2050-12-25" } },
  })).status, 200);
  assert.equal((await calendar()).data.events[0].date, "2050-12-25");
  assert.equal((await request(events, "DELETE /events/{eventId}", { path, headers: { "if-match": "2" } })).status, 200);
  assert.deepEqual((await calendar()).data.events, []);
});

test("gifts require an eligible event and can be marked purchased by the owner", async () => {
  const noGift = await create();
  const event = await create({ giftRequired: true });
  assert.equal((await request(gifts, "POST /gifts", { body: { eventId: noGift.id, gift: giftDetails } })).error.code, "GIFT_NOT_REQUIRED");
  const added = await request(gifts, "POST /gifts", { body: { eventId: event.id, gift: giftDetails } });
  assert.equal(added.status, 201);
  const path = { giftId: added.data.id };
  const body = { version: 1, gift: { ...giftDetails, status: "purchased", actualAmount: 190 } };
  assert.equal((await request(gifts, "PATCH /gifts/{giftId}", { path, body, owner: other })).status, 404);
  assert.equal((await request(gifts, "PATCH /gifts/{giftId}", { path, body })).status, 200);
  const [purchased] = (await request(gifts, "GET /gifts")).data;
  assert.equal(purchased.status, "purchased");
  assert.equal(purchased.actualAmount, 190);
});

test("reminders schedule in event time and reconciliation cancels obsolete reminders", async () => {
  const event = await create({ giftRequired: true });
  const settings = { enabled: true, preset: "hour", customDate: null, customTime: null, dailyTime: "09:00", email: false };
  const created = await request(reminders, "POST /reminders", { body: { eventId: event.id, settings } });
  assert.equal(created.status, 201);
  assert.equal(created.data.scheduledFor, "2050-12-24T12:30:00.000Z");

  await reconcileForEvent(user, event.id);
  const rows = () => request(reminders, "GET /reminders").then(({ data }) => data.items);
  assert.ok((await rows()).find(({ type }) => type === "gift")?.scheduledFor);

  const added = await request(gifts, "POST /gifts", { body: { eventId: event.id, gift: giftDetails } });
  assert.equal(added.status, 201);
  assert.equal((await request(gifts, "PATCH /gifts/{giftId}", {
    path: { giftId: added.data.id }, body: { version: 1, gift: { ...giftDetails, status: "purchased" } },
  })).status, 200);
  await reconcileForEvent(user, event.id);
  assert.equal((await rows()).find(({ type }) => type === "gift").scheduledFor, null);

  assert.equal((await request(events, "PATCH /events/{eventId}", {
    path: { eventId: event.id }, body: { version: 1, status: "cancelled" },
  })).status, 200);
  await reconcileForEvent(user, event.id);
  assert.equal((await rows()).find(({ type }) => type === "event").scheduledFor, null);
});

test("dashboard aggregates upcoming, completed, pending, and purchased gift totals by owner", async () => {
  const future = await create({ giftRequired: true });
  const past = await create({ date: "2020-12-24" });
  await create({}, other);
  assert.equal((await request(events, "PATCH /events/{eventId}", {
    path: { eventId: past.id }, body: { version: 1, status: "completed" },
  })).status, 200);
  assert.equal((await request(gifts, "POST /gifts", {
    body: { eventId: future.id, gift: { ...giftDetails, status: "purchased" } },
  })).status, 201);
  const result = await request(events, "GET /dashboard");
  assert.equal(result.status, 200);
  assert.deepEqual(result.data.statistics, { totalEvents: 2, upcomingEvents: 1, completedEvents: 1, pendingEvents: 1 });
  assert.deepEqual(result.data.upcomingEvents.map(({ id }) => id), [future.id]);
  assert.deepEqual(result.data.gifts, { required: 1, purchased: 1, planned: 1 });
  assert.ok(result.data.recentActivity.some(({ type }) => type === "event.completed"));
});

test("navigation rejects invalid coordinates, addresses, and arrival accuracy before calling AWS", async (t) => {
  const places = t.mock.method(GeoPlacesClient.prototype, "send", rejectNetwork);
  const routes = t.mock.method(GeoRoutesClient.prototype, "send", rejectNetwork);
  const cases = [
    ["POST /navigation/geocode", { address: " " }],
    ["POST /navigation/route", { origin: [181, 0], destination: [77, 13], mode: "Car" }],
    ["POST /navigation/arrival", { eventId: randomUUID(), position: [77, 13], accuracy: 75 }],
  ];
  for (const [routeKey, body] of cases) {
    assert.equal((await request(navigation, routeKey, { body })).status, 422);
  }
  assert.equal(places.mock.callCount(), 0);
  assert.equal(routes.mock.callCount(), 0);
});

test("extraction rejects unsupported uploads and persists unreadable provider results as failed", async (t) => {
  t.mock.method(SFNClient.prototype, "send", async (command) => {
    assert.ok(command instanceof StartExecutionCommand);
    return {};
  });
  t.mock.method(BedrockRuntimeClient.prototype, "send", async (command) => {
    assert.ok(command instanceof ConverseCommand);
    return { output: { message: { content: [{ text: "invalid JSON" }] } } };
  });
  const upload = await request(extraction, "POST /uploads/presign", {
    body: { sourceType: "image", contentType: "image/svg+xml", size: 100 },
  });
  assert.equal(upload.status, 415);
  const accepted = await request(extraction, "POST /events/extract", { body: { sourceType: "text", text: "Dinner invitation" } });
  assert.equal(accepted.status, 202);
  assert.equal(accepted.data.status, "queued");
  const id = accepted.data.id;
  assert.equal((await extractionWorker({ userId: user, id })).done, true);
  const path = { jobId: id };
  const result = await request(extraction, "GET /events/extract/{jobId}", { path });
  assert.equal(result.data.status, "failed");
  assert.match(result.data.message, /unreadable result/);
  assert.equal((await getItem("test-jobs", { userId: user, id })).text, undefined);
  assert.equal((await request(extraction, "GET /events/extract/{jobId}", { path, owner: other })).status, 404);
});

test("settings are versioned and persisted by authenticated subject", async () => {
  const body = { version: 0, preferences: { ...defaultPreferences, city: "Pune", weeklySummary: true } };
  assert.equal((await request(profile, "PATCH /me/preferences", { body })).status, 200);
  assert.equal((await request(profile, "GET /me")).data.city, "Pune");
  assert.equal((await request(profile, "GET /me", { owner: other })).data.city, "");
  assert.equal((await request(profile, "PATCH /me/preferences", { body })).status, 409);
  assert.equal((await request(profile, "GET /me", { token: "id" })).status, 401);
  assert.equal((await getItem("test-workspace", { userId: user, sk: "DIGEST#WEEKLY" })).dueBucket, "DIGEST");
});

test("assistant checks target and confirmation ownership and saves a versioned draft only once", async (t) => {
  const item = await create();
  t.mock.method(BedrockRuntimeClient.prototype, "send", async (command) => {
    assert.equal(command.input.modelId, "offline-model");
    return { output: { message: { content: [{ text: JSON.stringify({
      notes: "Bring a cake", attendanceTime: null, activities: ["Dinner"], giftRequired: null,
    }) }] } } };
  });
  const id = randomUUID();
  const sessionId = randomUUID();
  const body = { id, sessionId, mode: "draft", target: { kind: "event", eventId: item.id }, message: "Plan dinner." };
  assert.equal((await request(assistant, "POST /assistant/turns", { body, owner: other })).status, 404);
  assert.equal((await request(assistant, "POST /assistant/turns", { body })).status, 200);
  assert.equal((await request(events, "GET /events/{eventId}", { path: { eventId: item.id } })).data.plan, null);
  const confirm = (owner, confirmed = true) => request(assistant, "POST /assistant/drafts/{draftId}/confirm", {
    owner, path: { draftId: id }, body: { confirm: confirmed },
  });
  assert.equal((await confirm(other)).status, 404);
  assert.equal((await confirm(user, false)).status, 422);
  assert.equal((await confirm(user)).status, 200);
  assert.equal((await confirm(user)).status, 200);
  const saved = await request(events, "GET /events/{eventId}", { path: { eventId: item.id } });
  assert.equal(saved.data.version, 2);
  assert.equal(saved.data.plan.notes, "Bring a cake");
  assert.equal((await request(assistant, "GET /assistant/sessions/{sessionId}", { path: { sessionId }, owner: other })).status, 404);
});

test("Groq research and strict structured requests are separate and failure does not fall back", async (t) => {
  process.env.AI_PROVIDER = "groq";
  process.env.GROQ_API_KEY = "offline-only";
  const bodies = [];
  let status = 200;
  t.mock.method(globalThis, "fetch", async (url, request) => {
    assert.equal(url, "https://api.groq.com/openai/v1/chat/completions");
    const body = JSON.parse(request.body);
    bodies.push(body);
    return Response.json({ choices: [{ message: { content: body.response_format ? '{"name":"Dinner"}' : "Read the source.",
      annotations: [{ url: "https://example.com/source", title: "Example" }] } }] }, { status });
  });
  try {
    const schema = { type: "object", additionalProperties: false, properties: { name: { type: "string" } }, required: ["name"] };
    assert.deepEqual(await infer({ system: "Extract", input: "Dinner", schema }), { name: "Dinner" });
    const research = await infer({ system: "Research", input: "Public event", research: true });
    assert.equal(research.sources[0].url, "https://example.com/source");
    assert.equal(bodies[0].response_format.json_schema.strict, true);
    assert.equal(bodies[0].tools, undefined);
    assert.equal(bodies[1].tools[0].type, "browser_search");
    assert.equal(bodies[1].response_format, undefined);
    status = 429;
    await assert.rejects(() => infer({ system: "Research", input: "Public event", research: true }), { code: "AI_RATE_LIMITED" });
    assert.equal(bodies.length, 3);
  } finally {
    process.env.AI_PROVIDER = "bedrock";
    delete process.env.GROQ_API_KEY;
  }
});

test("route progress and weekly digest calculations use geometry and the saved zone", () => {
  const progress = routeProgress([[77, 20], [78, 20]], [77.5, 20]);
  assert.equal(progress.fraction, 0.5);
  assert.equal(progress.distanceFromLine, 0);
  assert.equal(new Date(nextWeeklyDigest(Date.parse("2026-12-20T09:00:00Z"), "Asia/Kolkata")).toISOString(),
    "2026-12-21T03:30:00.000Z");
});

test("festival gifts are scoped to an eligible owned plan and idempotent on retry", async () => {
  const query = { year: "2027" };
  const path = { festivalId: "diwali" };
  const plan = { version: 0, notes: "", activities: [], shopping: [], places: [], destinations: [],
    budget: null, status: "planned", giftRequired: true };
  assert.equal((await request(festivals, "PUT /festivals/{festivalId}/plan", { query, path, body: plan })).status, 200);
  const body = { festivalId: "diwali", year: 2027, requestId: randomUUID(), gift: giftDetails };
  assert.equal((await request(gifts, "POST /gifts", { body, owner: other })).status, 422);
  assert.equal((await request(gifts, "POST /gifts", { body })).status, 201);
  assert.equal((await request(gifts, "POST /gifts", { body })).status, 200);
  assert.equal((await request(gifts, "GET /gifts")).data.length, 1);
  assert.equal((await request(gifts, "GET /gifts/targets")).data[0].festivalId, "diwali");
});
