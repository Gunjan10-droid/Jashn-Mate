import { DeleteCommand, PutCommand, QueryCommand, TransactWriteCommand } from "@aws-sdk/lib-dynamodb";
import { database, getItem } from "./dynamo.mjs";
import { HttpError } from "./http.mjs";

export const table = process.env.WORKSPACE_TABLE;
export const workspaceKey = (userId, sk) => ({ userId, sk });
export const readRecord = (userId, sk) => getItem(table, workspaceKey(userId, sk));
export function publicRecord(row) {
  if (!row) return null;
  const { userId, sk, dueBucket, dueAt, emailAddress, ...data } = row;
  return data;
}

export async function listRecords(userId, prefix, limit) {
  let cursor;
  const rows = [];
  do {
    const result = await database.send(new QueryCommand({
      TableName: table, ConsistentRead: true, ScanIndexForward: !limit,
      KeyConditionExpression: "userId = :user AND begins_with(sk, :prefix)",
      ExpressionAttributeValues: { ":user": userId, ":prefix": prefix },
      ExclusiveStartKey: cursor, Limit: limit ? limit - rows.length : undefined,
    }));
    rows.push(...(result.Items ?? []));
    cursor = result.LastEvaluatedKey;
  } while (cursor && (!limit || rows.length < limit));
  return rows;
}

export function versionGuard(version) {
  return version
    ? { ConditionExpression: "#v = :v", ExpressionAttributeNames: { "#v": "version" }, ExpressionAttributeValues: { ":v": version } }
    : { ConditionExpression: "attribute_not_exists(sk)" };
}

export async function saveRecord(userId, sk, data, version = 0, eventId, confirmation = []) {
  const item = { ...data, ...workspaceKey(userId, sk), version: version + 1 };
  const write = { TableName: table, Item: item, ...versionGuard(version) };
  try {
    if (eventId || confirmation.length) {
      await database.send(new TransactWriteCommand({
        TransactItems: [
          ...(eventId ? [{ ConditionCheck: {
            TableName: process.env.EVENTS_TABLE, Key: { userId, sk: "EVENT#" + eventId },
            ConditionExpression: "attribute_exists(sk)",
          } }] : []),
          { Put: write },
          ...confirmation,
        ],
      }));
    } else {
      await database.send(new PutCommand(write));
    }
  } catch (error) {
    if (error.CancellationReasons?.[0]?.Code === "ConditionalCheckFailed" && eventId) {
      throw new HttpError(404, "EVENT_NOT_FOUND", "This event was not found.");
    }
    if (error.name === "ConditionalCheckFailedException"
      || error.CancellationReasons?.some(({ Code }) => Code === "ConditionalCheckFailed")) {
      throw new HttpError(409, "VERSION_CONFLICT", "This record changed. Reload and try again.");
    }
    throw error;
  }
  return publicRecord(item);
}

export async function deleteRecord(userId, sk, version) {
  try {
    await database.send(new DeleteCommand({ TableName: table, Key: workspaceKey(userId, sk), ...versionGuard(version) }));
  } catch (error) {
    if (error.name === "ConditionalCheckFailedException") {
      throw new HttpError(409, "VERSION_CONFLICT", "This record changed. Reload and try again.");
    }
    throw error;
  }
}
