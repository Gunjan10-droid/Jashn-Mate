import { ApiError } from "@/lib/api";
import { eventFields, planFields } from "@/lib/event-schema.mjs";
import { festivalsForYear, verifiedYears } from "../../../backend/shared/calendar.mjs";
import { summarizeEvents } from "../../../backend/shared/dashboard.mjs";
import { byAttendance, departureInstant, distanceMetres, eventInstant, isArrival } from "../../../backend/shared/travel.mjs";
import { defaultReminder, reminderDue, reminderMessage, scheduled } from "../../../backend/shared/reminder-rules.mjs";
import {
  actionSchema, applyAction, codePattern, createExchange, createSchema, join as joinSanta, joinSchema, newCode, parse as parseSanta,
  previewOf, roleOf, SantaError, summaryFor, viewFor,
} from "../../../backend/shared/santa.mjs";

const fail = (status, message) => { throw new ApiError(status === 404 ? "request" : "validation", message, { status }); };
const empty = () => ({ events: [], plans: [], gifts: [], reminders: [], notices: [], activity: [], arrivals: [], preferences: null, assistant: [] });
// Mirrors backend/profile/handler.mjs so local settings start from the same values as a connected account.
const defaultPreferences = {
  displayName: "", city: "", timeZone: "Asia/Kolkata",
  dayBefore: false, eventDay: false, giftReminders: true, departureReminders: true, departureMinutes: 10,
  browserAlerts: false, weeklySummary: false,
};
const preferenceKeys = Object.keys(defaultPreferences);
const agentUrl = process.env.NEXT_PUBLIC_AGENT_URL?.trim().replace(/\/+$/, "");
const isoNow = () => new Date().toISOString();
const owned = (items, id) => items.find((item) => item.id === id) ?? fail(404, "This record was not found.");
const check = (value, version) => { if ((value?.version ?? 0) !== version) fail(409, "Reload this record before saving."); };
const put = (items, value) => [...items.filter(({ id }) => id !== value.id), value];
const without = (items, id) => items.filter((item) => item.id !== id);

function validate(schema, value) {
  const parsed = schema.safeParse(value);
  if (!parsed.success) fail(422, parsed.error.issues[0].message);
  return parsed.data;
}

function eventSchedule(data) {
  const fields = validate(eventFields, data);
  const startsAt = eventInstant(fields.date, fields.startTime, fields.timeZone);
  const endsAt = fields.endTime && eventInstant(fields.date, fields.endTime, fields.timeZone);
  if (!startsAt || (fields.endTime && (!endsAt || endsAt <= startsAt))) fail(422, "Check the event date and times in its time zone.");
  return { ...fields, startsAt, endsAt };
}

function log(workspace, event, type) {
  workspace.activity = [{ id: crypto.randomUUID(), title: event.name, type, occurredAt: isoNow() }, ...workspace.activity].slice(0, 30);
}

function syncReminders(workspace, event) {
  const rows = workspace.reminders.filter(({ eventId }) => eventId === event.id);
  const kinds = [
    ...(event.giftRequired && event.status === "planned" ? ["gift"] : []),
    ...(Number.isFinite(event.plan?.routeMinutes) && event.status === "planned" ? ["departure"] : []),
  ];
  for (const kind of kinds) {
    if (!rows.some(({ type }) => type === kind)) rows.push({ ...defaultReminder(event.id, kind), version: 1 });
  }
  const gifts = workspace.gifts.filter(({ eventId }) => eventId === event.id);
  for (const row of rows) {
    const next = scheduled(row, event, gifts, Date.now());
    if (row.scheduledFor !== next.scheduledFor) next.version += 1;
    workspace.reminders = put(workspace.reminders, next);
  }
}

