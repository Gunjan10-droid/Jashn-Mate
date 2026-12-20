import { DeleteCommand } from "@aws-sdk/lib-dynamodb";
import { database, getItem } from "../shared/dynamo.mjs";
import { deleteRecord, listRecords, publicRecord, saveRecord, table, workspaceKey } from "../shared/workspace.mjs";
import { departureInstant, destinationOf, eventInstant } from "../shared/travel.mjs";
import { listEvents, updateEvent } from "../events/store.mjs";
import { festivalsForYear } from "../shared/calendar.mjs";
import { preferencesKey, readPreferences } from "../profile/handler.mjs";
import { defaultReminder, scheduled } from "../shared/reminder-rules.mjs";

export const reminderKey = (id) => "REMINDER#" + id;
export const eventItem = (userId, id) => getItem(process.env.EVENTS_TABLE, { userId, sk: "EVENT#" + id });
export const giftsFor = async (userId, id) => (await listRecords(userId, "GIFT#")).filter((gift) => gift.eventId === id);

export async function reconcileForEvent(userId, eventId, account) {
  const [event, configured, gifts, preferences] = account ? [account.event, account.rows, account.gifts, account.preferences] : await Promise.all([
    eventItem(userId, eventId), listRecords(userId, "REMINDER#"), giftsFor(userId, eventId), readPreferences(userId),
  ]);
  const rows = configured.filter((row) => row.eventId === eventId);
  if (!event) {
    await Promise.all([...rows, ...gifts].map(({ sk, version }) => deleteRecord(userId, sk, version)));
    await database.send(new DeleteCommand({ TableName: table, Key: workspaceKey(userId, "ARRIVAL#" + eventId) }));
    return;
  }
  const desired = [
    ...(event.giftRequired && preferences.giftReminders && event.status === "planned" ? [defaultReminder(eventId, "gift")] : []),
    ...(preferences.departureReminders && departureInstant(event) && event.status === "planned" ? [{ ...defaultReminder(eventId, "departure"), departureMinutes: preferences.departureMinutes }] : []),
    ...(event.status === "planned" && preferences.dayBefore ? [{ ...defaultReminder(eventId, "event"), id: "pre-day-" + eventId }] : []),
    ...(event.status === "planned" && preferences.eventDay ? [{ ...defaultReminder(eventId, "event"), id: "event-day-" + eventId, preset: "event-day" }] : []),
  ];
  for (const row of desired) {
    if (!rows.some(({ id }) => id === row.id)) rows.push(row);
  }
  const now = Date.now();
  for (const row of rows) {
    const next = scheduled(row, event, gifts, now, preferences);
    if (!row.version || row.scheduledFor !== next.scheduledFor) {
      // Retain opt-in metadata and version-guard changes against user edits and dispatch.
      await saveRecord(userId, reminderKey(row.id), next, row.version ?? 0, eventId);
    }
  }
}

export async function festivalReminderContext(userId, key) {
  const [plan, gifts, preferences] = await Promise.all([
    getItem(table, workspaceKey(userId, key)),
    listRecords(userId, "GIFT#"),
    readPreferences(userId),
  ]);
  const festival = plan && festivalsForYear(plan.year).find(({ id }) => id === plan.festivalId);
  const event = festival ? { id: key, name: festival.name, date: festival.date, version: plan.version,
    status: plan.status === "completed" ? "completed" : "planned", timeZone: preferences.timeZone,
    giftRequired: Boolean(plan.giftRequired && preferences.giftReminders),
    startTime: plan.attendanceTime,
    plan: { attendanceTime: plan.attendanceTime, departureTime: plan.departureTime, attendanceStatus: plan.attendanceStatus },
    startsAt: eventInstant(festival.date, plan.attendanceTime || "23:59", preferences.timeZone) } : null;
  return { event, gifts: gifts.filter(({ festivalKey }) => festivalKey === key), preferences };
}

