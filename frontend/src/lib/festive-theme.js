import { autoTheme, themes } from "@/lib/themes";

/**
 * Dashboard palettes per festival. Every key maps onto the CSS variables that
 * winter.css already uses, so setting them on .jm-shell re-skins the whole workspace.
 * motif picks the animated ambient layer; lights are the garland bulb colours.
 */
export const palettes = {
  christmas: { sky: ["#e2edf8", "#f3f7fb"], navy: "#12263a", slate: "#1d3b57", ivory: "#f3f7fb", paper: "#ffffff", gold: "#d9a441", pine: "#2d7a5f", rose: "#c2415a", line: "#dbe5ef",
    motif: "snowflake", tagline: "Snowflakes and fairy lights", lights: ["#e5566d", "#f2c14e", "#4fb286", "#7fb8e8"] },
  newyear: { snow: true, sky: ["#ece6fc", "#fbf9ff"], navy: "#1a1438", slate: "#2d2263", ivory: "#faf8ff", paper: "#fffeff", gold: "#e8b93a", pine: "#6c4fd0", rose: "#d6478f", line: "#e4def5",
    motif: "sparkle", tagline: "Midnight sparkle", lights: ["#e8b93a", "#a98bff", "#ff8fc8", "#7fd6ff"] },
  kite: { sky: ["#fff0d6", "#e3f2fa"], navy: "#0e3a57", slate: "#17608a", ivory: "#fffaf1", paper: "#fffefa", gold: "#f08a24", pine: "#1f8a8a", rose: "#e8553b", line: "#f0e2c8",
    motif: "kite", tagline: "Kites over a golden sky", lights: ["#f08a24", "#f2c230", "#e8553b", "#2a9560"] },
  republic: { sky: ["#fff1dd", "#eaf5e9"], navy: "#14264d", slate: "#1f3d78", ivory: "#fffaf2", paper: "#fffefb", gold: "#ff9933", pine: "#138808", rose: "#1d4fa8", line: "#eadfce",
    motif: "tricolour", tagline: "Saffron, white and green", lights: ["#ff9933", "#ffffff", "#138808", "#1d4fa8"] },
  holi: { sky: ["#ffeaf5", "#e9f7ff"], navy: "#3a1450", slate: "#5e1f72", ivory: "#fff7fb", paper: "#fffdfe", gold: "#ff4fa0", pine: "#1fa3c4", rose: "#8a3ffc", line: "#f3dcea",
    motif: "colour", tagline: "A splash of colour", lights: ["#ff2e93", "#ffd400", "#00c2ff", "#7cff4d"] },
  diwali: { sky: ["#fff1d8", "#fdebe0"], navy: "#2a0f45", slate: "#451a6e", ivory: "#fffaf0", paper: "#fffefa", gold: "#f2a93b", pine: "#b4531f", rose: "#d6336c", line: "#f1e0c3",
    motif: "ember", tagline: "Diyas and warm light", lights: ["#f2a93b", "#ff7a2f", "#ffd76a", "#e0457b"] },
  eid: { sky: ["#e3f5ee", "#f8fbf6"], navy: "#073b3a", slate: "#0d5a54", ivory: "#f8fbf6", paper: "#fefffc", gold: "#d9b24c", pine: "#1d7a6d", rose: "#b8893a", line: "#dfe8d8",
    motif: "crescent", tagline: "Crescent moons and stars", lights: ["#d9b24c", "#f3e2a6", "#6fd0bf", "#ffffff"] },
  navratri: { sky: ["#ffece0", "#fde8ef"], navy: "#4a0f25", slate: "#7a1a3d", ivory: "#fff8f2", paper: "#fffefb", gold: "#ff8a00", pine: "#d6336c", rose: "#b4236a", line: "#f3dfd0",
    motif: "petal", tagline: "Nine nights of marigold", lights: ["#ff8a00", "#d6336c", "#ffd23f", "#7b2cbf"] },
};

// Words in an event's name or category that tie it to a festival theme.
const keywords = [
  ["christmas", /christmas|xmas|secret santa|santa/i], ["newyear", /new year|nye/i],
  ["kite", /sankranti|uttarayan|pongal|lohri|kite/i], ["republic", /republic day/i],
  ["holi", /holi/i], ["diwali", /diwali|deepavali|dhanteras/i], ["eid", /\beid\b|ramzan|ramadan/i],
  ["navratri", /navratri|garba|dandiya|durga/i],
];

const DAY = 86400000;

/** Theme for the nearest upcoming event within 45 days that names a festival, else the season. */
export function pickTheme(events, now = new Date()) {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  let best = null;
  for (const event of Array.isArray(events) ? events : []) {
    if (!event?.date) continue;
    const when = new Date(event.date + "T00:00:00").getTime();
    const away = Math.round((when - today) / DAY);
    if (Number.isNaN(away) || away < 0 || away > 45) continue;
    const hit = keywords.find(([, re]) => re.test(`${event.name ?? ""} ${event.category ?? ""}`));
    if (hit && (!best || away < best.away)) best = { id: hit[0], away, event };
  }
  if (best) return { id: best.id, reason: `Matched to "${best.event.name}" in ${best.away === 0 ? "today" : best.away + (best.away === 1 ? " day" : " days")}` };
  return { id: autoTheme(now), reason: "Matched to the season" };
}

export function shellStyle(id) {
  const p = palettes[id] ?? palettes.christmas;
  return {
    "--jm-navy": p.navy, "--jm-slate": p.slate, "--jm-ivory": p.ivory, "--jm-paper": p.paper,
    "--jm-gold": p.gold, "--jm-pine": p.pine, "--jm-rose": p.rose, "--jm-line": p.line,
    "--jm-bulb-a": p.lights[0], "--jm-bulb-b": p.lights[1], "--jm-bulb-c": p.lights[2], "--jm-bulb-d": p.lights[3],
  };
}

export const themeOptions = Object.entries(themes).map(([id, t]) => ({ id, name: t.name }));
