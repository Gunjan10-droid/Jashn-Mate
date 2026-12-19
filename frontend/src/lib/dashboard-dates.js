import { festivalsForYear } from "../../../backend/shared/calendar.mjs";

const dayMs = 86_400_000;
const dateFormatter = new Intl.DateTimeFormat("en-IN", {
  day: "numeric", month: "long", year: "numeric", timeZone: "UTC",
});
const timestampFormatter = new Intl.DateTimeFormat("en-IN", {
  day: "numeric", month: "short", year: "numeric",
  hour: "numeric", minute: "2-digit",
});

export function localDateKey(date) {
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, "0"),
    String(date.getDate()).padStart(2, "0"),
  ].join("-");
}

export function getNextFestival(today) {
  if (!today) return null;
  const year = Number(today.slice(0, 4));
  return [...festivalsForYear(year), ...festivalsForYear(year + 1)].find(({ date }) => date >= today) ?? null;
}

export function daysBetween(today, target) {
  return (Date.parse(target) - Date.parse(today)) / dayMs;
}

export function formatDate(date) {
  return dateFormatter.format(new Date(date));
}

export function formatTimestamp(timestamp) {
  return timestampFormatter.format(new Date(timestamp));
}
