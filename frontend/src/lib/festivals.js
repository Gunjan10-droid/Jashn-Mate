export const festivals = [
  { name: "Christmas", m: 12, d: 25 },
  { name: "New Year", m: 1, d: 1 },
  { name: "Lohri", m: 1, d: 13 },
  { name: "Makar Sankranti", m: 1, d: 14 },
  { name: "Republic Day", m: 1, d: 26 },
  { name: "Holi" },
  { name: "Diwali" },
  { name: "Eid" },
  { name: "Navratri" },
];

export function nextDate(m, d, from = new Date()) {
  const today = new Date(from.getFullYear(), from.getMonth(), from.getDate());
  let y = from.getFullYear();
  if (new Date(y, m - 1, d) < today) y += 1;
  return `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
}