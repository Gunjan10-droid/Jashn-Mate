"use client";

import { useEffect } from "react";

const TILT = ".jm-card, .jm-fancy, .jm-santa-choice";
const MAGNET = ".jm-button, .jm-magnet";

/**
 * Site-wide pointer polish, done with one set of listeners instead of per-component code:
 * cards tilt toward the cursor with a moving spotlight, buttons lean toward the cursor,
 * and every press sends out a soft ring.
 */
export default function FancyFx() {
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let card = null, btn = null, raf = 0, last = null;

    const reset = (el, props) => props.forEach((p) => el.style.removeProperty(p));

    const apply = () => {
      raf = 0;
      const e = last; if (!e) return;
      const root = document.documentElement.style;
      root.setProperty("--px", (e.clientX / window.innerWidth).toFixed(3));
      root.setProperty("--py", (e.clientY / window.innerHeight).toFixed(3));
      const t = e.target instanceof Element ? e.target : null;
      const nextCard = t?.closest(TILT) ?? null;
      if (card && card !== nextCard) reset(card, ["--rx", "--ry", "--tx", "--ty"]);
      card = nextCard;
      if (card) {
        const r = card.getBoundingClientRect();
        const px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height;
        const k = Math.min(1, 380 / Math.max(r.width, r.height)); // big panels barely tilt
        card.style.setProperty("--rx", `${((px - 0.5) * 7 * k).toFixed(2)}deg`);
        card.style.setProperty("--ry", `${((0.5 - py) * 7 * k).toFixed(2)}deg`);
        card.style.setProperty("--tx", `${(px * 100).toFixed(1)}%`);
        card.style.setProperty("--ty", `${(py * 100).toFixed(1)}%`);
      }
      const nextBtn = t?.closest(MAGNET) ?? null;
      if (btn && btn !== nextBtn) reset(btn, ["--bx", "--by"]);
      btn = nextBtn;
      if (btn) {
        const r = btn.getBoundingClientRect();
        btn.style.setProperty("--bx", `${(((e.clientX - r.left) / r.width - 0.5) * 6).toFixed(1)}px`);
        btn.style.setProperty("--by", `${(((e.clientY - r.top) / r.height - 0.5) * 5).toFixed(1)}px`);
      }
    };
    const onMove = (e) => { last = e; if (!raf) raf = requestAnimationFrame(apply); };
    const onLeave = () => { if (card) reset(card, ["--rx", "--ry", "--tx", "--ty"]); if (btn) reset(btn, ["--bx", "--by"]); card = btn = null; };
    const onDown = (e) => {
      if (e.button !== 0) return;
      const ring = document.createElement("span");
      ring.className = "jm-press-ring";
      ring.style.left = e.clientX + "px"; ring.style.top = e.clientY + "px";
      document.body.appendChild(ring);
      ring.addEventListener("animationend", () => ring.remove());
    };

    window.addEventListener("pointermove", onMove, { passive: true });
    document.documentElement.addEventListener("pointerleave", onLeave);
    window.addEventListener("pointerdown", onDown, { passive: true });
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("pointermove", onMove);
      document.documentElement.removeEventListener("pointerleave", onLeave);
      window.removeEventListener("pointerdown", onDown);
    };
  }, []);
  return null;
}