function eventRequest(workspace, method, parts, body, headers) {
  const [, id, suffix] = parts;
  if (!id && method === "GET") return workspace.events.slice().sort((a, b) => a.startsAt.localeCompare(b.startsAt));
  if (!id && method === "POST") {
    const previous = workspace.events.find((event) => event.id === body.requestId);
    if (previous) return previous;
    const value = { ...eventSchedule(body.event), id: body.requestId, sourceType: body.sourceType,
      status: "planned", plan: null, version: 1, createdAt: isoNow(), updatedAt: isoNow() };
    workspace.events.push(value);
    log(workspace, value, "event.created");
    syncReminders(workspace, value);
    return value;
  }
  const current = owned(workspace.events, id);
  if (method === "GET") return current;
  if (method === "DELETE") {
    check(current, Number(headers?.["If-Match"]));
    workspace.events = without(workspace.events, id);
    for (const name of ["gifts", "reminders", "arrivals"]) workspace[name] = workspace[name].filter(({ eventId }) => eventId !== id);
    log(workspace, current, "event.deleted");
    return { id };
  }
  check(current, body.version);
  const plan = suffix === "plan" ? validate(planFields, body.plan) : null;
  const updated = { ...current, ...(body.event && eventSchedule(body.event)), ...(body.status && { status: body.status }),
    ...(plan && { plan: { ...current.plan, ...plan }, giftRequired: body.giftRequired }),
    version: current.version + 1, updatedAt: isoNow() };
  const addressChanged = body.event && (current.address !== updated.address || current.venue !== updated.venue);
  const travelChanged = plan && plan.routeMinutes === undefined && ["pickup", "destination", "travelMode"].some((key) =>
    plan[key] !== undefined && plan[key] !== (current.plan?.[key] ?? (key === "travelMode" ? "Car" : "")));
  if (updated.plan && (addressChanged || travelChanged)) {
    updated.plan = { ...updated.plan, routeMinutes: null, routeDestination: null, routeFromEventId: null, routeFromDestination: null };
  }
  if (updated.plan?.attendanceTime && !eventInstant(updated.date, updated.plan.attendanceTime, updated.timeZone)) {
    fail(422, "The attendance time does not exist on the event date.");
  }
  workspace.events = put(workspace.events, updated);
  log(workspace, updated, plan ? (current.plan ? "plan.updated" : "plan.created")
    : body.status === "completed" ? "event.completed" : body.status === "cancelled" ? "event.cancelled" : "event.updated");
  syncReminders(workspace, updated);
  return updated;
}

function demoPosition(address) {
  let hash = 0;
  for (const character of address.toLowerCase()) hash = (Math.imul(hash, 31) + character.codePointAt(0)) >>> 0;
  return [77.56 + (hash % 1500) / 15000, 12.93 + (Math.floor(hash / 1500) % 1500) / 15000];
}

function navigation(workspace, endpoint, input) {
  if (endpoint === "geocode") return [{ position: demoPosition(input.address), label: input.address + " (demo)" }];
  if (endpoint === "route") {
    const { origin, destination, mode } = input;
    const distance = Math.ceil(distanceMetres(origin, destination) * 1.2);
    const seconds = Math.max(60, Math.ceil(distance / (mode === "Pedestrian" ? 1.3 : 9)));
    return { origin, destination, line: [origin, destination], distance, seconds, estimatedAt: isoNow() };
  }
  const event = owned(workspace.events, input.eventId);
  if (!event.plan?.routeDestination || !isArrival(input.position, event.plan.routeDestination, input.accuracy)) {
    fail(422, "Save a route before simulating arrival.");
  }
  const next = workspace.events.filter((item) => item.id !== event.id && item.date === event.date
    && item.status === "planned" && item.plan?.attendanceStatus !== "skipping"
    && byAttendance(item, event) >= 0).sort(byAttendance)[0];
  const nextDeparture = next ? departureInstant(next) : null;
  const existing = workspace.arrivals.find(({ eventId }) => eventId === event.id);
  if (existing) return { arrivedAt: existing.arrivedAt, duplicate: true, nextDeparture };
  const arrivedAt = isoNow();
  workspace.arrivals.push({ eventId: event.id, arrivedAt });
  workspace.notices.unshift({ id: "arrival-" + event.id, type: "arrival", message: "Demo arrival at " + event.name, createdAt: arrivedAt, read: false });
  return { arrivedAt, duplicate: false, nextDeparture };
}

