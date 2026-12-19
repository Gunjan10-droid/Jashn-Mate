export function eventInstant(date, time, timeZone) {
  const wanted = Date.parse(date + "T" + time + ":00Z");
  if (!Number.isFinite(wanted)) return null;
  const formatter = new Intl.DateTimeFormat("sv-SE", {
    timeZone, year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  });
  const asUtc = (instant) => Date.parse(formatter.format(instant).replace(" ", "T") + ":00Z");
  const offsets = new Set([-86_400_000, 0, 86_400_000].map((delta) => asUtc(wanted + delta) - wanted - delta));
  const candidates = [...offsets].map((offset) => wanted - offset).filter((instant) => asUtc(instant) === wanted);
  return candidates.length ? new Date(Math.min(...candidates)).toISOString() : null;
}

export function attendanceInstant(event) {
  return event.plan?.attendanceTime ? eventInstant(event.date, event.plan.attendanceTime, event.timeZone) : event.startsAt;
}

export function departureInstant(event, minutes = event.plan?.routeMinutes, buffer = event.plan?.bufferMinutes ?? 15) {
  const attendance = attendanceInstant(event);
  if (!attendance || !Number.isFinite(minutes)) return null;
  return new Date(Date.parse(attendance) - (minutes + buffer) * 60_000).toISOString();
}

export function destinationOf(event) {
  return event.plan?.destination || event.address || event.venue || "";
}

export function byAttendance(a, b) {
  return (attendanceInstant(a) ?? a.startsAt).localeCompare(attendanceInstant(b) ?? b.startsAt);
}

export function distanceMetres(a, b) {
  const rad = (value) => value * Math.PI / 180;
  const lat = rad(b[1] - a[1]);
  const lon = rad(b[0] - a[0]);
  const square = Math.sin(lat / 2) ** 2 + Math.cos(rad(a[1])) * Math.cos(rad(b[1])) * Math.sin(lon / 2) ** 2;
  return 12_742_000 * Math.asin(Math.sqrt(Math.min(1, square)));
}

export function isArrival(point, destination, accuracy) {
  return accuracy > 0 && accuracy <= 50 && distanceMetres(point, destination) + accuracy <= 120;
}
