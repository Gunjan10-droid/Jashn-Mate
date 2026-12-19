import { DeleteCommand } from "@aws-sdk/lib-dynamodb";
import { database, getItem } from "../shared/dynamo.mjs";
import { deleteRecord, listRecords, publicRecord, saveRecord, table, workspaceKey } from "../shared/workspace.mjs";
import { destinationOf } from "../shared/travel.mjs";
import { listEvents, updateEvent } from "../events/store.mjs";
import { defaultReminder, scheduled } from "../shared/reminder-rules.mjs";

export const reminderKey = (id) => "REMINDER#" + id;
export const eventItem = (userId, id) => getItem(process.env.EVENTS_TABLE, { userId, sk: "EVENT#" + id });
export const giftsFor = async (userId, id) => (await listRecords(userId, "GIFT#")).filter((gift) => gift.eventId === id);

export async function reconcileForEvent(userId, eventId) {
  const [event, configured, gifts] = await Promise.all([
    eventItem(userId, eventId), listRecords(userId, "REMINDER#"), giftsFor(userId, eventId),
  ]);
  const rows = configured.filter((row) => row.eventId === eventId);
  if (!event) {
    await Promise.all([...rows, ...gifts].map(({ sk, version }) => deleteRecord(userId, sk, version)));
    await database.send(new DeleteCommand({ TableName: table, Key: workspaceKey(userId, "ARRIVAL#" + eventId) }));
    return;
  }
  const desired = [
    ...(event.giftRequired && event.status === "planned" ? [defaultReminder(eventId, "gift")] : []),
    ...(Number.isFinite(event.plan?.routeMinutes) && event.status === "planned" ? [defaultReminder(eventId, "departure")] : []),
  ];
  for (const row of desired) {
    if (!rows.some(({ id }) => id === row.id)) rows.push(row);
  }
  const now = Date.now();
  for (const row of rows) {
    const next = scheduled(row, event, gifts, now);
    if (!row.version || row.scheduledFor !== next.scheduledFor) {
      // Retain opt-in metadata and version-guard changes against user edits and dispatch.
      await saveRecord(userId, reminderKey(row.id), next, row.version ?? 0, eventId);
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
    if (!userId || !eventId) continue;
    try {
      await reconcileForEvent(userId, eventId);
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