function reminders(workspace, method, id, body, headers) {
  if (id === "demo-tick") {
    const now = Date.now();
    for (const row of workspace.reminders) {
      if (!row.dueAt || row.dueAt > now || row.deleted) continue;
      const event = workspace.events.find((item) => item.id === row.eventId);
      if (!event) continue;
      const gifts = workspace.gifts.filter(({ eventId }) => eventId === event.id);
      if (reminderDue(row, event, gifts, now) === row.dueAt) {
        const createdAt = new Date(now).toISOString();
        const occurrence = row.scheduledFor;
        workspace.notices.unshift({ id: row.id + "@" + occurrence, eventId: event.id, type: row.type,
          createdAt, message: "Demo · " + reminderMessage(row, event), read: false });
        row.lastSentAt = createdAt;
        row.lastSentOccurrence = occurrence;
      }
      workspace.reminders = put(workspace.reminders, scheduled({ ...row, version: row.version + 1 }, event, gifts, now));
    }
    return { ok: true };
  }
  if (method === "GET") return { emailAvailable: false, items: workspace.reminders.filter(({ deleted }) => !deleted) };
  const current = id ? owned(workspace.reminders, id)
    : { ...defaultReminder(body.eventId, "event"), id: crypto.randomUUID(), version: 0 };
  if (method === "DELETE") {
    check(current, Number(headers?.["If-Match"]));
    workspace.reminders = without(workspace.reminders, id);
    if (current.type !== "event") workspace.reminders.push({ ...current, enabled: false, deleted: true, scheduledFor: null, dueAt: null });
    return { id };
  }
  check(current, body.version ?? 0);
  const event = owned(workspace.events, current.eventId);
  if (current.type === "event" && body.settings.preset === "custom" && body.settings.enabled) {
    const instant = body.settings.customDate && body.settings.customTime && eventInstant(body.settings.customDate, body.settings.customTime, event.timeZone);
    if (!instant || instant >= event.startsAt || Date.parse(instant) <= Date.now()) {
      fail(422, "Choose a future reminder time before the event in its time zone.");
    }
  }
  const value = scheduled({ ...current, ...body.settings, email: false, version: current.version + 1 }, event,
    workspace.gifts.filter(({ eventId }) => eventId === event.id), Date.now());
  workspace.reminders = put(workspace.reminders, value);
  return value;
}

function processRequest(workspace, path, { method = "GET", body, headers } = {}) {
  const url = new URL(path, "https://local.invalid");
  const parts = url.pathname.split("/").filter(Boolean).map(decodeURIComponent);
  const [area, id] = parts;
  switch (area) {
    case "events":
      if (id === "extract") fail(503, "Live extraction requires a connected account.");
      return eventRequest(workspace, method, parts, body, headers);
    case "dashboard":
      return summarizeEvents(workspace.events.slice().sort((a, b) => a.startsAt.localeCompare(b.startsAt)), workspace.activity,
        undefined, workspace);
    case "calendar":
    case "festivals": {
      const year = Number(url.searchParams.get("year") ?? new Date().getFullYear());
      const festivals = festivalsForYear(year);
      if (area === "calendar") return { festivals, events: eventRequest(workspace, "GET", ["events"]) };
      if (!id) return { festivals, verifiedYears };
      const festival = festivals.find((item) => item.id === id) ?? fail(404, "Festival date unavailable.");
      const key = id + ":" + year;
      const current = workspace.plans.find((plan) => plan.id === key);
      if (method === "GET") return { festival, plan: current ?? null };
      check(current, body.version);
      const plan = { ...body, id: key, festivalId: id, year, version: body.version + 1 };
      workspace.plans = put(workspace.plans, plan);
      return { festival, plan };
    }
    case "gifts": {
      if (method === "GET") return workspace.gifts;
      const current = id ? owned(workspace.gifts, id) : null;
      const event = owned(workspace.events, current?.eventId ?? body.eventId);
      if (method === "POST" && (!event.giftRequired || event.status === "cancelled")) fail(422, "Choose an active event that requires a gift.");
      if (method === "DELETE") {
        check(current, Number(headers?.["If-Match"]));
        workspace.gifts = without(workspace.gifts, id);
        syncReminders(workspace, event);
        return { id };
      }
      check(current, body.version ?? 0);
      const gift = { ...body.gift, id: current?.id ?? crypto.randomUUID(), eventId: event.id, version: (current?.version ?? 0) + 1 };
      workspace.gifts = put(workspace.gifts, gift);
      syncReminders(workspace, event);
      return gift;
    }
    case "navigation": return navigation(workspace, id, body);
    case "reminders": return reminders(workspace, method, id, body, headers);
    case "me": {
      const current = { ...defaultPreferences, version: 0, ...workspace.preferences };
      if (method === "GET") return current;
      if (id !== "preferences" || method !== "PATCH") return fail(404, "This local operation is unavailable.");
      check(current, body?.version);
      const values = body.preferences ?? {};
      if (Object.keys(values).some((key) => !preferenceKeys.includes(key))) fail(422, "Unknown setting.");
      try { new Intl.DateTimeFormat("en", { timeZone: values.timeZone }); } catch { fail(422, "Choose a valid IANA time zone."); }
      if (!Number.isInteger(values.departureMinutes) || values.departureMinutes < 1 || values.departureMinutes > 180) {
        fail(422, "Minutes before departure must be between 1 and 180.");
      }
      workspace.preferences = { ...defaultPreferences, ...values, version: current.version + 1 };
      return workspace.preferences;
    }
    case "assistant": {
      // Same shapes as backend/assistant: a session is { id, history, drafts }, and "current" may be null.
      if (id !== "sessions" || !parts[2]) return fail(404, "This local operation is unavailable.");
      let sessionId = parts[2];
      if (sessionId === "current") {
        let key;
        try { key = JSON.stringify(JSON.parse(url.searchParams.get("target") ?? "")); } catch { fail(422, "Select a planning context."); }
        sessionId = workspace.assistant.findLast((entry) => entry.targetKey === key)?.sessionId;
        if (!sessionId) return null;
      }
      const history = workspace.assistant.filter((entry) => entry.sessionId === sessionId);
      if (!history.length) fail(404, "This conversation was not found.");
      if (method === "DELETE") {
        workspace.assistant = workspace.assistant.filter((entry) => entry.sessionId !== sessionId);
        return { deleted: true };
      }
      return { id: sessionId, history, drafts: {} };
    }
    case "notifications": {
      if (method === "GET") return workspace.notices.slice(0, 50);
      const notice = owned(workspace.notices, id);
      notice.read = body.read;
      return notice;
    }
    default: return fail(404, "This local operation is unavailable.");
  }
}

