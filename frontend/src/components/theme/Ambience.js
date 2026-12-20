"use client";

import { useEffect, useRef } from "react";
import { createWinter } from "./winter";
import { useFestiveTheme } from "./FestiveTheme";

const TAU = Math.PI * 2;
const rnd = (a, b = 0) => b + Math.random() * (a - b || a);

function star(ctx, r, inner = 0.38) {
  ctx.beginPath();
  for (let i = 0; i < 8; i++) {
    const rad = i % 2 ? r * inner : r;
    const a = (i * Math.PI) / 4 - Math.PI / 2;
    ctx.lineTo(Math.cos(a) * rad, Math.sin(a) * rad);
  }
  ctx.closePath();
}

const motifs = {
  snowflake: { count: 26, make: (W, H, c) => ({ x: rnd(W), y: rnd(H), s: rnd(7, 16), vy: rnd(0.25, 0.7), vx: rnd(-0.1, 0.1), vr: rnd(-0.008, 0.008), c: c[3] }),
    draw(ctx, p) { ctx.strokeStyle = p.c; ctx.lineWidth = 1.3; ctx.lineCap = "round"; ctx.globalAlpha = 0.5;
      for (let i = 0; i < 6; i++) { ctx.rotate(Math.PI / 3); ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, p.s);
        ctx.moveTo(0, p.s * 0.55); ctx.lineTo(p.s * 0.28, p.s * 0.8); ctx.moveTo(0, p.s * 0.55); ctx.lineTo(-p.s * 0.28, p.s * 0.8); ctx.stroke(); } } },
  sparkle: { count: 30, make: (W, H, c) => ({ x: rnd(W), y: rnd(H), s: rnd(4, 11), vy: rnd(-0.35, -0.08), vx: rnd(-0.06, 0.06), vr: 0, c: c[Math.floor(rnd(4))], ph: rnd(TAU) }),
    draw(ctx, p, t) { ctx.fillStyle = p.c; ctx.globalAlpha = 0.25 + 0.45 * (0.5 + 0.5 * Math.sin(t / 500 + p.ph)); star(ctx, p.s, 0.25); ctx.fill(); } },
  kite: { count: 9, make: (W, H, c) => ({ x: rnd(W), y: rnd(H), s: rnd(11, 20), vy: rnd(-0.28, -0.1), vx: rnd(0.15, 0.4), vr: 0, c: c[Math.floor(rnd(4))], ph: rnd(TAU) }),
    draw(ctx, p, t) { ctx.rotate(0.35 + Math.sin(t / 900 + p.ph) * 0.12); ctx.globalAlpha = 0.6; ctx.fillStyle = p.c;
      ctx.beginPath(); ctx.moveTo(0, -p.s); ctx.lineTo(p.s * 0.65, 0); ctx.lineTo(0, p.s * 1.1); ctx.lineTo(-p.s * 0.65, 0); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = "rgba(255,255,255,.7)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(0, -p.s); ctx.lineTo(0, p.s * 1.1); ctx.moveTo(-p.s * 0.65, 0); ctx.lineTo(p.s * 0.65, 0); ctx.stroke();
      ctx.strokeStyle = p.c; ctx.beginPath(); ctx.moveTo(0, p.s * 1.1);
      for (let i = 1; i <= 6; i++) ctx.lineTo(Math.sin(t / 300 + i + p.ph) * 4, p.s * 1.1 + i * 6); ctx.stroke(); } },
  tricolour: { count: 34, make: (W, H, c) => ({ x: rnd(W), y: rnd(H), s: rnd(4, 8), vy: rnd(0.3, 0.8), vx: rnd(-0.15, 0.15), vr: rnd(-0.03, 0.03), c: [c[0], "#d8dde8", c[2]][Math.floor(rnd(3))] }),
    draw(ctx, p) { ctx.fillStyle = p.c; ctx.globalAlpha = 0.6; ctx.fillRect(-p.s / 2, -p.s, p.s, p.s * 2); } },
  colour: { count: 9, make: (W, H, c) => ({ x: rnd(W), y: rnd(H), s: rnd(50, 110), vy: rnd(-0.12, 0.12), vx: rnd(-0.12, 0.12), vr: 0, c: c[Math.floor(rnd(4))] }),
    draw(ctx, p) { const g = ctx.createRadialGradient(0, 0, 0, 0, 0, p.s); g.addColorStop(0, p.c + "55"); g.addColorStop(1, p.c + "00"); ctx.fillStyle = g; ctx.globalAlpha = 1; ctx.beginPath(); ctx.arc(0, 0, p.s, 0, TAU); ctx.fill(); } },
  ember: { count: 30, make: (W, H, c) => ({ x: rnd(W), y: rnd(H), s: rnd(3, 9), vy: rnd(-0.55, -0.15), vx: rnd(-0.1, 0.1), vr: 0, c: c[Math.floor(rnd(4))], ph: rnd(TAU) }),
    draw(ctx, p, t) { const a = 0.35 + 0.4 * (0.5 + 0.5 * Math.sin(t / 420 + p.ph)); const g = ctx.createRadialGradient(0, 0, 0, 0, 0, p.s * 3);
      g.addColorStop(0, p.c); g.addColorStop(0.35, p.c + "88"); g.addColorStop(1, p.c + "00"); ctx.fillStyle = g; ctx.globalAlpha = a; ctx.beginPath(); ctx.arc(0, 0, p.s * 3, 0, TAU); ctx.fill(); } },
  crescent: { count: 20, make: (W, H, c) => ({ x: rnd(W), y: rnd(H), s: rnd(6, 15), vy: rnd(0.08, 0.3), vx: rnd(-0.08, 0.08), vr: rnd(-0.004, 0.004), c: c[Math.floor(rnd(4))], ph: rnd(TAU), moon: Math.random() < 0.4 }),
    draw(ctx, p, t) { ctx.fillStyle = p.c; ctx.globalAlpha = 0.28 + 0.4 * (0.5 + 0.5 * Math.sin(t / 700 + p.ph));
      if (p.moon) { ctx.beginPath(); ctx.arc(0, 0, p.s, 0, TAU); ctx.arc(p.s * 0.4, -p.s * 0.1, p.s * 0.85, 0, TAU, true); ctx.fill("evenodd"); } else { star(ctx, p.s * 0.55, 0.4); ctx.fill(); } } },
  snowdot: { count: 70, make: (W, H) => ({ x: rnd(W), y: rnd(H), s: rnd(1.2, 3.4), vy: rnd(0.35, 1.1), vx: rnd(-0.22, 0.22), vr: 0 }),
    draw(ctx, p) { ctx.fillStyle = "#fff"; ctx.globalAlpha = 0.5 + p.s * 0.1; ctx.beginPath(); ctx.arc(0, 0, p.s, 0, TAU); ctx.fill(); } },
  petal: { count: 26, make: (W, H, c) => ({ x: rnd(W), y: rnd(H), s: rnd(6, 12), vy: rnd(0.25, 0.65), vx: rnd(-0.25, 0.25), vr: rnd(-0.02, 0.02), c: c[Math.floor(rnd(4))], ph: rnd(TAU) }),
    draw(ctx, p, t) { ctx.fillStyle = p.c; ctx.globalAlpha = 0.5; ctx.scale(1, 0.55 + 0.35 * Math.sin(t / 600 + p.ph)); ctx.beginPath(); ctx.ellipse(0, 0, p.s, p.s * 0.55, 0, 0, TAU); ctx.fill(); } },
};

