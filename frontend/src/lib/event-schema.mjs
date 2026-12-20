import { z } from "zod";

const text = (max) => z.string().trim().max(max);
const clockTime = z.iso.time({ precision: -1 });

export const eventFields = z.object({
  name: text(160).min(1, "Enter an event name."),
  category: text(80).min(1, "Enter an event category."),
  hostName: text(120),
  relationship: text(80),
  date: z.iso.date({ error: "Choose an event date." }),
  startTime: z.iso.time({ precision: -1, error: "Choose a start time." }),
  endTime: clockTime.nullable(),
  timeZone: text(80).min(1),
  venue: text(160),
  address: text(500),
  pickup: text(500).optional(),
  description: text(3000),
  giftRequired: z.boolean().nullable(),
}).refine(({ startTime, endTime }) => !endTime || endTime > startTime, {
  path: ["endTime"], message: "End time must be after start time on the same date.",
});

export const planFields = z.object({
  departureTime: z.iso.time({ precision: -1 }).nullable().optional(),
  pickup: text(500).optional(), destination: text(500).optional(),
  travelMode: z.enum(["Car", "Pedestrian", "Scooter", "Truck"]).optional(),
  bufferMinutes: z.int().min(0).max(180).optional(),
  routeMinutes: z.int().min(0).max(1440).nullable().optional(),
  routeDestination: z.tuple([z.number().min(-180).max(180), z.number().min(-90).max(90)]).nullable().optional(),
  routeFromEventId: z.uuid().nullable().optional(),
  routeFromDestination: text(500).nullable().optional(),
  budget: z.number().min(0).max(10_000_000).nullable().optional(),
  attendanceStatus: z.enum(["undecided", "attending", "attended", "skipping"]).optional(),
  completionStatus: z.enum(["pending", "completed"]).optional(),
  attendanceTime: clockTime.nullable(),
  activities: z.array(text(120).min(1)).max(20),
  notes: text(3000),
  checklist: z.array(z.object({ id: z.uuid(), label: text(160).min(1), done: z.boolean() })).max(30),
});

export const emptyEvent = {
  name: "", category: "", hostName: "", relationship: "", date: "", startTime: "",
  endTime: null, timeZone: "", venue: "", address: "", pickup: "", description: "", giftRequired: null,
};

export const emptyPlan = { attendanceTime: null, activities: [], notes: "", checklist: [] };
