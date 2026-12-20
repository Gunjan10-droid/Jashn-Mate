import { festivalsForYear } from "./calendar.mjs";
import { giftStats } from "./gift-stats.mjs";

export function summarizeEvents(events, activity, now = new Date().toISOString(), workspace = null) {
  const upcoming = events.filter((event) => event.status === "planned" && event.startsAt >= now);
  const extras = workspace?.notices.filter(({ type }) => type !== "arrival").map(({ id, message, createdAt }) => ({
    id, type: id.startsWith("purchase-") ? "gift.purchased" : "reminder.sent", title: message, occurredAt: createdAt,
  })) ?? [];
  return {
    statistics: {
      totalEvents: events.length,
      upcomingEvents: upcoming.length,
      completedEvents: events.filter((event) => event.status === "completed").length,
      pendingEvents: events.filter((event) => event.status === "planned" && !event.plan).length,
    },
    upcomingEvents: upcoming.slice(0, 8).map(({ id, name, category, startsAt, venue, giftRequired, plan }) => ({
      id, name, category, startsAt, venue: venue || null, giftRequired, status: plan ? "planned" : "pending",
    })),
    nextFestival: null,
    gifts: workspace ? giftStats([...events, ...workspace.plans.flatMap((plan) => {
      const festival = festivalsForYear(plan.year).find(({ id }) => id === plan.festivalId);
      return festival ? [{ id: plan.sk, giftRequired: plan.giftRequired, status: plan.status === "completed" ? "completed" : "planned",
        startsAt: festival.date + "T23:59:59.000Z" }] : [];
    })], workspace.gifts, now) : null,
    recentActivity: [...activity, ...extras].sort((a, b) => b.occurredAt.localeCompare(a.occurredAt)).slice(0, 8),
    plannedFestivalActivities: workspace?.plans.reduce((total, plan) => total + (plan.activities?.length ?? 0), 0) ?? 0,
    upcomingReminders: workspace?.reminders.filter((item) => item.enabled && item.scheduledFor >= now)
      .sort((a, b) => a.scheduledFor.localeCompare(b.scheduledFor)).slice(0, 5)
      .map(({ id, type, eventId, scheduledFor }) => ({ id, type, scheduledFor,
        title: events.find((event) => event.id === eventId)?.name ?? "Celebration gift" })) ?? [],
  };
}
