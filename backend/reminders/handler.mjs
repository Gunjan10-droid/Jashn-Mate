import { randomUUID } from "node:crypto";
import { z } from "zod";
import { authenticated, bodyOf, HttpError, success, validate } from "../shared/http.mjs";
import { eventInstant } from "../shared/travel.mjs";
import { idSchema } from "../shared/workspace-schema.mjs";
import { defaultReminder, scheduled } from "../shared/reminder-rules.mjs";
import { deleteRecord, listRecords, publicRecord, readRecord, saveRecord } from "../shared/workspace.mjs";
import { readPreferences } from "../profile/handler.mjs";
import { eventItem, festivalReminderContext, giftsFor, reminderKey, reminderView } from "./reconcile.mjs";

const config = z.strictObject({
  enabled: z.boolean(),
  preset: z.enum(["week", "two-days", "day", "hour", "event-day", "custom"]),
  customDate: z.iso.date().nullable(),
  customTime: z.iso.time({ precision: -1 }).nullable(),
  dailyTime: z.iso.time({ precision: -1 }),
  email: z.boolean(),
});
const ruleId = z.string().regex(/^(?:(?:(?:gift|departure|pre-day|event-day)-)?[0-9a-f-]{36}|festival-(?:gift|departure|pre-day|event-day)-FESTIVAL#[0-9]{4}#[a-z0-9-]{1,80})$/i);
const version = z.int().positive();
const allowEmail = Boolean(process.env.NOTIFICATION_FROM && process.env.COGNITO_USERINFO_ORIGIN);

async function emailFor(request, userId) {
  if (!allowEmail) throw new HttpError(422, "EMAIL_UNAVAILABLE", "Email delivery is not configured.");
  const authorization = request.headers?.authorization ?? request.headers?.Authorization;
  const result = await fetch(new URL("/oauth2/userInfo", process.env.COGNITO_USERINFO_ORIGIN), {
    headers: { Authorization: authorization }, redirect: "error", signal: AbortSignal.timeout(5000),
  });
  if (!result.ok) throw new HttpError(403, "EMAIL_UNVERIFIED", "A verified Cognito email address is required.");
  const profile = await result.json();
  if (profile.sub !== userId || ![true, "true"].includes(profile.email_verified)
    || !z.email().safeParse(profile.email).success) {
    throw new HttpError(403, "EMAIL_UNVERIFIED", "A verified Cognito email address is required.");
  }
  return profile.email;
}

async function save(request, userId, old, settings, expected) {
  const [event, gifts, preferences] = old.festivalKey
    ? await festivalReminderContext(userId, old.festivalKey).then((context) => [context.event, context.gifts, context.preferences])
    : await Promise.all([eventItem(userId, old.eventId), giftsFor(userId, old.eventId), readPreferences(userId)]);
  if (!event) throw new HttpError(404, "EVENT_NOT_FOUND", "This event was not found.");
  if (old.type === "event" && settings.enabled && settings.preset === "custom") {
    const time = settings.customDate && settings.customTime && eventInstant(settings.customDate, settings.customTime, event.timeZone);
    if (!time || time >= event.startsAt || Date.parse(time) <= Date.now()) {
      throw new HttpError(422, "INVALID_REMINDER_TIME", "Choose a future reminder time before the event in its time zone.");
    }
  }
  const emailAddress = settings.email ? (old.emailAddress || await emailFor(request, userId)) : undefined;
  const item = scheduled({ ...old, ...settings, deleted: false, emailAddress }, event, gifts, Date.now(), preferences);
  return saveRecord(userId, reminderKey(old.id), item, expected, old.eventId);
}

export const handler = authenticated(async (request, userId) => {
  switch (request.routeKey) {
    case "GET /reminders":
      return success({ emailAvailable: allowEmail,
        items: (await listRecords(userId, "REMINDER#")).filter((row) => !row.deleted && !row.festivalKey).map(reminderView) });
    case "POST /reminders": {
      const { eventId, settings } = validate(z.strictObject({ eventId: idSchema, settings: config }), bodyOf(request));
      const old = { ...defaultReminder(eventId, "event"), id: randomUUID() };
      return success(await save(request, userId, old, settings, 0), 201);
    }
    case "PATCH /reminders/{reminderId}":
    case "DELETE /reminders/{reminderId}": {
      const id = validate(ruleId, request.pathParameters?.reminderId);
      const old = await readRecord(userId, reminderKey(id));
      if (!old || old.deleted) throw new HttpError(404, "REMINDER_NOT_FOUND", "This reminder was not found.");
      if (request.routeKey.startsWith("PATCH")) {
        const input = validate(z.strictObject({ version, settings: config }), bodyOf(request));
        return success(await save(request, userId, old, input.settings, input.version));
      }
      const expected = validate(version, Number(request.headers?.["if-match"]));
      if (old.type === "event") await deleteRecord(userId, old.sk, expected);
      else await saveRecord(userId, old.sk, { ...old, enabled: false, deleted: true, scheduledFor: null, dueAt: undefined, dueBucket: undefined }, expected);
      return success({ id });
    }
    case "GET /notifications":
      return success((await listRecords(userId, "NOTICE#", 50)).map(publicRecord));
    case "PATCH /notifications/{notificationId}": {
      const id = validate(z.string().min(1).max(180), request.pathParameters?.notificationId);
      const { read } = validate(z.strictObject({ read: z.boolean() }), bodyOf(request));
      const old = (await listRecords(userId, "NOTICE#", 50)).find((notice) => notice.id === id);
      if (!old) throw new HttpError(404, "NOTIFICATION_NOT_FOUND", "This notification was not found.");
      return success(await saveRecord(userId, old.sk, { ...old, read }, old.version));
    }
    default:
      throw new HttpError(404, "ROUTE_NOT_FOUND", "This route was not found.");
  }
});