async function reconcileFestival(userId, key) {
  const { event, gifts, preferences } = await festivalReminderContext(userId, key);
  const types = [
    ["gift", "gift", event?.giftRequired],
    ["departure", "departure", event?.startTime && departureInstant(event) && preferences.departureReminders],
    ["pre-day", "event", event?.startTime && preferences.dayBefore],
    ["event-day", "event", event?.startTime && preferences.eventDay],
  ];
  for (const [tag, type, enabled] of types) {
    const id = "festival-" + tag + "-" + key;
    const old = await getItem(table, workspaceKey(userId, reminderKey(id)));
    if (!old && (!enabled || event.status !== "planned")) continue;
    const entry = old ?? { ...defaultReminder(null, type), id, festivalKey: key, preset: tag === "event-day" ? "event-day" : "day" };
    const eligible = event && (type === "gift" || event.startTime) ? event : null;
    const next = scheduled(entry, eligible, gifts, Date.now(), preferences);
    if (!old || old.scheduledFor !== next.scheduledFor) {
      await saveRecord(userId, reminderKey(id), next, old?.version ?? 0);
    }
  }
}

export async function streamHandler({ Records }) {
  const failures = [];
  for (const message of Records ?? []) {
    const userId = message.dynamodb?.Keys?.userId?.S;
    const key = message.dynamodb?.Keys?.sk?.S;
    const eventId = key?.startsWith("EVENT#") ? key.slice(6)
      : message.dynamodb?.NewImage?.eventId?.S ?? message.dynamodb?.OldImage?.eventId?.S;
    const festivalKey = key?.startsWith("FESTIVAL#") ? key
      : message.dynamodb?.NewImage?.festivalKey?.S ?? message.dynamodb?.OldImage?.festivalKey?.S;
    if (!userId || (!eventId && !festivalKey && key !== preferencesKey)) continue;
    try {
      if (key === preferencesKey) {
        const [events, rows, gifts, preferences, festivals] = await Promise.all([
          listEvents(userId), listRecords(userId, "REMINDER#"), listRecords(userId, "GIFT#"),
          readPreferences(userId), listRecords(userId, "FESTIVAL#"),
        ]);
        for (const event of events.filter(({ status }) => status === "planned")) {
          await reconcileForEvent(userId, event.id, { event, rows, gifts: gifts.filter(({ eventId }) => eventId === event.id), preferences });
        }
        for (const plan of festivals) await reconcileFestival(userId, plan.sk);
        continue;
      }
      if (eventId) await reconcileForEvent(userId, eventId);
      if (festivalKey) await reconcileFestival(userId, festivalKey);
      const afterGift = message.dynamodb.NewImage;
      const priorGift = message.dynamodb.OldImage;
      if (key.startsWith("GIFT#") && afterGift?.status?.S === "purchased" && priorGift?.status?.S !== "purchased") {
        const event = eventId ? await eventItem(userId, eventId) : (await festivalReminderContext(userId, festivalKey)).event;
        const date = afterGift.updatedAt?.S;
        const id = "purchase-" + key.slice(5) + "-" + message.dynamodb.SequenceNumber;
        if (event && date) {
          try {
            await saveRecord(userId, "NOTICE#" + date + "#" + id, {
              id, eventId, type: "purchase", message: "Gift purchased for " + event.name + ".", createdAt: date,
              read: false, expiresAt: Math.floor(Date.parse(date) / 1000) + 90 * 86_400,
            });
          } catch (error) {
            if (error.code !== "VERSION_CONFLICT") throw error;
          }
        }
      }
      if (key.startsWith("EVENT#")) {
        const before = message.dynamodb.OldImage;
        const after = message.dynamodb.NewImage;
        const destinationChanged = !after || ["address", "venue", "status"].some((field) => before?.[field]?.S !== after[field]?.S)
          || before?.plan?.M?.destination?.S !== after.plan?.M?.destination?.S;
        if (destinationChanged) {
          const previous = await eventItem(userId, eventId);
          const links = (await listEvents(userId)).filter((event) => event.plan?.routeFromEventId === eventId);
          for (const event of links) {
            if (!previous || previous.status === "cancelled"
              || destinationOf(previous).slice(0, 500) !== event.plan.routeFromDestination) {
              await updateEvent(userId, event.id, {
                version: event.version, giftRequired: event.giftRequired,
                plan: { ...event.plan, routeMinutes: null, routeDestination: null, routeFromEventId: null, routeFromDestination: null },
              });
            }
          }
        }
      }
    } catch (error) {
      console.error("Reminder reconciliation failed", error.name, error.code);
      failures.push({ itemIdentifier: message.dynamodb.SequenceNumber });
    }
  }
  return { batchItemFailures: failures };
}

export const reminderView = (row) => publicRecord(row);