/* Local demo: assistant turns go to the standalone Python agent (backend/agent), which keeps its own memory per session. */
function describeTarget(workspace, target = {}) {
  if (target.kind === "festival" || target.festivalId) {
    const festival = festivalsForYear(Number(target.year)).find((item) => item.id === target.festivalId);
    return festival ? `${festival.name} on ${festival.date}` : "";
  }
  const event = workspace.events.find((item) => item.id === target.eventId);
  return event ? `${event.name} on ${event.date}${event.venue ? " at " + event.venue : ""}` : "";
}

async function assistantTurn(owner, workspace, body, signal) {
  if (!agentUrl) fail(503, "Set NEXT_PUBLIC_AGENT_URL to the local agent (for example http://127.0.0.1:8000) to use the assistant in demo mode.");
  const context = describeTarget(workspace, body.target);
  const message = (context ? `About ${context}: ` : "") + body.message;
  let reply;
  try {
    const response = await fetch(agentUrl + "/agent/chat", {
      method: "POST", headers: { "Content-Type": "application/json" }, signal,
      body: JSON.stringify({ user_id: owner, session_id: body.sessionId, message }),
    });
    if (!response.ok) throw new Error(String(response.status));
    reply = (await response.json()).reply;
  } catch (error) {
    if (error?.name === "AbortError") throw error;
    fail(503, "The local agent did not respond. Start it with: cd backend/agent && python3 -m uvicorn app:app --port 8000");
  }
  return {
    id: body.id, sessionId: body.sessionId, targetKey: JSON.stringify(body.target ?? {}), question: body.message,
    text: reply || "The agent returned no answer.", mode: body.mode, createdAt: isoNow(),
  };
}

/* Local demo: Secret Santa exchanges are shared by every demo account in this browser, so you can play
   organiser and participants by signing in with different emails. The rules come from backend/shared/santa.mjs. */
const santaKey = "jashn-mate-local-santa";

