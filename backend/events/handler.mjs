import { z } from "zod";
import { authenticated, bodyOf, HttpError, success, validate } from "../shared/http.mjs";
import { createEvent, editEvent, eventVersion } from "../shared/event-schema.mjs";
import { listRecords } from "../shared/workspace.mjs";
import { deleteEvent, insertEvent, listEvents, recentActivity, requireEvent, summarizeEvents, updateEvent } from "./store.mjs";

export const handler = authenticated(async (request, userId) => {
  switch (request.routeKey) {
    case "GET /events":
      return success(await listEvents(userId));
    case "POST /events": {
      const result = await insertEvent(userId, validate(createEvent, bodyOf(request)));
      return success(result.event, result.created ? 201 : 200);
    }
    case "GET /events/{eventId}":
      return success(await requireEvent(userId, validate(z.uuid(), request.pathParameters?.eventId)));
    case "PATCH /events/{eventId}":
      return success(await updateEvent(userId, validate(z.uuid(), request.pathParameters?.eventId),
        validate(editEvent, bodyOf(request))));
    case "DELETE /events/{eventId}":
      return success(await deleteEvent(userId, validate(z.uuid(), request.pathParameters?.eventId),
        validate(eventVersion, Number(request.headers?.["if-match"]))));
    case "GET /dashboard": {
      const [events, activity, gifts, plans, reminders, notices] = await Promise.all([
        listEvents(userId), recentActivity(userId), listRecords(userId, "GIFT#"),
        listRecords(userId, "FESTIVAL#"), listRecords(userId, "REMINDER#"), listRecords(userId, "NOTICE#", 8),
      ]);
      return success(summarizeEvents(events, activity, undefined, { gifts, plans, reminders, notices }));
    }
    default:
      throw new HttpError(404, "ROUTE_NOT_FOUND", "This route was not found.");
  }
});
