import { QueryCommand, TransactWriteCommand } from "@aws-sdk/lib-dynamodb";
import { SESv2Client, SendEmailCommand } from "@aws-sdk/client-sesv2";
import { database } from "../shared/dynamo.mjs";
import { scheduled, reminderDue, reminderMessage, nextWeeklyDigest } from "../shared/reminder-rules.mjs";
import { readRecord, saveRecord, table, versionGuard, workspaceKey } from "../shared/workspace.mjs";
import { listEvents } from "../events/store.mjs";
import { readPreferences } from "../profile/handler.mjs";
import { eventItem, giftsFor, festivalReminderContext } from "./reconcile.mjs";

const ses = new SESv2Client({ region: process.env.NOTIFICATION_SES_REGION || process.env.AWS_REGION });

async function due(bucket, now) {
  const result = await database.send(new QueryCommand({
    TableName: table, IndexName: "DueIndex", Limit: 80,
    KeyConditionExpression: "dueBucket = :bucket AND dueAt <= :now",
    ExpressionAttributeValues: { ":bucket": bucket, ":now": now },
  }));
  return result.Items ?? [];
}

async function deliver(row, now) {
  const current = await readRecord(row.userId, row.sk);
  if (!current || current.dueBucket !== "REMINDER" || current.dueAt > now) return;
  const [event, gifts, preferences] = current.festivalKey
    ? await festivalReminderContext(row.userId, current.festivalKey).then((context) => [context.event, context.gifts, context.preferences])
    : await Promise.all([eventItem(row.userId, current.eventId), giftsFor(row.userId, current.eventId), readPreferences(row.userId)]);
  const next = reminderDue(current, event, gifts, now, preferences);
  if (next !== current.dueAt) {
    await saveRecord(row.userId, row.sk, scheduled(current, event, gifts, now, preferences), current.version);
    return;
  }

  const occurrence = new Date(next).toISOString();
  const createdAt = new Date(now).toISOString();
  const id = current.id + "@" + occurrence;
  const notice = {
    ...workspaceKey(row.userId, "NOTICE#" + createdAt + "#" + id), id,
    eventId: current.festivalKey ? null : event.id, type: current.type, message: reminderMessage(current, event, preferences),
    createdAt, read: false, version: 1, expiresAt: Math.floor(now / 1000) + 90 * 86_400,
    ...(current.emailAddress && process.env.NOTIFICATION_FROM && {
      dueBucket: "EMAIL", dueAt: now, emailAddress: current.emailAddress, emailStatus: "pending", emailAttempts: 0,
    }),
  };
  const updated = scheduled({ ...current, lastSentAt: createdAt, lastSentOccurrence: occurrence,
    version: current.version + 1 }, event, gifts, now, preferences);
  try {
    await database.send(new TransactWriteCommand({ TransactItems: [
      { ConditionCheck: { TableName: current.festivalKey ? table : process.env.EVENTS_TABLE,
        Key: { userId: row.userId, sk: current.festivalKey ?? "EVENT#" + event.id },
        ConditionExpression: "#v = :v", ExpressionAttributeNames: { "#v": "version" }, ExpressionAttributeValues: { ":v": event.version } } },
      { Put: { TableName: table, Item: updated, ConditionExpression: "#v = :v",
        ExpressionAttributeNames: { "#v": "version" }, ExpressionAttributeValues: { ":v": current.version } } },
      { Put: { TableName: table, Item: notice, ConditionExpression: "attribute_not_exists(sk)" } },
    ] }));
  } catch (error) {
    if (error.name !== "TransactionCanceledException" || !error.CancellationReasons?.some(({ Code }) => Code === "ConditionalCheckFailed")) throw error;
  }
}

