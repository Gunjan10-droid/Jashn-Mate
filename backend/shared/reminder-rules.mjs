import { departureInstant, eventInstant } from "./travel.mjs";

const minute = 60_000;
const days = { week: 7, "two-days": 2, day: 1 };
const active = (event) => event?.status === "planned";
export const defaultReminder = (eventId, type) => ({
  id: type + "-" + eventId, eventId, type, enabled: true, preset: "day",
  customDate: null, customTime: null, dailyTime: "09:00", email: false,
});

function shift(date, offset) {
  const parsed = new Date(date + "T00:00:00Z");
  parsed.setUTCDate(parsed.getUTCDate() + offset);
  return parsed.toISOString().slice(0, 10);
}

function localDay(instant, zone) {
  const parts = new Intl.DateTimeFormat("sv-SE", {
    year: "numeric", month: "2-digit", day: "2-digit", timeZone: zone,
  }).format(new Date(instant));
  return parts;
}

export function giftCutoff(event, gifts, now) {
  if (!active(event) || !event.giftRequired) return null;
  const start = Date.parse(event.startsAt);
  if (!gifts.length) return start > now ? start : null;
  const cutoffs = gifts.filter(({ status, reminderEnabled }) => reminderEnabled !== false && !["purchased", "delivered"].includes(status)).map(({ deadline }) =>
    deadline ? Math.min(start, Date.parse(eventInstant(shift(deadline, 1), "00:00", event.timeZone) ?? event.startsAt)) : start);
  return cutoffs.length && Math.max(...cutoffs) > now ? Math.max(...cutoffs) : null;
}

export function reminderDue(row, event, gifts, now = Date.now()) {
  if (!row.enabled || !active(event)) return null;
  const start = Date.parse(event.startsAt);
  if (!Number.isFinite(start) || start <= now) return null;
  if (row.type === "gift") {
    const cutoff = giftCutoff(event, gifts, now);
    if (!cutoff) return null;
    const today = localDay(now, event.timeZone);
    const todayAt = Date.parse(eventInstant(today, row.dailyTime, event.timeZone) ?? "");
    const tomorrowAt = Date.parse(eventInstant(shift(today, 1), row.dailyTime, event.timeZone) ?? "");
    const last = Date.parse(row.lastSentAt ?? "");
    const existing = Date.parse(row.scheduledFor ?? "");
    const next = (existing <= now && (!Number.isFinite(last) || existing > last) && localDay(existing, event.timeZone) === today && existing === todayAt)
      || (todayAt >= now && (!Number.isFinite(last) || todayAt > last)) ? todayAt : tomorrowAt;
    return next < cutoff ? next : null;
  }
  let next;
  if (row.type === "departure") {
    if (event.plan?.attendanceStatus === "skipping" || event.plan?.attendanceStatus === "attended") return null;
    next = Date.parse(departureInstant(event) ?? "") - (row.departureMinutes ?? 10) * minute;
  } else if (row.preset === "custom") {
    next = Date.parse(eventInstant(row.customDate, row.customTime, event.timeZone) ?? "");
  } else if (row.preset === "event-day") {
    const date = localDay(start, event.timeZone);
    const morning = Date.parse(eventInstant(date, "09:00", event.timeZone) ?? "");
    const midnight = Date.parse(eventInstant(date, "00:00", event.timeZone) ?? "");
    next = Math.min(morning, start - minute);
    if (next < midnight) return null;
  } else if (row.preset === "hour") {
    next = start - 60 * minute;
  } else {
    next = Date.parse(eventInstant(shift(event.date, -days[row.preset]), event.startTime, event.timeZone) ?? "");
  }
  if (!Number.isFinite(next) || next >= start || next === Date.parse(row.lastSentOccurrence ?? "")) return null;
  if (next < now && (next !== Date.parse(row.scheduledFor ?? "") || next < now - 60 * minute)) return null;
  return next;
}

export function scheduled(row, event, gifts, now) {
  const next = reminderDue(row, event, gifts, now);
  return { ...row, scheduledFor: next === null ? null : new Date(next).toISOString(),
    ...(next === null ? { dueBucket: undefined, dueAt: undefined } : { dueBucket: "REMINDER", dueAt: next }),
  };
}

export function reminderMessage(row, event) {
  if (row.type === "gift") return "A gift purchase is still pending for " + event.name + ".";
  if (row.type === "departure") return "Leave for " + event.name + " in about " + (row.departureMinutes ?? 10) + " minutes.";
  return "Upcoming event: " + event.name + ".";
}

export function nextWeeklyDigest(now, zone) {
  const today = localDay(now, zone);
  const weekday = new Date(today + "T00:00:00Z").getUTCDay();
  const daysToMonday = (8 - weekday) % 7;
  const thisMonday = Date.parse(eventInstant(shift(today, daysToMonday), "09:00", zone) ?? "");
  return thisMonday > now ? thisMonday
    : Date.parse(eventInstant(shift(today, daysToMonday + 7), "09:00", zone) ?? "");
}
