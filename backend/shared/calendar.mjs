// Year-specific dates follow the 2026/2027 IIRS holiday calendar, the CAG 2026 list and Delhi's 2027 gazette.
const fixed = [
  ["new-year", "New Year's Day", "01-01", "newyear"],
  ["lohri", "Lohri", "01-13", "christmas"],
  ["republic-day", "Republic Day", "01-26", "republic"],
  ["independence-day", "Independence Day", "08-15", "republic"],
  ["gandhi-jayanti", "Gandhi Jayanti", "10-02", "republic"],
  ["christmas", "Christmas", "12-25", "christmas"],
  ["new-years-eve", "New Year's Eve", "12-31", "newyear"],
];
const movable = [
  ["makar-sankranti", "Makar Sankranti", "01-14", "01-14", "kite"],
  ["holi", "Holi", "03-04", "03-23", "holi"],
  ["ram-navami", "Ram Navami", "03-26", "04-15", "navratri"],
  ["good-friday", "Good Friday", "04-03", "03-26", "christmas"],
  ["buddha-purnima", "Buddha Purnima", "05-01", "05-20", "navratri"],
  ["janmashtami", "Janmashtami", "09-04", "08-25", "navratri"],
  ["dussehra", "Dussehra", "10-20", "10-09", "navratri"],
  ["diwali", "Diwali", "11-08", "10-29", "diwali"],
  ["guru-nanak-jayanti", "Guru Nanak Jayanti", "11-24", "11-14", "navratri"],
];

export const verifiedYears = [2026, 2027];

export function festivalsForYear(year) {
  if (!Number.isInteger(year) || year < 1900 || year > 2100) return [];
  const index = verifiedYears.indexOf(year);
  return [...fixed, ...(index < 0 ? [] : movable.map(([id, name, a, b, theme]) => [id, name, index === 0 ? a : b, theme]))]
    .map(([id, name, day, theme]) => ({ id, name, date: year + "-" + day, theme }))
    .sort((a, b) => a.date.localeCompare(b.date));
}

export function eventConflicts(events) {
  const sorted = events.filter((event) => event.status !== "cancelled" && event.endsAt
    && Date.parse(event.endsAt) > Date.parse(event.startsAt))
    .sort((a, b) => Date.parse(a.startsAt) - Date.parse(b.startsAt));
  const pairs = [];
  let active = [];
  for (const event of sorted) {
    const start = Date.parse(event.startsAt);
    active = active.filter((item) => Date.parse(item.endsAt) > start);
    for (const item of active) pairs.push([item.id, event.id]);
    active.push(event);
  }
  return pairs;
}

export function groupByDate(events, date = (event) => event.date) {
  const groups = new Map();
  for (const event of events) {
    const day = date(event);
    if (!groups.has(day)) groups.set(day, []);
    groups.get(day).push(event);
  }
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b));
}
