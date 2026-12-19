import { QueryCommand, TransactWriteCommand } from "@aws-sdk/lib-dynamodb";
import { SESv2Client, SendEmailCommand } from "@aws-sdk/client-sesv2";
import { database } from "../shared/dynamo.mjs";
import { scheduled, reminderDue, reminderMessage } from "../shared/reminder-rules.mjs";
import { readRecord, saveRecord, table, workspaceKey } from "../shared/workspace.mjs";
import { eventItem, giftsFor } from "./reconcile.mjs";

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
  const [event, gifts] = await Promise.all([eventItem(row.userId, current.eventId), giftsFor(row.userId, current.eventId)]);
  const next = reminderDue(current, event, gifts, now);
  if (next !== current.dueAt) {
    await saveRecord(row.userId, row.sk, scheduled(current, event, gifts, now), current.version);
    return;
  }

  const occurrence = new Date(next).toISOString();
  const createdAt = new Date(now).toISOString();
  const id = current.id + "@" + occurrence;
  const notice = {
    ...workspaceKey(row.userId, "NOTICE#" + createdAt + "#" + id), id,
    eventId: event.id, type: current.type, message: reminderMessage(current, event),
    createdAt, read: false, version: 1, expiresAt: Math.floor(now / 1000) + 90 * 86_400,
    ...(current.emailAddress && process.env.NOTIFICATION_FROM && {
      dueBucket: "EMAIL", dueAt: now, emailAddress: current.emailAddress, emailStatus: "pending", emailAttempts: 0,
    }),
  };
  const updated = scheduled({ ...current, lastSentAt: createdAt, lastSentOccurrence: occurrence,
    version: current.version + 1 }, event, gifts, now);
  try {
    await database.send(new TransactWriteCommand({ TransactItems: [
      { ConditionCheck: { TableName: process.env.EVENTS_TABLE, Key: { userId: row.userId, sk: "EVENT#" + event.id },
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
    ...current, emailStatus: "sending", dueBucket: undefined, dueAt: undefined,
  }, current.version);
  let update;
  try {
    await ses.send(new SendEmailCommand({
      FromEmailAddress: process.env.NOTIFICATION_FROM, Destination: { ToAddresses: [current.emailAddress] },
      Content: { Simple: { Subject: { Data: "Jashn-Mate reminder" }, Body: { Text: { Data: current.message } } } },
    }));
    update = { emailStatus: "sent", emailAddress: undefined };
  } catch (error) {
    const attempts = current.emailAttempts + 1;
    const retry = attempts < 4 && ["TooManyRequestsException", "ThrottlingException"].includes(error.name);
    update = retry ? { emailStatus: "pending", emailAttempts: attempts, dueBucket: "EMAIL", dueAt: now + attempts * 60_000 }
      : { emailStatus: "delivery-unconfirmed", emailAddress: undefined };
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

export async function handler() {
  const now = Date.now();
  const [reminders, emails] = await Promise.all([due("REMINDER", now), due("EMAIL", now)]);
  const tasks = [...reminders.map((row) => () => deliver(row, now)), ...emails.map((row) => () => deliverEmail(row, now))];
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
