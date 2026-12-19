import { getNextFestival, localDateKey } from "@/lib/dashboard-dates";

export function getDashboardFixture(now = new Date()) {
  const relativeDate = (offset, hour) => new Date(
    now.getFullYear(), now.getMonth(), now.getDate() + offset, hour,
  ).toISOString();

  const events = [
    { id: "winter-dinner", name: "Winter dinner with friends", category: "Celebration", startsAt: relativeDate(3, 19), venue: "Cedar House", giftRequired: true, status: "planned" },
    { id: "family-brunch", name: "Family brunch", category: "Family", startsAt: relativeDate(8, 11), venue: "The Garden Room", giftRequired: false, status: "pending" },
    { id: "gift-exchange", name: "Neighbourhood gift exchange", category: "Gift exchange", startsAt: relativeDate(12, 17), venue: null, giftRequired: true, status: "pending" },
    { id: "birthday", name: "Birthday dinner", category: "Birthday", startsAt: relativeDate(-2, 20), venue: null, giftRequired: true, status: "completed" },
    { id: "reunion", name: "Family reunion", category: "Family", startsAt: relativeDate(-6, 14), venue: null, giftRequired: false, status: "completed" },
  ];
  const gifts = [
    { eventId: "winter-dinner", purchased: true },
    { eventId: "gift-exchange", purchased: false },
    { eventId: "gift-exchange", purchased: false },
  ];

  const upcomingEvents = events.filter((event) =>
    Date.parse(event.startsAt) >= now.getTime() && !["completed", "cancelled"].includes(event.status));
  const purchased = gifts.filter((gift) => gift.purchased).length;

  return {
    statistics: {
      totalEvents: events.length,
      upcomingEvents: upcomingEvents.length,
      completedEvents: events.filter((event) => event.status === "completed").length,
      pendingEvents: events.filter((event) => event.status === "pending").length,
    },
    upcomingEvents,
    nextFestival: getNextFestival(localDateKey(now)),
    gifts: { required: gifts.length, purchased },
    recentActivity: [
      { id: "created-gift-exchange", type: "event.created", title: "Neighbourhood gift exchange", occurredAt: relativeDate(-1, 14) },
      { id: "completed-birthday", type: "event.completed", title: "Birthday dinner", occurredAt: relativeDate(-2, 22) },
      { id: "updated-dinner", type: "event.updated", title: "Winter dinner with friends", occurredAt: relativeDate(-3, 10) },
    ],
  };
}
