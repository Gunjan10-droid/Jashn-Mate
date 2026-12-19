import { z } from "zod";
import { ApiError } from "@/lib/api";
import { workspaceRequest } from "@/services/workspace";

const count = z.int().nonnegative();
const timestamp = z.iso.datetime({ offset: true });
const dashboardSchema = z.object({
  statistics: z.object({
    totalEvents: count, upcomingEvents: count, completedEvents: count, pendingEvents: count,
  }).refine((stats) => Math.max(stats.upcomingEvents, stats.completedEvents, stats.pendingEvents) <= stats.totalEvents),
  upcomingEvents: z.array(z.object({
    id: z.string().min(1), name: z.string().min(1), category: z.string().min(1),
    startsAt: timestamp, venue: z.string().nullable(), giftRequired: z.boolean().nullable(), status: z.enum(["planned", "pending"]),
  })),
  nextFestival: z.object({ name: z.string().min(1), date: z.iso.date() }).nullable(),
  gifts: z.object({ required: count, purchased: count, planned: count.optional() })
    .refine(({ purchased, required }) => purchased <= required).nullable(),
  recentActivity: z.array(z.object({
    id: z.string().min(1),
    type: z.enum(["event.created", "event.updated", "event.completed", "event.cancelled", "event.deleted", "plan.created", "plan.updated", "gift.purchased", "reminder.sent"]),
    title: z.string().min(1), occurredAt: timestamp,
  })),
  plannedFestivalActivities: count.optional(),
  upcomingReminders: z.array(z.object({
    id: z.string().min(1), type: z.enum(["event", "gift", "departure"]), title: z.string(), scheduledFor: timestamp,
  })).optional(),
}).refine(({ statistics, upcomingEvents }) => upcomingEvents.length <= statistics.upcomingEvents);

export async function getDashboard({ signal } = {}) {
  const result = dashboardSchema.safeParse(await workspaceRequest("/dashboard", { signal }));
  if (!result.success) {
    throw new ApiError("response", "The dashboard response does not match its contract.", { cause: result.error });
  }
  const data = result.data;
  return {
    ...data, gifts: data.gifts ? { ...data.gifts, pending: data.gifts.required - data.gifts.purchased } : null,
    upcomingEvents: [...data.upcomingEvents].sort((a, b) => Date.parse(a.startsAt) - Date.parse(b.startsAt)),
    recentActivity: [...data.recentActivity].sort((a, b) => Date.parse(b.occurredAt) - Date.parse(a.occurredAt)),
  };
}
