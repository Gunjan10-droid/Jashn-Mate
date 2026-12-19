import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import { DynamoDBDocumentClient, GetCommand } from "@aws-sdk/lib-dynamodb";

export const database = DynamoDBDocumentClient.from(new DynamoDBClient({}), {
  marshallOptions: { removeUndefinedValues: true },
});

export async function getItem(table, key) {
  const result = await database.send(new GetCommand({ TableName: table, Key: key, ConsistentRead: true }));
  return result.Item ?? null;
}
