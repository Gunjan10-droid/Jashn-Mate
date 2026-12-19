import { authenticated, bodyOf, HttpError, success, validate } from "../shared/http.mjs";
import { festivalsForYear, verifiedYears } from "../shared/calendar.mjs";
import { yearSchema, festivalPlanSchema } from "../shared/workspace-schema.mjs";
import { listEvents } from "../events/store.mjs";
import { publicRecord, readRecord, saveRecord } from "../shared/workspace.mjs";

export const handler = authenticated(async (request, userId) => {
  const year = validate(yearSchema, request.queryStringParameters?.year ?? new Date().getUTCFullYear());
  const festivals = festivalsForYear(year);
  if (request.routeKey === "GET /festivals") return success({ festivals, verifiedYears });
  if (request.routeKey === "GET /calendar") return success({ festivals, events: await listEvents(userId) });
  const festival = festivals.find(({ id }) => id === request.pathParameters?.festivalId);
  if (!festival) throw new HttpError(404, "FESTIVAL_NOT_FOUND", "No verified date is available for this festival and year.");
  const key = "FESTIVAL#" + year + "#" + festival.id;

  if (request.routeKey === "GET /festivals/{festivalId}/plan") {
    return success({ festival, plan: publicRecord(await readRecord(userId, key)) });
  }
  if (request.routeKey === "PUT /festivals/{festivalId}/plan") {
    const { version, ...plan } = validate(festivalPlanSchema, bodyOf(request));
    return success({ festival, plan: await saveRecord(userId, key, { ...plan, festivalId: festival.id, year, updatedAt: new Date().toISOString() }, version) });
  }
  throw new HttpError(404, "ROUTE_NOT_FOUND", "This route was not found.");
});