function santaRoute(store, owner, method, parts, body) {
  const today = isoNow().slice(0, 10);
  const exchange = (id) => store.exchanges[id] ?? fail(404, "This Secret Santa was not found.");
  const byCode = (code) => exchange(codePattern.test(String(code).toUpperCase()) && store.codes[String(code).toUpperCase()]
    || fail(404, "No Secret Santa matches that code."));
  const remember = (id) => { store.members[owner] = [...new Set([...(store.members[owner] ?? []), id])]; };
  const [, second, third, fourth] = parts;
  if (!second) {
    if (method === "GET") {
      return (store.members[owner] ?? []).map((id) => store.exchanges[id]).filter(Boolean).map((doc) => summaryFor(doc, owner))
        .filter((summary) => summary.role.organiser || summary.role.participantId);
    }
    let code = newCode();
    while (store.codes[code]) code = newCode();
    const doc = createExchange(parseSanta(createSchema, body), { ownerId: owner, id: crypto.randomUUID(), code, now: isoNow() });
    store.exchanges[doc.id] = doc; store.codes[code] = doc.id; remember(doc.id);
    return viewFor(doc, owner);
  }
  if (second === "codes") {
    const doc = byCode(third);
    if (method === "GET" && !fourth) return previewOf(doc, owner, today);
    if (method === "POST" && fourth === "join") {
      const participantId = joinSanta(doc, owner, parseSanta(joinSchema, body), today);
      remember(doc.id);
      return { id: doc.id, participantId };
    }
    return fail(404, "This local operation is unavailable.");
  }
  const doc = exchange(second);
  if (method === "GET") return viewFor(doc, owner);
  if (method === "PATCH") {
    applyAction(doc, owner, parseSanta(actionSchema, body), isoNow());
    return viewFor(doc, owner);
  }
  if (method === "DELETE") {
    if (!roleOf(doc, owner).organiser) fail(403, "Only the organiser can delete this event.");
    delete store.exchanges[doc.id]; delete store.codes[doc.code];
    return { deleted: true };
  }
  return fail(404, "This local operation is unavailable.");
}

function localSantaRequest(owner, path, { method = "GET", body } = {}) {
  const parts = new URL(path, "https://local.invalid").pathname.split("/").filter(Boolean).map(decodeURIComponent);
  const run = () => {
    const store = { exchanges: {}, codes: {}, members: {}, ...JSON.parse(localStorage.getItem(santaKey) ?? "{}") };
    try {
      const result = santaRoute(store, owner, method, parts, body);
      if (method !== "GET") localStorage.setItem(santaKey, JSON.stringify(store));
      return result;
    } catch (error) {
      if (error instanceof SantaError) fail(error.status, error.message);
      throw error;
    }
  };
  return globalThis.navigator?.locks ? navigator.locks.request(santaKey, run) : run();
}

export async function localWorkspaceRequest(owner, path, options = {}) {
  if (process.env.NODE_ENV !== "development" || process.env.NEXT_PUBLIC_LOCAL_WORKSPACE !== "true" || !owner) {
    fail(403, "The local workspace is unavailable.");
  }
  const key = "jashn-mate-local-workspace:" + owner;
  if (/^\/*santa(?:\/|$|\?)/.test(path)) return localSantaRequest(owner, path, options);
  if (path.replace(/^\/+/, "").startsWith("assistant/turns")) {
    if (options.method !== "POST") fail(404, "This local operation is unavailable.");
    const read = () => ({ ...empty(), ...JSON.parse(localStorage.getItem(key) ?? "{}") });
    const entry = await assistantTurn(owner, read(), options.body, options.signal);
    const save = () => {
      const workspace = read();
      workspace.assistant = [...workspace.assistant.filter((item) => item.id !== entry.id), entry].slice(-100);
      localStorage.setItem(key, JSON.stringify(workspace));
      return entry;
    };
    return globalThis.navigator?.locks ? navigator.locks.request(key, save) : save();
  }
  const run = () => {
    options.signal?.throwIfAborted();
    const workspace = { ...empty(), ...JSON.parse(localStorage.getItem(key) ?? "{}") };
    const result = processRequest(workspace, path, options);
    if (options.method && options.method !== "GET") localStorage.setItem(key, JSON.stringify(workspace));
    return result;
  };
  return globalThis.navigator?.locks ? navigator.locks.request(key, run) : run();
}
