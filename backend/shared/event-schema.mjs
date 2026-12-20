import { z } from "zod";
import { travelFields } from "./workspace-schema.mjs";

const text = (max) => z.string().trim().max(max);
const requiredText = (max) => text(max).min(1);
export const time = z.iso.time({ precision: -1 });
export const sourceType = z.enum(["manual", "text", "audio", "image", "pdf"]);
export const status = z.enum(["planned", "completed", "cancelled"]);

const fields = {
  name: requiredText(160),
  category: requiredText(80),
  hostName: text(120),
  relationship: text(80),
  date: z.iso.date(),
  startTime: time,
  endTime: time.nullable(),
  venue: text(160),
  address: text(500),
  pickup: text(500).optional(),
  description: text(3000),
  giftRequired: z.boolean().nullable(),
};

export const extractedFields = Object.keys(fields);
export function normalizeExtraction(source) {
  const result = z.record(z.string(), z.unknown()).parse(source);
  return Object.fromEntries(Object.entries(fields).map(([key, schema]) => {
    const parsed = schema.nullable().safeParse(result[key] ?? null);
    return [key, parsed.success && parsed.data !== "" ? parsed.data : null];
  }));
}

const tz = requiredText(80).refine((value) => {
  if (!/^[A-Za-z][A-Za-z0-9_+/-]*$/.test(value)) return false;
  try {
    new Intl.DateTimeFormat("en", { timeZone: value });
    return true;
  } catch {
    return false;
  }
}, "Choose a valid time zone.");

export const eventFields = z.strictObject({ ...fields, timeZone: tz }).refine(
  ({ startTime, endTime }) => !endTime || endTime > startTime,
  { path: ["endTime"], message: "End time must be after start time on the event date." },
);

export const eventVersion = z.int().positive();
export const createEvent = z.strictObject({
  event: eventFields,
  requestId: z.uuid(),
  sourceType,
});
export const editEvent = z.strictObject({
  event: eventFields.optional(),
  status: status.optional(),
  version: eventVersion,
}).refine(({ event, status: nextStatus }) => event || nextStatus, "Supply event details or a status.");

export const editPlan = z.strictObject({
  version: eventVersion,
  giftRequired: z.boolean().nullable(),
  plan: z.strictObject({
    ...travelFields,
    attendanceTime: time.nullable(),
    activities: z.array(requiredText(120)).max(20),
    notes: text(3000),
    checklist: z.array(z.strictObject({
      id: z.uuid(),
      label: requiredText(160),
      done: z.boolean(),
    })).max(30).refine((items) => new Set(items.map(({ id }) => id)).size === items.length),
  }),
});

export { eventInstant } from "./travel.mjs";
