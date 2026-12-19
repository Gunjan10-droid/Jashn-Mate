import { z } from "zod";
import { authenticated, bodyOf, success, validate } from "../shared/http.mjs";
import { editPlan } from "../shared/event-schema.mjs";
import { updateEvent } from "../events/store.mjs";

export const handler = authenticated(async (request, userId) => {
  const eventId = validate(z.uuid(), request.pathParameters?.eventId);
  const update = validate(editPlan, bodyOf(request));
  return success(await updateEvent(userId, eventId, update));
});
