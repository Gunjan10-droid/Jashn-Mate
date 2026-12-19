import { randomUUID } from "node:crypto";
import { z } from "zod";
import { authenticated, bodyOf, HttpError, success, validate } from "../shared/http.mjs";
import { idSchema, money, notes, shortText } from "../shared/workspace-schema.mjs";
import { deleteRecord, listRecords, publicRecord, readRecord, saveRecord } from "../shared/workspace.mjs";
import { requireEvent } from "../events/store.mjs";

const gift = z.strictObject({
  name: shortText, category: shortText, plannedBudget: money, actualAmount: money,
  preference: z.enum(["undecided", "online", "in-store"]), store: shortText,
  deadline: z.iso.date().nullable(), status: z.enum(["not-decided", "planned", "purchased", "delivered"]), notes,
}).refine((value) => value.status === "not-decided" || value.name, { path: ["name"], message: "Enter a gift name for this status." });
const key = (id) => "GIFT#" + id;

export const handler = authenticated(async (request, userId) => {
  if (request.routeKey === "GET /gifts") {
    return success((await listRecords(userId, "GIFT#")).map(publicRecord));
  }
  if (request.routeKey === "POST /gifts") {
    const { eventId, gift: value } = validate(z.strictObject({ eventId: idSchema, gift }), bodyOf(request));
    const event = await requireEvent(userId, eventId);
    if (event.giftRequired !== true || event.status === "cancelled") {
      throw new HttpError(422, "GIFT_NOT_REQUIRED", "Choose an event that requires a gift and has not been cancelled.");
    }
    const id = randomUUID();
    return success(await saveRecord(userId, key(id), { ...value, id, eventId, updatedAt: new Date().toISOString() }, 0, eventId), 201);
  }
  const id = validate(idSchema, request.pathParameters?.giftId);
  const record = await readRecord(userId, key(id));
  if (!record) throw new HttpError(404, "GIFT_NOT_FOUND", "This gift was not found.");

  if (request.routeKey === "PATCH /gifts/{giftId}") {
    const { version, gift: value } = validate(z.strictObject({ version: z.int().positive(), gift }), bodyOf(request));
    return success(await saveRecord(userId, key(id), { ...value, id, eventId: record.eventId, updatedAt: new Date().toISOString() }, version, record.eventId));
  }
  if (request.routeKey === "DELETE /gifts/{giftId}") {
    await deleteRecord(userId, key(id), validate(z.int().positive(), Number(request.headers?.["if-match"])));
    return success({ id });
  }
  throw new HttpError(404, "ROUTE_NOT_FOUND", "This route was not found.");
});