async function deliverEmail(row, now) {
  const current = await readRecord(row.userId, row.sk);
  if (!current || current.emailStatus !== "pending" || current.dueAt > now) return;
  const claimed = await saveRecord(row.userId, row.sk, {
    ...current, emailStatus: "sending", dueBucket: "EMAIL-LEASE", dueAt: now + 120_000,
  }, current.version);
  let update;
  try {
    await ses.send(new SendEmailCommand({
      FromEmailAddress: process.env.NOTIFICATION_FROM, Destination: { ToAddresses: [current.emailAddress] },
      Content: { Simple: { Subject: { Data: "Jashn-Mate reminder" }, Body: { Text: { Data: current.message } } } },
    }));
    update = { emailStatus: "sent", emailAddress: undefined, dueBucket: undefined, dueAt: undefined };
  } catch (error) {
    const attempts = current.emailAttempts + 1;
    const retry = attempts < 4 && ["TooManyRequestsException", "ThrottlingException"].includes(error.name);
    update = retry ? { emailStatus: "pending", emailAttempts: attempts, dueBucket: "EMAIL", dueAt: now + attempts * 60_000 }
      : { emailStatus: error.name === "MessageRejected" ? "rejected" : "delivery-unconfirmed",
        emailAddress: undefined, dueBucket: undefined, dueAt: undefined };
  }
  for (let attempt = 0; attempt < 2; attempt++) {
    const latest = await readRecord(row.userId, row.sk);
    if (!latest || latest.emailStatus !== "sending" || latest.version < claimed.version) return;
    try {
      await saveRecord(row.userId, row.sk, { ...latest, ...update }, latest.version);
      return;
    } catch (error) {
      if (error.code !== "VERSION_CONFLICT") throw error;
    }
  }
}

async function expireEmailLease(row, now) {
  const current = await readRecord(row.userId, row.sk);
  if (current?.emailStatus !== "sending" || current.dueAt > now) return;
  await saveRecord(row.userId, row.sk, { ...current, emailStatus: "delivery-unconfirmed",
    emailAddress: undefined, dueBucket: undefined, dueAt: undefined }, current.version);
}

async function deliverDigest(row, now) {
  const current = await readRecord(row.userId, row.sk);
  if (current?.dueBucket !== "DIGEST" || current.dueAt > now) return;
  const horizon = now + 7 * 86_400_000;
  const events = (await listEvents(row.userId)).filter((event) =>
    event.status === "planned" && Date.parse(event.startsAt) >= now && Date.parse(event.startsAt) < horizon);
  const date = new Date(now).toISOString();
  const id = "weekly-" + current.dueAt;
  const notice = { ...workspaceKey(row.userId, "NOTICE#" + date + "#" + id), id, eventId: null, type: "weekly",
    message: events.length ? events.length + " upcoming events: " + events.slice(0, 8).map(({ name }) => name).join(", ")
      : "You have no upcoming events in the next seven days.",
    createdAt: date, read: false, version: 1, expiresAt: Math.floor(now / 1000) + 90 * 86_400 };
  await saveRecord(row.userId, row.sk, { ...current, dueAt: nextWeeklyDigest(now, current.timeZone) }, current.version,
    undefined, [{ Put: { TableName: table, Item: notice, ...versionGuard(0) } }]);
}

export async function handler() {
  const now = Date.now();
  const [reminders, emails, leases, digests] = await Promise.all(["REMINDER", "EMAIL", "EMAIL-LEASE", "DIGEST"].map((kind) => due(kind, now)));
  const tasks = [...reminders.map((row) => () => deliver(row, now)), ...emails.map((row) => () => deliverEmail(row, now)),
    ...leases.map((row) => () => expireEmailLease(row, now)), ...digests.map((row) => () => deliverDigest(row, now))];
  let failed = false;
  for (let index = 0; index < tasks.length; index += 8) {
    const results = await Promise.allSettled(tasks.slice(index, index + 8).map((run) => run()));
    for (const result of results) {
      if (result.status === "rejected" && result.reason.code !== "VERSION_CONFLICT") {
        failed = true;
        console.error("Notification dispatch failed", result.reason.name);
      }
    }
  }
  if (failed) throw new Error("One or more notification deliveries require a retry.");
}
