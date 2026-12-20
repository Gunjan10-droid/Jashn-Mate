import { PutCommand, UpdateCommand } from "@aws-sdk/lib-dynamodb";
import { database, getItem } from "../shared/dynamo.mjs";
import { HttpError } from "../shared/http.mjs";

const table = process.env.JOBS_TABLE;
const jobKey = (userId, id) => ({ userId, id });

export const deadline = () => Date.now() + 30 * 60_000;
export const retention = () => Math.floor(Date.now() / 1000) + 86_400;

export async function readJob(userId, id) {
  const item = await getItem(table, jobKey(userId, id));
  if (!item || item.expiresAt <= Date.now() / 1000) {
    throw new HttpError(404, "EXTRACTION_NOT_FOUND", "This extraction request was not found.");
  }
  return item;
}

export async function putJob(job) {
  await database.send(new PutCommand({
    TableName: table, Item: job, ConditionExpression: "attribute_not_exists(id)",
  }));
}

export async function updateJob(userId, id, fields, expectedStatus, dropText = false) {
  const names = { "#current": "status" };
  const values = { ":current": expectedStatus };
  const updates = Object.entries(fields).map(([key, value], index) => {
    names["#v" + index] = key;
    values[":v" + index] = value;
    return "#v" + index + " = :v" + index;
  });
  if (dropText) names["#text"] = "text";
  try {
    const result = await database.send(new UpdateCommand({
      TableName: table, Key: jobKey(userId, id),
      UpdateExpression: "SET " + updates.join(", ") + (dropText ? " REMOVE #text" : ""),
      ConditionExpression: "#current = :current",
      ExpressionAttributeNames: names, ExpressionAttributeValues: values,
      ReturnValues: "ALL_NEW",
    }));
    return result.Attributes;
  } catch (error) {
    if (error.name === "ConditionalCheckFailedException") return readJob(userId, id);
    throw error;
  }
}

export function publicJob(job) {
  if (["queued", "processing"].includes(job.status) && job.deadlineAt <= Date.now()) {
    return { id: job.id, sourceType: job.sourceType, status: "failed", code: "EXTRACTION_TIMEOUT", message: "Processing timed out. Try a smaller file or enter the details manually." };
  }
  return {
    id: job.id, status: job.status, sourceType: job.sourceType,
    ...(job.code && { code: job.code }),
    ...(job.result && { result: job.result }),
    ...(job.message && { message: job.message }),
  };
}
