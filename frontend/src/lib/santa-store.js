// Helpers shared by the Secret Santa screens. Exchanges are stored by the API (backend/santa),
// which also runs the draw and decides what each person may see.

const uid = (n = 8) => Math.random().toString(36).slice(2, 2 + n);
export const newId = () => uid(10);

export const eventTypes = ["Friends", "Family", "College", "Office", "Custom"];

export const blankEvent = () => ({
  id: newId(), status: "draft",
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
