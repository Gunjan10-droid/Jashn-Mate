"use client";
import { useEffect, useRef } from "react";

const HOLI = ["#FF2E93", "#FFD400", "#00C2FF", "#7CFF4D", "#FF7A00", "#A55BFF"];
const TRI = ["#FF9933", "#FFFFFF", "#138808"];
const KITE = ["#F2C230", "#E8553B", "#FFFFFF", "#2A9560", "#FF7AB6"];
const GLOW = ["255,170,60", "255,120,40", "255,210,90"];

export default function FestiveScene({ scene, pointer }) {
  const ref = useRef(null);

  useEffect(() => {
    const c = ref.current;
    const ctx = c.getContext("2d");
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const rnd = (n) => Math.random() * n;
    const pick = (a) => a[Math.floor(Math.random() * a.length)];
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    let W = 0, H = 0, frame = 0, raf = 0, ps = [];

    const size = () => {
      W = window.innerWidth; H = window.innerHeight;
      c.width = W * dpr; c.height = H * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    const depth = () => 0.25 + rnd(0.75);
    const dot = (x, y, r) => { ctx.beginPath(); ctx.arc(x, y, r, 0, 6.283); ctx.fill(); };

    const fire = () => {
      const cx = 80 + rnd(W - 160), cy = 60 + rnd(H * 0.5), h = rnd(360), k = 0.6 + rnd(0.7);
      for (let i = 0; i < 48; i++) {
        const a = (i * Math.PI * 2) / 48, s = (1.2 + rnd(1.8)) * k;
        ps.push({ x: cx, y: cy, vx: Math.cos(a) * s, vy: Math.sin(a) * s, l: 1, h });
      }
    };
    const splash = () => {
      const cx = rnd(W), cy = H * 0.2 + rnd(H * 0.6);
      for (let i = 0; i < 34; i++) {
        const a = rnd(6.283), s = 0.8 + rnd(3.2);
        ps.push({ x: cx, y: cy, vx: Math.cos(a) * s, vy: Math.sin(a) * s, r: 3 + rnd(9), l: 1, c: pick(HOLI) });
      }
    };

    const init = () => {
      ps = [];
      if (scene === "snow") ps = Array.from({ length: 150 }, () => { const z = depth(); return { x: rnd(W), y: rnd(H), z, r: (1 + rnd(2)) * (0.5 + z), v: (0.3 + rnd(0.8)) * (0.4 + z), s: rnd(6.28) }; });
      if (scene === "sparkle") ps = Array.from({ length: 110 }, () => { const z = depth(); return { x: rnd(W), y: rnd(H), z, r: (1 + rnd(2)) * (0.5 + z), v: (0.15 + rnd(0.5)) * (0.4 + z), s: rnd(6.28) }; });
      if (scene === "kites") ps = Array.from({ length: 9 }, (_, i) => { const z = depth(); return { x: rnd(W), y: 40 + rnd(H * 0.65), z, size: 12 + z * 30, v: (0.25 + rnd(0.5)) * (0.4 + z), c: KITE[i % KITE.length], s: rnd(6.28) }; });
      if (scene === "confetti") ps = Array.from({ length: 110 }, () => { const z = depth(); return { x: rnd(W), y: rnd(H), z, w: (4 + rnd(5)) * (0.5 + z), h: (8 + rnd(8)) * (0.5 + z), v: (0.5 + rnd(1)) * (0.4 + z), rot: rnd(6.28), vr: rnd(0.08) - 0.04, c: pick(TRI), s: rnd(6.28) }; });
      if (scene === "lanterns") ps = Array.from({ length: 36 }, () => { const z = depth(); return { x: rnd(W), y: rnd(H), z, r: (10 + rnd(14)) * (0.4 + z), v: (0.2 + rnd(0.4)) * (0.4 + z), c: pick(GLOW), s: rnd(6.28) }; });
      if (scene === "fireworks") { fire(); fire(); }
      if (scene === "holi") { splash(); splash(); splash(); }
      ps.sort((a, b) => (a.z || 0) - (b.z || 0));
    };

    const draw = () => {
      ctx.clearRect(0, 0, W, H);
      ctx.globalAlpha = 1;
      ctx.globalCompositeOperation = "source-over";
      const px = pointer?.current?.x || 0, py = pointer?.current?.y || 0;

      if (scene === "snow") {
        ctx.fillStyle = "#fff";
        ps.forEach((p) => {
          p.y += p.v; p.x += Math.sin(frame / 60 + p.s) * 0.35 * p.z;
          if (p.y > H + 5) { p.y = -5; p.x = rnd(W); }
          ctx.globalAlpha = 0.25 + 0.7 * p.z;
          dot(p.x + px * 28 * p.z, p.y + py * 14 * p.z, p.r);
        });
      } else if (scene === "sparkle") {
        ps.forEach((p) => {
          p.y -= p.v; if (p.y < -5) { p.y = H + 5; p.x = rnd(W); }
          ctx.globalAlpha = (0.25 + 0.75 * Math.abs(Math.sin(frame / 30 + p.s))) * (0.4 + 0.6 * p.z);
          ctx.fillStyle = "#F5C542";
          dot(p.x + px * 24 * p.z, p.y + py * 12 * p.z, p.r);
        });
      } else if (scene === "kites") {
        ps.forEach((p) => {
          p.x += p.v; p.y += Math.sin(frame / 50 + p.s) * 0.4 * p.z;
          if (p.x > W + 80) p.x = -80;
          const x = p.x + px * 30 * p.z, y = p.y + py * 15 * p.z, s = p.size;
          ctx.globalAlpha = 0.55 + 0.45 * p.z;
          ctx.strokeStyle = "rgba(255,255,255,.7)"; ctx.lineWidth = 1;
          ctx.beginPath(); ctx.moveTo(x, y + s);
          ctx.quadraticCurveTo(x - s, y + s + 40 * p.z, x - 2.2 * s, y + s + 95 * p.z); ctx.stroke();
          ctx.fillStyle = p.c; ctx.beginPath();
          ctx.moveTo(x, y - s); ctx.lineTo(x + s * 0.7, y); ctx.lineTo(x, y + s); ctx.lineTo(x - s * 0.7, y);
          ctx.closePath(); ctx.fill();
        });
      } else if (scene === "confetti") {
        ps.forEach((p) => {
          p.y += p.v; p.rot += p.vr; p.x += Math.sin(frame / 70 + p.s) * 0.5 * p.z;
          if (p.y > H + 10) { p.y = -10; p.x = rnd(W); }
          ctx.globalAlpha = 0.45 + 0.55 * p.z;
          ctx.save(); ctx.translate(p.x + px * 24 * p.z, p.y + py * 12 * p.z); ctx.rotate(p.rot);
          ctx.fillStyle = p.c; ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h); ctx.restore();
        });
      } else if (scene === "lanterns") {
        ps.forEach((p) => {
          p.y -= p.v; p.x += Math.sin(frame / 80 + p.s) * 0.3;
          if (p.y < -40) { p.y = H + 40; p.x = rnd(W); }
          const x = p.x + px * 26 * p.z, y = p.y + py * 13 * p.z, a = 0.35 + 0.5 * p.z;
          const g = ctx.createRadialGradient(x, y, 0, x, y, p.r);
          g.addColorStop(0, `rgba(${p.c},${a})`); g.addColorStop(1, `rgba(${p.c},0)`);
          ctx.fillStyle = g; dot(x, y, p.r);
        });
      } else if (scene === "fireworks") {
        if (frame % 70 === 0) fire();
        ps = ps.filter((p) => p.l > 0);
        ps.forEach((p) => {
          p.vy += 0.03; p.x += p.vx; p.y += p.vy; p.l -= 0.012;
          ctx.globalAlpha = Math.max(p.l, 0);
          ctx.fillStyle = `hsl(${p.h},90%,62%)`; dot(p.x + px * 10, p.y + py * 6, 2);
        });
      } else if (scene === "holi") {
        if (frame % 55 === 0) splash();
        ps = ps.filter((p) => p.l > 0);
        ctx.globalCompositeOperation = "lighter";
        ps.forEach((p) => {
          p.x += p.vx; p.y += p.vy; p.vx *= 0.96; p.vy = p.vy * 0.96 + 0.01; p.l -= 0.008;
          ctx.globalAlpha = Math.max(p.l, 0) * 0.55;
          ctx.fillStyle = p.c; dot(p.x + px * 10, p.y + py * 6, p.r * (1 + (1 - p.l) * 0.8));
        });
      }
      frame++;
    };

    const loop = () => { if (!document.hidden) draw(); raf = requestAnimationFrame(loop); };
    const onResize = () => { size(); init(); };

    size(); init();
    if (reduce) draw(); else loop();
    window.addEventListener("resize", onResize);
    return () => { cancelAnimationFrame(raf); window.removeEventListener("resize", onResize); };
  }, [scene, pointer]);

  return <canvas ref={ref} aria-hidden="true" className="absolute inset-0 h-full w-full" />;
}