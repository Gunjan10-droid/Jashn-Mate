"use client";
import { useEffect, useState } from "react";
import { festivals, nextDate } from "@/lib/festivals";
import { listPlans, savePlan, deletePlan } from "@/lib/festivalStore";

const ACTIVITIES = ["Family dinner", "Gift exchange", "Games", "Outing", "Decorating", "Movie night", "Cooking together", "Pooja or ceremony"];
const SPLIT = [["Food and sweets", 0.4], ["Gifts", 0.25], ["Travel", 0.15], ["Decor and activities", 0.2]];
const inr = (n) => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(n);
const pretty = (d) => new Date(d + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

export default function FestivalMode() {
  const [plans, setPlans] = useState([]);
  const [pick, setPick] = useState("Christmas");
  const [custom, setCustom] = useState("");
  const [date, setDate] = useState("");
  const [people, setPeople] = useState(4);
  const [budget, setBudget] = useState(5000);
  const [acts, setActs] = useState([]);
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    listPlans().then(setPlans);
    setDate(nextDate(12, 25));
  }, []);

  function choose(name) {
    setPick(name);
    const f = festivals.find((x) => x.name === name);
    if (f && f.m) setDate(nextDate(f.m, f.d));
    else setDate("");
  }

  const toggle = (a) => setActs((cur) => (cur.includes(a) ? cur.filter((x) => x !== a) : [...cur, a]));

  async function submit(e) {
    e.preventDefault();
    setError("");
    const name = pick === "Custom" ? custom.trim() : pick;
    if (!name) return setError("Enter a festival name.");
    if (!date) return setError("Choose a date.");
    const n = Number(people);
    const b = Number(budget);
    if (!Number.isInteger(n) || n < 1 || n > 200) return setError("Number of people must be between 1 and 200.");
    if (!(b > 0)) return setError("Enter a budget above zero.");
    await savePlan({ id: crypto.randomUUID(), festival: name, date, people: n, budget: b, activities: acts, notes: notes.trim(), createdAt: Date.now() });
    setPlans(await listPlans());
    setActs([]);
    setNotes("");
  }

  async function remove(id) {
    await deletePlan(id);
    setPlans(await listPlans());
  }

  const input = "mt-1 w-full rounded-lg border border-muted/40 bg-bg px-3 py-2 text-text";
  const sorted = [...plans].sort((a, b) => a.date.localeCompare(b.date));

  return (
    <div>
      <h1 className="text-3xl font-bold">Festival mode</h1>
      <p className="mt-1 text-muted">Plan a celebration with people you know. Pick the festival, headcount, budget and what you want to do.</p>

      <form onSubmit={submit} className="mt-6 max-w-2xl rounded-2xl bg-surface p-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="text-sm text-muted">Festival
            <select className={input} value={pick} onChange={(e) => choose(e.target.value)}>
              {festivals.map((f) => <option key={f.name} value={f.name}>{f.name}</option>)}
              <option value="Custom">Other (type below)</option>
            </select>
          </label>
          <label className="text-sm text-muted">Date
            <input className={input} type="date" value={date} onChange={(e) => setDate(e.target.value)} />
          </label>
          {pick === "Custom" && (
            <label className="text-sm text-muted sm:col-span-2">Festival name
              <input className={input} value={custom} onChange={(e) => setCustom(e.target.value)} />
            </label>
          )}
          <label className="text-sm text-muted">Number of people
            <input className={input} type="number" min="1" max="200" value={people} onChange={(e) => setPeople(e.target.value)} />
          </label>
          <label className="text-sm text-muted">Total budget (INR)
            <input className={input} type="number" min="1" value={budget} onChange={(e) => setBudget(e.target.value)} />
          </label>
        </div>

        <fieldset className="mt-5">
          <legend className="text-sm text-muted">What do you want to do together?</legend>
          <div className="mt-2 flex flex-wrap gap-2">
            {ACTIVITIES.map((a) => (
              <button type="button" key={a} onClick={() => toggle(a)} aria-pressed={acts.includes(a)}
                className={`rounded-full border px-4 py-1 text-sm ${acts.includes(a) ? "border-primary bg-primary" : "border-muted/50"}`}>
                {a}
              </button>
            ))}
          </div>
        </fieldset>

        <label className="mt-5 block text-sm text-muted">Notes (optional)
          <textarea className={input} rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} />
        </label>

        <p className="mt-3 min-h-5 text-sm text-red-300" role="alert">{error}</p>
        <button className="mt-2 rounded-full bg-primary px-6 py-3 font-medium">Save plan</button>
      </form>

      <h2 className="mt-10 text-2xl font-bold">Your plans</h2>
      {sorted.length === 0 && <p className="mt-2 text-muted">No plans yet. Save your first one above.</p>}
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        {sorted.map((p) => (
          <div key={p.id} className="rounded-2xl bg-surface p-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-xl font-bold">{p.festival}</h3>
                <p className="text-sm text-muted">{pretty(p.date)} · {p.people} {p.people === 1 ? "person" : "people"}</p>
              </div>
              <button onClick={() => remove(p.id)} className="text-sm text-muted underline">Delete</button>
            </div>
            <p className="mt-3">Budget {inr(p.budget)} · about {inr(p.budget / p.people)} per person</p>
            <ul className="mt-3 space-y-1 text-sm">
              {SPLIT.map(([label, share]) => (
                <li key={label} className="flex justify-between"><span className="text-muted">{label}</span><span>{inr(p.budget * share)}</span></li>
              ))}
            </ul>
            <p className="mt-1 text-xs text-muted">A starting split to adjust, not a rule.</p>
            {p.activities.length > 0 && <p className="mt-3 text-sm">{p.activities.join(", ")}</p>}
            {p.notes && <p className="mt-2 text-sm text-muted">{p.notes}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}
