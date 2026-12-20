import { randomUUID } from "node:crypto";
import { DeleteCommand, TransactWriteCommand } from "@aws-sdk/lib-dynamodb";
import { database } from "../shared/dynamo.mjs";
import { authenticated, bodyOf, HttpError, success } from "../shared/http.mjs";
import {
  actionSchema, applyAction, codePattern, createExchange, createSchema, join as joinParticipant, joinSchema, newCode,
  parse, previewOf, roleOf, SantaError, summaryFor, viewFor,
} from "../shared/santa.mjs";
import { listRecords, publicRecord, readRecord, saveRecord, table, versionGuard, workspaceKey } from "../shared/workspace.mjs";

// An exchange is shared by several accounts, so it lives under its own partition rather than one user's.
// Cognito subjects are UUIDs, so these partition names never collide with a user's records.
const exchangeKey = (id) => ["SANTA#" + id, "EXCHANGE"];
const codeKey = (code) => ["SANTACODE#" + code, "CODE"];
const memberSk = (id) => "SANTA#" + id;
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const today = () => new Date().toISOString().slice(0, 10);

const notFound = () => new HttpError(404, "SANTA_NOT_FOUND", "This Secret Santa was not found.");

function asHttp(error) {
  if (error instanceof SantaError) return new HttpError(error.status, error.code, error.message);
  return error;
}

async function readExchange(id) {
  if (!uuid.test(id ?? "")) throw notFound();
  const row = await readRecord(...exchangeKey(id));
  if (!row) throw notFound();
  const { version, ...doc } = publicRecord(row);
  return { doc, version };
}

function memberPut(userId, exchangeId) {
  return { Put: { TableName: table, Item: { ...workspaceKey(userId, memberSk(exchangeId)), exchangeId, version: 1 } } };
}

/** Read, change and save with a version check, retrying when someone else saved first. */
async function update(id, change) {
  for (let attempt = 0; ; attempt++) {
    const { doc, version } = await readExchange(id);
    const { result, writes = [] } = change(doc);
    try {
      await saveRecord(...exchangeKey(id), doc, version, undefined, writes);
      return result;
    } catch (error) {
      if (!(error instanceof HttpError && error.code === "VERSION_CONFLICT") || attempt >= 2) throw error;
    }
  }
}

async function create(userId, body) {
  const input = parse(createSchema, body);
  const id = randomUUID();
  const now = new Date().toISOString();
  for (let attempt = 0; ; attempt++) {
    const code = newCode();
    const doc = createExchange(input, { ownerId: userId, id, code, now });
    const codeItem = { TableName: table, Item: { ...workspaceKey(...codeKey(code)), exchangeId: id, version: 1 }, ...versionGuard(0) };
    try {
      await saveRecord(...exchangeKey(id), doc, 0, undefined, [{ Put: codeItem }, memberPut(userId, id)]);
      return viewFor(doc, userId);
    } catch (error) {
      // A conflict here means the random code was taken; try another.
      if (!(error instanceof HttpError && error.code === "VERSION_CONFLICT") || attempt >= 4) throw error;
    }
  }
}

async function exchangeIdForCode(code) {
  const value = String(code ?? "").toUpperCase();
  if (!codePattern.test(value)) throw new HttpError(404, "CODE_NOT_FOUND", "No Secret Santa matches that code.");
  const row = await readRecord(...codeKey(value));
  if (!row) throw new HttpError(404, "CODE_NOT_FOUND", "No Secret Santa matches that code.");
  return row.exchangeId;
}

async function list(userId) {
  const members = await listRecords(userId, "SANTA#");
  const docs = await Promise.all(members.map((row) => readRecord(...exchangeKey(row.exchangeId))));
  return docs.filter(Boolean).map((row) => summaryFor(publicRecord(row), userId))
    .filter((summary) => summary.role.organiser || summary.role.participantId);
}

async function remove(userId, id) {
  const { doc, version } = await readExchange(id);
  if (!roleOf(doc, userId).organiser) throw new HttpError(403, "ORGANISER_ONLY", "Only the organiser can delete this event.");
  const [pk, sk] = exchangeKey(id);
  const [codePk, codeSk] = codeKey(doc.code);
  await database.send(new TransactWriteCommand({
    TransactItems: [
      { Delete: { TableName: table, Key: workspaceKey(pk, sk), ...versionGuard(version) } },
      { Delete: { TableName: table, Key: workspaceKey(codePk, codeSk) } },
      { Delete: { TableName: table, Key: workspaceKey(userId, memberSk(id)) } },
    ],
  }));
  // Participants' membership rows are tidied lazily: a list skips exchanges that no longer exist.
  await Promise.all(doc.participants.filter((p) => p.userId && p.userId !== userId).map((p) =>
    database.send(new DeleteCommand({ TableName: table, Key: workspaceKey(p.userId, memberSk(id)) })).catch(() => {})));
  return { deleted: true };
}

export const handler = authenticated(async (request, userId) => {
  try {
    const id = request.pathParameters?.santaId;
    switch (request.routeKey) {
      case "GET /santa":
        return success(await list(userId));
      case "POST /santa":
        return success(await create(userId, bodyOf(request)), 201);
      case "GET /santa/{santaId}":
        return success(viewFor((await readExchange(id)).doc, userId));
      case "PATCH /santa/{santaId}": {
        const input = parse(actionSchema, bodyOf(request));
        return success(await update(id, (doc) => {
          applyAction(doc, userId, input, new Date().toISOString());
          return { result: viewFor(doc, userId) };
        }));
      }
      case "DELETE /santa/{santaId}":
        return success(await remove(userId, id));
      case "GET /santa/codes/{code}": {
        const { doc } = await readExchange(await exchangeIdForCode(request.pathParameters?.code));
        return success(previewOf(doc, userId, today()));
      }
      case "POST /santa/codes/{code}/join": {
        const input = parse(joinSchema, bodyOf(request));
        const exchangeId = await exchangeIdForCode(request.pathParameters?.code);
        return success(await update(exchangeId, (doc) => {
          const wasMember = Boolean(roleOf(doc, userId).me);
          const participantId = joinParticipant(doc, userId, input, today());
          return { result: { id: exchangeId, participantId }, writes: wasMember ? [] : [memberPut(userId, exchangeId)] };
        }));
      }
      default:
        throw new HttpError(404, "ROUTE_NOT_FOUND", "This route was not found.");
    }
  } catch (error) {
    throw asHttp(error);
  }
});
