import { z } from "zod";

export const shortText = z.string().trim().max(160);
export const address = z.string().trim().max(500);
export const notes = z.string().trim().max(3000);
export const money = z.number().finite().min(0).max(10_000_000).nullable();
export const yearSchema = z.coerce.number().int().min(1900).max(2100);
export const idSchema = z.uuid();
export const coordinates = z.tuple([z.number().min(-180).max(180), z.number().min(-90).max(90)]);
export const travelMode = z.enum(["Car", "Pedestrian", "Scooter", "Truck"]);
export const travelFields = {
  departureTime: z.iso.time({ precision: -1 }).nullable().optional(),
  pickup: address.optional(),
  destination: address.optional(),
  travelMode: travelMode.optional(),
  bufferMinutes: z.int().min(0).max(180).optional(),
  routeMinutes: z.int().min(0).max(1440).nullable().optional(),
  routeDestination: coordinates.nullable().optional(),
  routeFromEventId: idSchema.nullable().optional(),
  routeFromDestination: address.nullable().optional(),
  budget: money.optional(),
  attendanceStatus: z.enum(["undecided", "attending", "attended", "skipping"]).optional(),
  completionStatus: z.enum(["pending", "completed"]).optional(),
};

export const festivalPlanSchema = z.strictObject({
  version: z.int().nonnegative(),
  notes,
  activities: z.array(shortText.min(1)).max(20),
  shopping: z.array(shortText.min(1)).max(20),
  places: z.array(shortText.min(1)).max(20),
  destinations: z.array(address.min(1)).max(12),
  budget: money,
  status: z.enum(["draft", "planned", "completed"]),
  giftRequired: z.boolean().optional(),
  attendanceTime: z.iso.time({ precision: -1 }).nullable().optional(),
  departureTime: travelFields.departureTime,
  attendanceStatus: travelFields.attendanceStatus,
  pickup: travelFields.pickup,
  destination: travelFields.destination,
}).refine(({ attendanceTime, departureTime }) => !departureTime || (attendanceTime && departureTime < attendanceTime), {
  path: ["departureTime"], message: "Choose a departure time before attendance.",
});
