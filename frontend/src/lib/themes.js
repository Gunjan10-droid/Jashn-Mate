export const themes = {
  christmas: {
    name: "Christmas", festival: "Christmas", date: [12, 25], decor: "tree", lights: true,
    accent: "#FF5A5F", on: "#FFFFFF", top: "#040824", bottom: "#0B2A6B", scene: "snow",
    title: "Christmas week, planned.",
    sub: "Turn invitations into plans, pick the right gift, leave on time, and run a Secret Santa with friends.",
  },
  newyear: {
    name: "New Year", festival: "New Year", date: [1, 1], decor: "year", lights: true,
    accent: "#F5C542", on: "#241A00", top: "#0E0A29", bottom: "#33206F", scene: "sparkle",
    title: "Ring in the new year, on time.",
    sub: "Keep every party, dinner and family call on one calendar, with gifts and travel sorted.",
  },
  kite: {
    name: "Makar Sankranti", festival: "Makar Sankranti", date: [1, 14], decor: "sun", lights: false,
    accent: "#F08A24", on: "#2A1500", top: "#06304F", bottom: "#1B6FA3", scene: "kites",
    title: "Uttarayan, planned.",
    sub: "Gather the family, plan the day, and keep the sky safe for birds with a little preparation.",
  },
  republic: {
    name: "Republic Day", festival: "Republic Day", date: [1, 26], decor: "chakra", lights: false,
    accent: "#FF9933", on: "#2A1500", top: "#08142E", bottom: "#102A57", scene: "confetti",
    title: "Republic Day, planned.",
    sub: "Parades, family lunches and a long weekend, all on one calendar with travel sorted.",
  },
  holi: {
    name: "Holi", festival: "Holi", date: null, decor: "powder", lights: false,
    accent: "#FF2E93", on: "#FFFFFF", top: "#1E0836", bottom: "#4A0F4F", scene: "holi",
    title: "Holi, planned.",
    sub: "Plan the gathering, the gifts and the sweets, and get everyone there before the colours start flying.",
  },
  diwali: {
    name: "Diwali", festival: "Diwali", date: null, decor: "diyas", lights: false,
    accent: "#F2A93B", on: "#2A1500", top: "#0F0724", bottom: "#2B0F4A", scene: "fireworks",
    title: "Light up Diwali with a plan.",
    sub: "Visits, gifts and sweets, all lined up before the first diya is lit.",
  },
  eid: {
    name: "Eid", festival: "Eid", date: null, decor: "crescent", lights: false,
    accent: "#E9C46A", on: "#2A1F00", top: "#041F22", bottom: "#0B4F4A", scene: "sparkle",
    title: "Eid, planned.",
    sub: "Family visits, Eidi and feasts across the day, with a route that gets you to every table on time.",
  },
  navratri: {
    name: "Navratri", festival: "Navratri", date: null, decor: "garland", lights: false,
    accent: "#FF8A00", on: "#2A1500", top: "#2E0716", bottom: "#7A1230", scene: "lanterns",
    title: "Navratri, planned.",
    sub: "Nine nights of garba, dandiya and family visits, scheduled so you never miss the best ones.",
  },
};

// Only fixed-date festivals switch automatically. Holi, Diwali, Eid and Navratri move
// every year, so they are chosen from the dropdown until we add verified dates.
export function autoTheme(date = new Date()) {
  const m = date.getMonth() + 1;
  const d = date.getDate();
  if (m === 12 && d >= 15 && d <= 26) return "christmas";
  if ((m === 12 && d >= 27) || (m === 1 && d <= 2)) return "newyear";
  if (m === 1 && d >= 10 && d <= 16) return "kite";
  if (m === 1 && d >= 20 && d <= 26) return "republic";
  return "christmas";
}

export function daysUntil(month, day, from = new Date()) {
  const y = from.getFullYear();
  const today = new Date(y, from.getMonth(), from.getDate());
  let target = new Date(y, month - 1, day);
  if (target < today) target = new Date(y + 1, month - 1, day);
  return Math.round((target - today) / 86400000);
}