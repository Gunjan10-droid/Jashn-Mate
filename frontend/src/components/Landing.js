"use client";
import Link from "next/link";
import { useSyncExternalStore } from "react";
import { Gift, Route, ScrollText, Shuffle } from "lucide-react";
import { themes } from "@/lib/themes";
import { useFestiveTheme } from "@/components/theme/FestiveTheme";
import Backdrop from "@/components/Backdrop";

const features = [
  { t: "Invitation reader", d: "Upload a card and get editable events for every ceremony.", icon: ScrollText },
  { t: "Gift assistant", d: "Ideas for each event, with budget, status and deadlines.", icon: Gift },
  { t: "Attendance planner", d: "See which events you can reach, and when to leave.", icon: Route },
  { t: "Secret Santa", d: "Draw names in a private room with budgets and wishlists.", icon: Shuffle },
];

const steps = [
  { t: "Add your invitations", d: "Upload a card or type the details. You review everything before it is saved." },
  { t: "Prepare for each event", d: "Chat about gifts, set a budget, and track what is bought and delivered." },
  { t: "Get your plan", d: "See which events fit together and when to leave, with reminders on the day." },
];

const BOKEH = Array.from({ length: 18 }, (_, i) => ({ x: (i * 53) % 100, y: (i * 37) % 92, s: 46 + ((i * 29) % 110), d: 13 + (i % 5) * 3, z: 0.4 + ((i * 7) % 10) / 10 }));

const tick = (fn) => { const t = setInterval(fn, 1000); return () => clearInterval(t); };
const nowSec = () => Math.floor(Date.now() / 1000);

/** Live countdown to the festival. Renders nothing on the server, so the first frame matches. */
function Countdown({ theme }) {
  const now = useSyncExternalStore(tick, nowSec, () => 0);
  if (!now || !theme.date) return null;
  const [m, d] = theme.date, n = new Date(now * 1000);
  let target = new Date(n.getFullYear(), m - 1, d);
  if (n - target >= 86400000) target = new Date(n.getFullYear() + 1, m - 1, d);
  if (target <= n) return <p className="jm-countdown jm-countdown--today">{theme.festival} is today</p>;
  const left = Math.floor((target - n) / 1000);
  const parts = [[Math.floor(left / 86400), "days"], [Math.floor(left / 3600) % 24, "hours"], [Math.floor(left / 60) % 60, "min"], [left % 60, "sec"]];
  return (
    <div className="jm-countdown">
      <span className="sr-only">{parts[0][0]} days until {theme.festival}</span>
      {parts.map(([v, label]) => (
        <span key={label} className="jm-cd-unit" aria-hidden="true">
          <span key={v} className="jm-cd-num">{String(v).padStart(2, "0")}</span>
          <span className="jm-cd-label">{label}</span>
        </span>
      ))}
      <span className="jm-cd-to" aria-hidden="true">until {theme.festival}</span>
    </div>
  );
}

const panel = "jm-snowy rounded-2xl border border-white/10 bg-black/40 backdrop-blur-md";

export default function Landing() {
  const { id, setMode, palette } = useFestiveTheme();
  // Christmas gets its snow from the site-wide scene, so the landing backdrop skips its own.
  const t = id === "christmas" ? { ...themes[id], scene: "none" } : themes[id];
  const solid = "jm-snowy jm-snow-sm jm-magnet jm-glow-btn rounded-full px-6 py-3 font-medium bg-[var(--accent)] text-[var(--on)]";
  const outline = "jm-snowy jm-snow-sm jm-magnet rounded-full border border-white/60 px-6 py-3 text-white";


  return (
    <div style={{ "--accent": t.accent, "--on": t.on }}>
      {id === "christmas"
        ? <Backdrop theme={t} />
        : <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 bg-black/35 md:bg-gradient-to-r md:from-black/60 md:via-black/20 md:to-transparent" />}
      <div className="jm-bokeh" aria-hidden="true">
        {BOKEH.map((b, i) => (
          <span key={i} style={{ left: b.x + "%", top: b.y + "%", width: b.s, height: b.s, "--c": palette.lights[i % 4], "--z": b.z, animationDuration: b.d + "s", animationDelay: -i * 1.3 + "s" }} />
        ))}
      </div>
      <div className="relative z-10 text-white">
        <nav className="jm-nav mx-auto mt-8 flex max-w-5xl flex-wrap items-center justify-between gap-3">
          <span className="jm-display text-2xl">Jashn Mate</span>
          <div className="flex flex-wrap items-center gap-2">
            <select aria-label="Festival theme" value={id} onChange={(e) => setMode(e.target.value)}
              className="jm-select">
              {Object.entries(themes).map(([k, v]) => (
                <option key={k} value={k} className="text-black">{v.name}</option>
              ))}
            </select>
            <Link href="/login" className={outline}>Sign in</Link>
          </div>
        </nav>

        <section className="mx-auto flex min-h-[68vh] max-w-5xl items-center px-6 py-10">
          <div className="max-w-xl">
            <Countdown theme={t} />
            <h1 className="jm-hero-title jm-display mb-5">
              {t.title.split(" ").map((w, i) => <span key={i}><span className="jm-word jm-foil" style={{ animationDelay: `${0.1 + i * 0.09}s`, "--wi": i }}>{w}</span>{" "}</span>)}
            </h1>
            <p className="mb-8 max-w-[44ch] text-lg leading-relaxed text-white/85">{t.sub}</p>
            <div className="flex flex-wrap gap-3">
              <Link href="/login" className={solid}>Start planning</Link>
              <Link href="/login" className={outline}>I have an account</Link>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-5xl px-6 pb-10 pt-16">
          <h2 className="jm-display text-3xl md:text-4xl">One place for every celebration</h2>
          <ul className="jm-tags">
            {features.map((f, i) => {
              const Icon = f.icon;
              return (
                <li key={f.t} className="jm-tag" style={{ "--tilt": `${[-3, 2, -1.5, 3][i]}deg`, "--drop": `${[30, 46, 36, 52][i]}px` }}>
                  <div className="jm-tag-card">
                    <span className="jm-tag-hole" aria-hidden="true" />
                    <svg className="jm-tag-knot" viewBox="0 0 40 30" aria-hidden="true"><path d="M20 4c-9 -5 -17 2 -11 8c4 4 10 1 11 -8c1 9 7 12 11 8c6 -6 -2 -13 -11 -8zM19 6l-6 22M21 6l7 21" /></svg>
                    <Icon className="jm-tag-icon" aria-hidden="true" />
                    <h3>{f.t}</h3>
                    <p>{f.d}</p>
                  </div>
                </li>
              );
            })}
          </ul>
        </section>

        <section className="mx-auto max-w-5xl px-6 py-10">
          <h2 className="jm-display text-3xl md:text-4xl">How it works</h2>
          <ol className={`jm-steps ${panel} mt-8 p-7 md:p-9`}>
            {steps.map((s, i) => (
              <li key={s.t} className="jm-step">
                <span className="jm-step-num" aria-hidden="true">{i + 1}</span>
                <h3>{s.t}</h3>
                <p>{s.d}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="mx-auto max-w-5xl px-6 py-10">
          <div className={`${panel} flex flex-wrap items-center justify-between gap-4 p-8`}>
            <div>
              <h2 className="jm-display text-2xl md:text-3xl">Plan your next celebration</h2>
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