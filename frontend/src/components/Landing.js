"use client";
import { useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { themes, autoTheme, daysUntil } from "@/lib/themes";
import Backdrop from "@/components/Backdrop";

const features = [
  { t: "Invitation reader", d: "Upload a card and get editable events for every ceremony." },
  { t: "Gift assistant", d: "Ideas for each event, with budget, status and deadlines." },
  { t: "Attendance planner", d: "See which events you can reach, and when to leave." },
  { t: "Secret Santa", d: "Draw names in a private room with budgets and wishlists." },
];

const steps = [
  { t: "Add your invitations", d: "Upload a card or type the details. You review everything before it is saved." },
  { t: "Prepare for each event", d: "Chat about gifts, set a budget, and track what is bought and delivered." },
  { t: "Get your plan", d: "See which events fit together and when to leave, with reminders on the day." },
];

const panel = "rounded-2xl border border-white/10 bg-black/40 backdrop-blur-md";

function subscribeToCalendar(callback) {
  window.addEventListener("focus", callback);
  return () => window.removeEventListener("focus", callback);
}

function getDay() {
  return new Date().toDateString();
}

export default function Landing() {
  const [selected, setId] = useState(null);
  const today = useSyncExternalStore(subscribeToCalendar, getDay, () => null);
  const id = selected ?? (today ? autoTheme() : "christmas");
  const t = themes[id];
  const days = today && t.date ? daysUntil(t.date[0], t.date[1]) : null;
  const solid = "rounded-full px-6 py-3 font-medium bg-[var(--accent)] text-[var(--on)]";
  const outline = "rounded-full border border-white/60 px-6 py-3 text-white";

  let chip = null;
  if (days !== null) {
    chip = days === 0 ? `${t.festival} is today` : `${days} ${days === 1 ? "day" : "days"} to ${t.festival}`;
  }

  return (
    <div style={{ "--accent": t.accent, "--on": t.on }}>
      <Backdrop theme={t} />
      <div className="relative z-10 text-white">
        <nav className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-6 pb-4 pt-12">
          <span className="text-2xl font-bold">Jashn Mate</span>
          <div className="flex flex-wrap items-center gap-2">
            <select aria-label="Festival theme" value={id} onChange={(e) => setId(e.target.value)}
              className="rounded-full border border-white/40 bg-black/45 px-4 py-2 text-white">
              {Object.entries(themes).map(([k, v]) => (
                <option key={k} value={k} className="text-black">{v.name}</option>
              ))}
            </select>
            <Link href="/login" className={outline}>Sign in</Link>
          </div>
        </nav>

        <section className="mx-auto flex min-h-[68vh] max-w-5xl items-center px-6 py-10">
          <div className="max-w-xl">
            {chip && <span className="mb-4 inline-block rounded-full bg-black/40 px-4 py-1 text-sm">{chip}</span>}
            <h1 className="mb-4 text-4xl font-bold leading-tight md:text-6xl">{t.title}</h1>
            <p className="mb-7 max-w-[46ch] text-lg text-white/90">{t.sub}</p>
            <div className="flex flex-wrap gap-3">
              <Link href="/login" className={solid}>Start planning</Link>
              <Link href="/login" className={outline}>I have an account</Link>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-5xl px-6 py-10">
          <h2 className="text-3xl font-bold">One place for every celebration</h2>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {features.map((f) => (
              <div key={f.t} className={`${panel} p-5`} style={{ borderTop: "3px solid var(--accent)" }}>
                <h3 className="text-lg font-bold">{f.t}</h3>
                <p className="mt-1 text-sm text-white/75">{f.d}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="mx-auto max-w-5xl px-6 py-10">
          <h2 className="text-3xl font-bold">How it works</h2>
          <div className={`${panel} mt-6 grid gap-6 p-6 md:grid-cols-3`}>
            {steps.map((s, i) => (
              <div key={s.t} className="flex gap-4">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full font-bold bg-[var(--accent)] text-[var(--on)]">{i + 1}</span>
                <div>
                  <h3 className="text-lg font-bold">{s.t}</h3>
                  <p className="mt-1 text-sm text-white/75">{s.d}</p>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="mx-auto max-w-5xl px-6 py-10">
          <div className={`${panel} flex flex-wrap items-center justify-between gap-4 p-8`}>
            <div>
              <h2 className="text-2xl font-bold">Plan your next celebration</h2>
              <p className="mt-1 text-white/75">Sign in and add your first event in a minute.</p>
            </div>
            <Link href="/login" className={solid}>Start planning</Link>
          </div>
        </section>

        <p className="px-6 pb-10 pt-4 text-center text-sm text-white/60">Demo build for Winter Hacks.</p>
      </div>
    </div>
  );
}