/* Cursor trail shape per festival: colour dust for Holi, petals for Navratri, sparks for Diwali... */
const TRAIL = { colour: "dust", petal: "petal", kite: "diamond", tricolour: "flag", ember: "spark", crescent: "star", sparkle: "star", snowflake: "star" };

const SNOWY = ".jm-card,.jm-nav-item.is-active,.jm-santa-choice,.jm-snowy,.jm-button--primary,.jm-button--secondary";

/** The snow trim sitting on top of a card or button under the pointer, if any. Pressing it picks the snow up. */
function findLedge(x, y) {
  for (const el of document.querySelectorAll(SNOWY)) {
    if (el.hasAttribute("data-snow-taken")) continue;
    const r = el.getBoundingClientRect();
    if (!r.width || x < r.left + 6 || x > r.right - 6 || y > r.top + 1 || y < r.top - 22) continue;
    const h = parseFloat(getComputedStyle(el, "::before").height) || 0;
    if (h < 3 || y < r.top - h - 5) continue;
    return {
      top: r.top - 1, left: r.left + 4, right: r.right - 4, max: Math.max(7, Math.min(20, 5 + h * 1.3)),
      onTake: () => { el.setAttribute("data-snow-taken", ""); setTimeout(() => el.removeAttribute("data-snow-taken"), 9000); },
    };
  }
  return null;
}

