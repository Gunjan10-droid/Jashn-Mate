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
  if (event.plan?.departureTime) return eventInstant(event.date, event.plan.departureTime, event.timeZone);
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

export function routeProgress(line, position) {
  const lonScale = Math.cos(position[1] * Math.PI / 180);
  let total = 0;
  let traveled = 0;
  let distanceFromLine = Infinity;
  for (let i = 1; i < line.length; i++) {
    const start = line[i - 1];
    const end = line[i];
    const dx = (end[0] - start[0]) * lonScale;
    const dy = end[1] - start[1];
    const length = distanceMetres(start, end);
    if (length === 0) continue;
    const projection = ((position[0] - start[0]) * lonScale * dx + (position[1] - start[1]) * dy) / (dx * dx + dy * dy);
    const t = Math.max(0, Math.min(1, projection));
    const nearest = [start[0] + t * (end[0] - start[0]), start[1] + t * dy];
    const distance = distanceMetres(nearest, position);
    if (distance < distanceFromLine) {
      distanceFromLine = distance;
      traveled = total + t * length;
    }
    total += length;
  }
  return { fraction: total ? traveled / total : 0, distanceFromLine };
}
