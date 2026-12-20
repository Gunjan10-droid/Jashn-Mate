"use client";

import { useCallback, useSyncExternalStore } from "react";

const KEY = "jm-secret-santa-v1";
const listeners = new Set();
let cache = null;
let raw = null;

function read() {
  try {
    const text = window.localStorage.getItem(KEY) || "[]";
    if (text !== raw) { raw = text; cache = JSON.parse(text); }
  } catch { cache = cache ?? []; }
  return cache;
}

function write(events) {
  try { window.localStorage.setItem(KEY, JSON.stringify(events)); } catch { /* storage unavailable */ }
  raw = null;
  listeners.forEach((fn) => fn());
}

function subscribe(fn) {
  listeners.add(fn);
  const onStorage = (e) => { if (e.key === KEY) { raw = null; fn(); } };
  window.addEventListener("storage", onStorage);
  return () => { listeners.delete(fn); window.removeEventListener("storage", onStorage); };
}

const empty = [];
export function useSantaEvents() {
  const events = useSyncExternalStore(subscribe, read, () => empty);
  const save = useCallback((event) => {
    const all = read();
    write(all.some((e) => e.id === event.id) ? all.map((e) => (e.id === event.id ? event : e)) : [...all, event]);
  }, []);
  const remove = useCallback((id) => write(read().filter((e) => e.id !== id)), []);
  return { events, save, remove };
}

const uid = (n = 8) => Math.random().toString(36).slice(2, 2 + n);
const CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
export const newId = () => uid(10);
export function newCode() {
  return Array.from({ length: 6 }, () => CODE_CHARS[Math.floor(Math.random() * CODE_CHARS.length)]).join("");
}

export const eventTypes = ["Friends", "Family", "College", "Office", "Custom"];

export const blankEvent = () => ({
  id: newId(), code: newCode(), status: "draft", createdAt: new Date().toISOString(),
  name: "", type: "Friends", description: "", theme: "Classic Christmas",
  dates: { open: "", close: "", reveal: "", exchange: "" }, mode: "physical",
  budgetMin: 300, budgetMax: 1000, giftTheme: "", giftKind: "either", restrictions: "", delivery: "in-person",
  limit: 20, rules: { noSelf: true, avoidPrevious: true, allowLate: false, exclusions: [] },
  participants: [], assignments: {}, previous: {}, questions: [], announcements: [], revealMode: "", thanks: [],
});

export const blankWishlist = () => ({ interests: "", colours: "", categories: "", dislikes: "", links: "", notes: "" });

export function newParticipant(name, email) {
  return { id: newId(), name: name.trim(), email: email.trim().toLowerCase(), wishlist: blankWishlist(), giftStatus: "not-started", joined: false };
}

export const giftStatuses = {
  "not-started": "Not started", planned: "Planned", purchased: "Purchased", wrapped: "Wrapped", delivered: "Delivered",
};

/** Random derangement honouring exclusion pairs and previous matches. Returns null when impossible. */
export function drawNames(event) {
  const people = event.participants.map((p) => p.id);
  if (people.length < 3) return { error: "Add at least 3 participants before drawing." };
  const banned = new Set();
  for (const [a, b] of event.rules.exclusions) { banned.add(a + ">" + b); banned.add(b + ">" + a); }
  if (event.rules.avoidPrevious) for (const [g, r] of Object.entries(event.previous || {})) banned.add(g + ">" + r);
  const ok = (g, r) => !(event.rules.noSelf && g === r) && !banned.has(g + ">" + r);

  for (let attempt = 0; attempt < 400; attempt++) {
    const pool = [...people].sort(() => Math.random() - 0.5);
    const taken = new Set();
    const result = {};
    const givers = [...people].sort(() => Math.random() - 0.5);
    const place = (i) => {
      if (i === givers.length) return true;
      const g = givers[i];
      const options = pool.filter((r) => !taken.has(r) && ok(g, r)).sort(() => Math.random() - 0.5);
      for (const r of options) { taken.add(r); result[g] = r; if (place(i + 1)) return true; taken.delete(r); delete result[g]; }
      return false;
    };
    if (place(0)) return { assignments: result };
  }
  return { error: "These exclusion rules leave no valid draw. Remove an exclusion pair and try again." };
}

const idea = (title, note, price) => ({ title, note, price });

/** Offline gift ideas from wishlist text. Optional: the draw and tracking never depend on this. */
export function giftIdeas(person, event) {
  const split = (s) => (s || "").split(/[,\n]/).map((x) => x.trim()).filter(Boolean);
  const interests = split(person.wishlist.interests);
  const colours = split(person.wishlist.colours);
  const avoid = split(person.wishlist.dislikes).map((d) => d.toLowerCase());
  const max = Number(event.budgetMax) || 1000;
  const min = Number(event.budgetMin) || 0;
  const mid = Math.round((min + max) / 2 / 50) * 50;
  const colour = colours[0] ? colours[0].toLowerCase() + " " : "";
  const topics = interests.length ? interests : ["something cosy"];
  const clean = (list) => list.filter((g) => !avoid.some((a) => a && (g.title + g.note).toLowerCase().includes(a)));

  const personal = clean(topics.slice(0, 3).map((t) => idea(
    "A " + colour + t + " gift set", "Built around their interest in " + t + ".", Math.min(max, mid + 100))));
  const diy = clean([
    idea("Handwritten memory jar", "Fill a jar with notes about moments you have shared.", 100),
    idea("Custom playlist and card", "Pick songs tied to " + topics[0] + " and add a printed track list.", 150),
    idea("Baked treat box", "Homemade cookies in a " + (colour || "festive ") + "tin.", 250),
  ]);
  const budget = clean([
    idea("Scented candle", "A warm winter scent.", Math.max(min, 299)),
    idea("Mini plant with a mug", "A small desk plant in a ceramic mug.", Math.max(min, 349)),
    idea("Notebook and pen set", "Good for any " + topics[0] + " plans.", Math.max(min, 249)),
  ]).filter((g) => g.price <= max);
  const products = clean(topics.slice(0, 2).map((t) => idea(
    "Search: best " + t + " gifts under INR " + max, "Use the budget filter on your usual store.", max)));
  const messages = [
    "Wishing you a season full of warm moments. From your Secret Santa.",
    "Chosen with you in mind. Hope it brings a smile.",
    "A little something for " + (topics[0] || "you") + ". Merry Christmas!",
  ];
  return { personal, diy, budget, products, messages };
}

export function stageOf(event) {
  if (event.status === "completed") return "Completed";
  if (event.status === "revealed") return "Reveal in progress";
  if (event.status === "drawn") return "Names drawn";
  if (event.status === "open") return "Registration open";
  return "Draft";
}

export const inr = (n) => "INR " + Number(n || 0).toLocaleString("en-IN");