export default function Ambience() {
  const { id, palette } = useFestiveTheme();
  const ref = useRef(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas.getContext("2d");
    const motif = motifs[palette.motif];
    const colours = palette.lights;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const winter = palette.motif === "snowflake";
    let W = 0, H = 0, raf = 0, parts = [], bursts = [], scene = null;

    const size = () => {
      W = window.innerWidth; H = window.innerHeight;
      canvas.width = W * dpr; canvas.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (winter) { scene = createWinter(W, H); if (process.env.NODE_ENV !== "production") window.__jmScene = scene; return; }
      const n = Math.round(motif.count * Math.min(1, (W * H) / 1000000 + 0.3));
      parts = Array.from({ length: n }, () => ({ rot: rnd(TAU), m: motif, ...motif.make(W, H, colours) }));
      if (palette.snow) {
        const sn = motifs.snowdot, k = Math.round(sn.count * Math.min(1, (W * H) / 1000000 + 0.3));
        for (let i = 0; i < k; i++) parts.push({ rot: 0, m: sn, ...sn.make(W, H, colours) });
      }
    };

    const burst = (x, y, n, power) => {
      for (let i = 0; i < n; i++) {
        const a = rnd(TAU), v = rnd(power * 0.4, power);
        bursts.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - power * 0.4, life: 1, d: rnd(0.012, 0.025), s: rnd(3, 7),
          c: [...colours, palette.gold][Math.floor(rnd(5))], rect: Math.random() < 0.5, r: rnd(TAU) });
      }
    };
    const interactive = (el) => el?.closest?.("a,button,input,select,textarea,label,summary,[role=tab],[role=button],[contenteditable]");
    let consumed = false;
    const onDown = (e) => {
      consumed = false;
      if (reduce) return;
      if (winter) {
        const mouse = e.pointerType === "mouse" && e.button === 0;
        const ledge = mouse ? findLedge(e.clientX, e.clientY) : null;
        const control = Boolean(interactive(e.target));
        const used = scene.down(e.clientX, e.clientY, { ledge, blocked: control || e.pointerType !== "mouse" || e.button !== 0 });
        // A flake drifting past a button still bursts, but the button gets its click.
        if (used === true || (used && !control)) { consumed = true; e.preventDefault(); }
        return;
      }
      burst(e.clientX, e.clientY, 9, 3.2);
    };
    let lastTrail = 0;
    const onMove = (e) => {
      if (reduce) return;
      if (winter) scene.move(e.clientX, e.clientY);
      const t = performance.now();
      if (e.pointerType === "mouse" && t - lastTrail > 28 && bursts.length < 260) {
        lastTrail = t;
        bursts.push({ x: e.clientX + rnd(-4, 4), y: e.clientY + rnd(-4, 4), vx: rnd(-0.4, 0.4), vy: rnd(-0.6, 0.1), life: 1, d: rnd(0.025, 0.04),
          s: rnd(2.5, 5.5), c: [...colours, palette.gold, "#ffffff"][Math.floor(rnd(6))], trail: TRAIL[palette.motif] ?? "star", float: true, r: rnd(TAU) });
      }
    };
    const onUp = () => { if (winter) scene.up(); };
    const onClick = (e) => { if (consumed) { consumed = false; e.stopImmediatePropagation(); e.preventDefault(); } };
    const onCelebrate = (e) => {
      if (reduce) return;
      const x = e.detail?.x ?? W / 2, y = e.detail?.y ?? H * 0.35;
      for (let k = 0; k < 4; k++) setTimeout(() => burst(x + rnd(-120, 120), y + rnd(-40, 40), 34, 7), k * 160);
    };

    const frame = (t) => {
      if (winter) { scene.step(t); scene.draw(ctx, t); } else ctx.clearRect(0, 0, W, H);
      for (const p of parts) {
        p.x += p.vx + Math.sin(t / 1800 + p.rot) * 0.12; p.y += p.vy; p.rot += p.vr;
        const m = 60;
        if (p.y > H + m) p.y = -m; else if (p.y < -m) p.y = H + m;
        if (p.x > W + m) p.x = -m; else if (p.x < -m) p.x = W + m;
        ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.rot); p.m.draw(ctx, p, t); ctx.restore();
      }
      bursts = bursts.filter((b) => b.life > 0);
      for (const b of bursts) {
        b.x += b.vx; b.y += b.vy; if (!b.float) b.vy += 0.12; b.vx *= 0.99; b.life -= b.d; b.r += 0.1;
        ctx.save(); ctx.globalAlpha = Math.max(b.life, 0); ctx.fillStyle = b.c; ctx.translate(b.x, b.y); ctx.rotate(b.r);
        if (b.trail) {
          const r = b.s * b.life + 1; ctx.shadowColor = b.c; ctx.shadowBlur = 8; ctx.beginPath();
          if (b.trail === "dust") { ctx.shadowBlur = 0; ctx.globalAlpha *= 0.6; ctx.arc(0, 0, r * 1.6, 0, TAU); }
          else if (b.trail === "petal") ctx.ellipse(0, 0, r * 1.5, r * 0.7, 0, 0, TAU);
          else if (b.trail === "diamond") { ctx.moveTo(0, -r * 1.4); ctx.lineTo(r, 0); ctx.lineTo(0, r * 1.6); ctx.lineTo(-r, 0); ctx.closePath(); }
          else if (b.trail === "flag") ctx.rect(-r / 2, -r, r, r * 2);
          else if (b.trail === "spark") { ctx.shadowBlur = 14; ctx.arc(0, 0, r * 0.6, 0, TAU); }
          else star(ctx, r, 0.3);
          ctx.fill();
        }
        else if (b.rect) ctx.fillRect(-b.s / 2, -b.s, b.s, b.s * 2); else { ctx.beginPath(); ctx.arc(0, 0, b.s / 1.6, 0, TAU); ctx.fill(); }
        ctx.restore();
      }
      if (!reduce) raf = requestAnimationFrame(frame);
    };

    size();
    frame(0);
    window.addEventListener("resize", size);
    window.addEventListener("pointerdown", onDown, true);
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onUp);
    window.addEventListener("click", onClick, true);
    window.addEventListener("jm-celebrate", onCelebrate);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", size);
      window.removeEventListener("pointerdown", onDown, true);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onUp);
      window.removeEventListener("click", onClick, true);
      window.removeEventListener("jm-celebrate", onCelebrate);
    };
  }, [id, palette]);

  return (
    <>
      <canvas ref={ref} className={"jm-ambience" + (palette.motif === "snowflake" ? " jm-ambience--front" : "")} aria-hidden="true" />
      {palette.motif === "snowflake" && <p className="jm-snow-hint" aria-hidden="true">Drag along the snow, on the ground or on a button, to roll a snowball. Tap a snowflake, candy or snowball.</p>}
    </>
  );
}
