import { z } from "zod";
import { getUser } from "@/lib/auth";
import { getConnectedSession } from "@/lib/event-session";

const key = "jashn-mate-assistant-handoff";
export const assistantChange = "jashn-mate-assistant-change";
const short = z.string().trim().max(160);
const address = z.string().trim().max(500);
const notes = z.string().trim().max(3000);
const activities = z.array(short.min(1)).max(20);
const budget = z.number().min(0).max(10_000_000).nullable();
const clock = z.iso.time({ precision: -1 }).nullable();
const defined = (value) => Object.values(value).some((entry) => entry !== undefined);

const eventPlan = z.strictObject({
  attendanceTime: clock.optional(), activities: activities.optional(), notes: notes.optional(),
  giftRequired: z.boolean().nullable().optional(), destination: address.optional(),
}).refine(defined);
const festivalPlan = z.strictObject({
  notes: notes.optional(), activities: activities.optional(), shopping: activities.optional(), places: activities.optional(),
  destinations: z.array(address.min(1)).max(12).optional(), budget: budget.optional(),
}).refine(defined);
const gift = z.strictObject({
  name: short.optional(), category: short.optional(), plannedBudget: budget.optional(),
  preference: z.enum(["undecided", "online", "in-store"]).optional(), store: short.optional(),
  deadline: z.iso.date().nullable().optional(), notes: notes.optional(),
}).refine(defined);
const scheduleItem = z.strictObject({
  id: z.uuid(), plan: eventPlan,
});
export const assistantOutput = z.discriminatedUnion("kind", [
  z.strictObject({ kind: z.literal("event"), value: eventPlan }),
  z.strictObject({ kind: z.literal("festival"), value: festivalPlan }),
  z.strictObject({ kind: z.literal("gift"), value: gift }),
  z.strictObject({ kind: z.literal("schedule"), value: z.array(scheduleItem).min(1).max(20)
    .refine((items) => new Set(items.map(({ id }) => id)).size === items.length) }),
]);

const requestContext = {
  festival: z.object({ name: short, id: short, date: z.iso.date(), theme: short }),
  event: z.object({
    name: short, date: z.iso.date(), timeZone: short, startTime: clock, endTime: clock, category: short,
    venue: short, giftRequired: z.boolean().nullable(), sameDay: z.array(z.object({
      id: z.uuid(), name: short, startTime: clock, endTime: clock, attendanceTime: clock.optional(),
    })).max(20),
  }),
  gift: z.object({ event: short, date: z.iso.date(), recipient: short, relationship: short,
    budget: budget.optional(), deadline: z.iso.date().nullable() }),
};

function owner() {
  const connected = getConnectedSession()?.user?.sub;
  const demo = getUser()?.email;
  return connected ? "account:" + connected : demo ? "demo:" + demo : null;
}

function save(state) {
  sessionStorage.setItem(key, JSON.stringify(state));
  window.dispatchEvent(new Event(assistantChange));
}

function state() {
  if (typeof window === "undefined") return null;
  try {
    const stored = JSON.parse(sessionStorage.getItem(key));
    return stored && stored.owner === owner() && stored.expiresAt > Date.now() ? stored : null;
  } catch {
    return null;
  }
}

export function prepareAssistantRequest(kind, target, context, returnTo) {
  const account = owner();
  if (!account || !Object.hasOwn(requestContext, kind) || !returnTo.startsWith("/dashboard/")) {
    throw new Error("This assistant request is unavailable.");
  }
  const request = { id: crypto.randomUUID(), kind, target, context: requestContext[kind].parse(context), returnTo };
  save({ owner: account, expiresAt: Date.now() + 30 * 60_000, request, acknowledged: [] });
  return request;
}

export function getAssistantRequest() {
  return state()?.request ?? null;
}

export function publishAssistantSuggestion(requestId, value) {
  const stored = state();
  if (!stored || stored.request.id !== requestId) throw new Error("The assistant request expired.");
  const output = assistantOutput.parse(value);
  if (output.kind === "schedule" && stored.request.kind === "event") {
    const allowed = new Set([stored.request.target, ...stored.request.context.sameDay.map(({ id }) => id)]);
    if (output.value.some(({ id }) => !allowed.has(id))) throw new Error("The schedule contains an event outside the request.");
  } else if (stored.request.kind !== output.kind) {
    throw new Error("The suggestion does not match the request.");
  }
  save({ ...stored, output, acknowledged: [] });
  return stored.request.returnTo;
}

export function assistantSuggestionSnapshot() {
  const stored = state();
  return stored?.output ? JSON.stringify({
    request: { kind: stored.request.kind, target: stored.request.target },
    output: stored.output, acknowledged: stored.acknowledged,
  }) : "";
}

export function acknowledgeSuggestion(target) {
  const stored = state();
  if (stored) save({ ...stored, acknowledged: [...stored.acknowledged, target] });
}
