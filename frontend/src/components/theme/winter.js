"use client";

const TAU = Math.PI * 2;
const rnd = (a, b) => a + Math.random() * (b - a);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const STEP = 4;
const MAX_PILE = 58;
const GLITTER = ["#ffffff", "#dff3ff", "#ffe28a", "#ffb3d9", "#9fe3ff", "#c9b6ff"];

/**
 * Christmas scene drawn on one canvas: falling snow that settles into a drift, detailed flakes,
 * candy, a snowman, gingerbread cookies and pine cones. The drift can be rolled into snowballs;
 * snowballs burst when touched and flakes burst into glitter when clicked.
 */
export function createWinter(W, H) {
  const n = Math.ceil(W / STEP) + 1;
  const base = new Float32Array(n);
  const pile = new Float32Array(n);
  for (let i = 0; i < n; i++) { base[i] = 9 + 3 * Math.sin(i * 0.07) + 2 * Math.sin(i * 0.19 + 1); pile[i] = base[i]; }
  let melting = false;
  const sc = clamp(W / 1400, 0.75, 1.15);
  const sidebar = W >= 1024 ? 270 : 30;

  const idx = (x) => clamp(Math.round(x / STEP), 0, n - 1);
  const height = (x) => pile[idx(x)];

  const spawn = (p, top) => { p.x = rnd(0, W); p.y = top ? rnd(-80, -10) : rnd(-20, H); return p; };
  const parts = [];
  const add = (kind, count, make) => { for (let i = 0; i < count; i++) parts.push(spawn({ kind, ph: rnd(0, TAU), ...make() }, false)); };
  const count = (c) => Math.max(4, Math.round(c * Math.min(1, (W * H) / 900000 + 0.35)));
  add("dot", count(80), () => { const z = rnd(0.3, 1); return { z, r: rnd(1.1, 3.1) * z + 0.4, vy: rnd(0.5, 1.2) * (0.5 + z), vx: rnd(-0.1, 0.1) }; });
  add("flake", count(14), () => { const z = rnd(0.5, 1); return { z, s: rnd(9, 19) * z, vy: rnd(0.3, 0.75), vx: rnd(-0.1, 0.1), rot: rnd(0, TAU), vr: rnd(-0.01, 0.01) }; });
  add("cane", count(7), () => ({ z: 1, s: rnd(18, 28), vy: rnd(0.35, 0.7), vx: rnd(-0.1, 0.1), rot: rnd(-0.6, 0.6), green: Math.random() < 0.3 }));
  add("mint", count(7), () => ({ z: 1, s: rnd(7, 11), vy: rnd(0.4, 0.8), vx: rnd(-0.1, 0.1), rot: rnd(0, TAU), vr: rnd(-0.02, 0.02) }));
  const glints = Array.from({ length: 16 }, () => ({ i: Math.floor(rnd(0, n)), ph: rnd(0, TAU) }));

  // Ground decorations sit on the drift and stay clear of the sidebar.
  const place = (f) => clamp(f, sidebar, W - 40);
  const decor = [
    { kind: "cone", x: place(W * 0.3), s: 1.0 * sc },
    { kind: "cookie", x: place(W * 0.42), s: 1.0 * sc, flip: false },
    { kind: "cone", x: place(W * 0.58), s: 0.8 * sc },
    { kind: "cone", x: place(W - 190 * sc), s: 0.85 * sc },
    { kind: "cookie", x: place(W - 128 * sc), s: 0.95 * sc, flip: true },
    { kind: "cookie", x: place(W - 100 * sc), s: 0.8 * sc, flip: false },
    { kind: "snowman", x: place(W - 62 * sc), s: 0.78 * sc, hop: 0 },
  ];

  const balls = [];
  const fx = [];
  let rolling = null;

  const bump = (x, amount, spread = 7) => {
    const i = idx(x);
    for (let j = -6; j <= 6; j++) { const k = i + j; if (k >= 0 && k < n) pile[k] = Math.max(base[k] * 0.35, pile[k] + amount * Math.exp(-(j * j) / spread)); }
  };

  function land(x) {
    const room = Math.max(0, 1 - height(x) / MAX_PILE) ** 1.4;
    bump(x, rnd(9, 15) * room);
  }

  function puff(x, y, r) {
    for (let i = 0; i < 26; i++) {
      const a = rnd(0, TAU), v = rnd(0.8, 3.6);
      fx.push({ t: "puff", x: x + Math.cos(a) * r * 0.5, y: y + Math.sin(a) * r * 0.5, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 1.2, s: rnd(2, 5 + r / 6), life: 1, d: rnd(0.016, 0.03) });
    }
  }

  function glitter(x, y) {
    for (let i = 0; i < 48; i++) {
      const a = rnd(0, TAU), v = rnd(0.8, 5.2);
      fx.push({ t: "glit", x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 0.6, s: rnd(2, 5.5), c: GLITTER[Math.floor(rnd(0, GLITTER.length))],
        rot: rnd(0, TAU), vr: rnd(-0.2, 0.2), ph: rnd(0, TAU), life: 1, d: rnd(0.009, 0.018) });
    }
  }

  const burstBall = (b) => { puff(b.x, b.y, b.r); balls.splice(balls.indexOf(b), 1); };

  function step(t) {
    for (const p of parts) {
      p.y += p.vy;
      p.x += p.vx + Math.sin(t / 1600 + p.ph) * (p.kind === "dot" ? 0.25 : 0.4);
      if (p.rot !== undefined) p.rot += p.kind === "cane" ? Math.sin(t / 1200 + p.ph) * 0.01 : p.vr;
      if (p.kind === "dot" && p.y >= H - height(p.x) - 1) { land(p.x); spawn(p, true); }
      else if (p.y > H + 50) spawn(p, true);
      if (p.x < -40) p.x = W + 30; else if (p.x > W + 40) p.x = -30;
    }
    let peak = 0;
    for (let i = 0; i < n; i++) if (pile[i] > peak) peak = pile[i];
    if (peak > MAX_PILE * 0.92) melting = true; else if (peak < MAX_PILE * 0.5) melting = false;
    let prev = pile[0];
    for (let i = 1; i < n - 1; i++) {
      const cur = pile[i];
      pile[i] = cur + ((prev + pile[i + 1]) / 2 - cur) * 0.05;
      if (melting) pile[i] -= (pile[i] - base[i]) * 0.012;
      prev = cur;
    }
    for (const b of balls) {
      if (b === rolling?.ball) continue;
      b.vy += 0.38; b.x += b.vx; b.y += b.vy;
      const ground = H - height(b.x);
      if (b.y + b.r >= ground) {
        b.y = ground - b.r;
        b.vy = Math.abs(b.vy) > 2.4 ? -b.vy * 0.36 : 0;
        b.vx += (height(b.x - 8) - height(b.x + 8)) * 0.02;
        b.vx *= 0.985;
        if (Math.abs(b.vx) < 0.03 && b.vy === 0) b.vx = 0;
      }
      if (b.x < b.r) { b.x = b.r; b.vx = Math.abs(b.vx) * 0.5; } else if (b.x > W - b.r) { b.x = W - b.r; b.vx = -Math.abs(b.vx) * 0.5; }
      b.rot += b.vx / b.r;
    }
    for (const f of fx) {
      f.x += f.vx; f.y += f.vy; f.life -= f.d;
      if (f.t === "puff") { f.vy += 0.08; f.vx *= 0.97; } else { f.vy += 0.035; f.vx *= 0.975; f.rot += f.vr; }
    }
    for (let i = fx.length - 1; i >= 0; i--) if (fx[i].life <= 0) fx.splice(i, 1);
    for (const d of decor) if (d.hop) d.hop = Math.max(0, d.hop - 0.03);
  }

  /* ---- drawing ---- */
  function flake(ctx, p) {
    ctx.strokeStyle = "rgba(150,196,236,.85)"; ctx.lineWidth = Math.max(1, p.s / 11); ctx.lineCap = "round";
    ctx.shadowColor = "rgba(160,205,245,.9)"; ctx.shadowBlur = 6;
    for (let a = 0; a < 6; a++) {
      ctx.rotate(Math.PI / 3);
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, p.s);
      for (const [d, l] of [[0.4, 0.3], [0.68, 0.22]]) {
        ctx.moveTo(0, p.s * d); ctx.lineTo(p.s * l, p.s * (d + l * 0.8));
        ctx.moveTo(0, p.s * d); ctx.lineTo(-p.s * l, p.s * (d + l * 0.8));
      }
      ctx.stroke();
    }
    ctx.shadowBlur = 0; ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(0, 0, p.s * 0.1, 0, TAU); ctx.fill();
  }

  function cane(ctx, p) {
    const L = p.s, w = L * 0.26, r = L * 0.3, red = p.green ? "#2f9a6e" : "#e0364f";
    const path = () => { ctx.beginPath(); ctx.moveTo(0, L / 2); ctx.lineTo(0, -L / 2 + r); ctx.arc(r, -L / 2 + r, r, Math.PI, 0); };
    ctx.lineCap = "round"; ctx.lineJoin = "round";
    ctx.shadowColor = "rgba(0,0,0,.18)"; ctx.shadowBlur = 5; ctx.shadowOffsetY = 2;
    path(); ctx.strokeStyle = "#fff"; ctx.lineWidth = w; ctx.stroke();
    ctx.shadowColor = "transparent";
    path(); ctx.strokeStyle = red; ctx.lineWidth = w * 0.98; ctx.setLineDash([w * 0.62, w * 0.95]); ctx.lineCap = "butt"; ctx.stroke();
    ctx.setLineDash([]); ctx.lineCap = "round";
    path(); ctx.strokeStyle = "rgba(255,255,255,.55)"; ctx.lineWidth = w * 0.18; ctx.translate(-w * 0.22, 0); ctx.stroke();
  }

  function mint(ctx, p) {
    const r = p.s;
    ctx.shadowColor = "rgba(0,0,0,.18)"; ctx.shadowBlur = 5; ctx.shadowOffsetY = 2;
    ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill();
    ctx.shadowColor = "transparent";
    ctx.fillStyle = "#e0364f";
    for (let k = 0; k < 4; k++) { ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, r * 0.88, k * (TAU / 4), k * (TAU / 4) + TAU / 8); ctx.closePath(); ctx.fill(); }
    ctx.strokeStyle = "#fff"; ctx.lineWidth = r * 0.14; ctx.beginPath(); ctx.arc(0, 0, r * 0.9, 0, TAU); ctx.stroke();
    ctx.fillStyle = "rgba(255,255,255,.7)"; ctx.beginPath(); ctx.arc(-r * 0.35, -r * 0.4, r * 0.16, 0, TAU); ctx.fill();
  }

  const ball = (ctx, cx, cy, r, g) => {
    const grad = ctx.createRadialGradient(cx - r * 0.35, cy - r * 0.4, r * 0.1, cx, cy, r);
    grad.addColorStop(0, "#ffffff"); grad.addColorStop(1, g);
    ctx.fillStyle = grad; ctx.beginPath(); ctx.arc(cx, cy, r, 0, TAU); ctx.fill();
  };

  function snowman(ctx, d, t) {
    const s = d.s, hop = d.hop ? Math.abs(Math.sin(d.hop * Math.PI * 3)) * 14 * d.hop : 0;
    ctx.save(); ctx.translate(0, -hop);
    ctx.fillStyle = "rgba(90,120,160,.22)"; ctx.beginPath(); ctx.ellipse(0, 2 * s, 30 * s, 6 * s, 0, 0, TAU); ctx.fill();
    ctx.shadowColor = "rgba(90,120,160,.35)"; ctx.shadowBlur = 6;
    ball(ctx, 0, -21 * s, 22 * s, "#d3e3f3"); ball(ctx, 0, -55 * s, 16 * s, "#d3e3f3"); ball(ctx, 0, -79 * s, 12 * s, "#d3e3f3");
    ctx.shadowBlur = 0;
    // arms
    ctx.strokeStyle = "#6b4423"; ctx.lineCap = "round"; ctx.lineWidth = 2.2 * s;
    const sway = Math.sin(t / 700) * 0.06;
    for (const side of [-1, 1]) {
      ctx.save(); ctx.translate(side * 14 * s, -58 * s); ctx.rotate(side * (0.9 + sway));
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, -22 * s); ctx.moveTo(0, -13 * s); ctx.lineTo(side * 5 * s, -19 * s); ctx.stroke(); ctx.restore();
    }
    // scarf
    ctx.fillStyle = "#d8344a"; ctx.beginPath(); ctx.roundRect(-13 * s, -69 * s, 26 * s, 6 * s, 3 * s); ctx.fill();
    ctx.fillStyle = "#b32439"; ctx.beginPath(); ctx.roundRect(5 * s, -66 * s, 6 * s, 15 * s, 2 * s); ctx.fill();
    ctx.fillStyle = "#fff"; for (const y of [-68, -64]) ctx.fillRect(-13 * s, y * s, 26 * s, 1.1 * s);
    // face, buttons
    ctx.fillStyle = "#2a2f3a";
    for (const [x, y] of [[-4, -82], [4, -82]]) { ctx.beginPath(); ctx.arc(x * s, y * s, 1.5 * s, 0, TAU); ctx.fill(); }
    for (const y of [-5, -15, -26]) { ctx.beginPath(); ctx.arc(0, y * s - 28 * s, 1.8 * s, 0, TAU); ctx.fill(); }
    for (let k = -2; k <= 2; k++) { ctx.beginPath(); ctx.arc(k * 2.6 * s, (-75 + Math.abs(k) * -0.6) * s, 0.9 * s, 0, TAU); ctx.fill(); }
    ctx.fillStyle = "#f08a24"; ctx.beginPath(); ctx.moveTo(0, -80 * s); ctx.lineTo(11 * s, -78 * s); ctx.lineTo(0, -76.5 * s); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "rgba(255,130,150,.45)"; for (const x of [-7, 7]) { ctx.beginPath(); ctx.arc(x * s, -77 * s, 2.4 * s, 0, TAU); ctx.fill(); }
    // top hat
    ctx.fillStyle = "#23262f"; ctx.beginPath(); ctx.ellipse(0, -89 * s, 14 * s, 3.2 * s, 0, 0, TAU); ctx.fill();
    ctx.beginPath(); ctx.roundRect(-8 * s, -104 * s, 16 * s, 15 * s, 2 * s); ctx.fill();
    ctx.fillStyle = "#c2273a"; ctx.fillRect(-8 * s, -93 * s, 16 * s, 3 * s);
    ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.ellipse(0, -104 * s, 8 * s, 2 * s, 0, 0, TAU); ctx.fill();
    ctx.restore();
  }

  function cookie(ctx, d) {
    const s = d.s; if (d.flip) ctx.scale(-1, 1);
    const stroke = (w, c, f) => { ctx.strokeStyle = c; ctx.lineWidth = w * s; ctx.lineCap = "round"; f(); ctx.stroke(); };
    const limbs = () => {
      ctx.beginPath(); ctx.moveTo(0, -19 * s); ctx.lineTo(0, -8 * s);
      ctx.moveTo(-9 * s, -17 * s); ctx.lineTo(9 * s, -20 * s);
      ctx.moveTo(-2.5 * s, -9 * s); ctx.lineTo(-5 * s, 0); ctx.moveTo(2.5 * s, -9 * s); ctx.lineTo(5 * s, 0);
    };
    ctx.shadowColor = "rgba(90,60,30,.35)"; ctx.shadowBlur = 4;
    stroke(8.4, "#8a4f22", limbs); ctx.shadowBlur = 0;
    ctx.fillStyle = "#8a4f22"; ctx.beginPath(); ctx.arc(0, -27 * s, 7.2 * s, 0, TAU); ctx.fill();
    stroke(6.2, "#c98642", limbs);
    ctx.fillStyle = "#c98642"; ctx.beginPath(); ctx.arc(0, -27 * s, 6 * s, 0, TAU); ctx.fill();
    ctx.fillStyle = "#fff";
    for (const [x, y] of [[0, -16], [0, -12]]) { ctx.beginPath(); ctx.arc(x * s, y * s, 1.1 * s, 0, TAU); ctx.fill(); }
    ctx.fillStyle = "#3b2414"; for (const x of [-2.2, 2.2]) { ctx.beginPath(); ctx.arc(x * s, -28 * s, 0.8 * s, 0, TAU); ctx.fill(); }
    ctx.strokeStyle = "#fff"; ctx.lineWidth = 0.9 * s; ctx.beginPath(); ctx.arc(0, -26 * s, 2.4 * s, 0.2, Math.PI - 0.2); ctx.stroke();
    ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.1 * s; ctx.beginPath(); ctx.moveTo(-9 * s, -17 * s); ctx.lineTo(-7.5 * s, -17.4 * s); ctx.moveTo(9 * s, -20 * s); ctx.lineTo(7.5 * s, -19.6 * s); ctx.stroke();
    ctx.fillStyle = "#d8344a"; ctx.beginPath(); ctx.moveTo(0, -21 * s); ctx.lineTo(-4 * s, -23 * s); ctx.lineTo(-4 * s, -19 * s); ctx.closePath(); ctx.moveTo(0, -21 * s); ctx.lineTo(4 * s, -23 * s); ctx.lineTo(4 * s, -19 * s); ctx.closePath(); ctx.fill();
  }

  function cone(ctx, d) {
    const s = d.s;
    ctx.shadowColor = "rgba(60,40,20,.35)"; ctx.shadowBlur = 4;
    ctx.fillStyle = "#6e4222"; ctx.beginPath(); ctx.moveTo(0, 0); ctx.bezierCurveTo(-11 * s, -3 * s, -10 * s, -17 * s, 0, -24 * s); ctx.bezierCurveTo(10 * s, -17 * s, 11 * s, -3 * s, 0, 0); ctx.fill();
    ctx.shadowBlur = 0;
    ctx.strokeStyle = "#a9703a"; ctx.lineWidth = 1.2 * s; ctx.lineCap = "round";
    for (let r = 0; r < 5; r++) {
      const y = -3.5 * s - r * 4.4 * s, w = (8.2 - r * 1.35) * s;
      for (let c = -1; c <= 1; c++) { const x = c * w * 0.62; ctx.beginPath(); ctx.moveTo(x - w * 0.36, y); ctx.quadraticCurveTo(x, y + 3 * s, x + w * 0.36, y); ctx.stroke(); }
    }
    ctx.fillStyle = "rgba(255,255,255,.9)"; ctx.beginPath(); ctx.ellipse(0, -23 * s, 3.2 * s, 1.4 * s, 0, 0, TAU); ctx.fill();
  }

  function draw(ctx, t) {
    ctx.clearRect(0, 0, W, H);
    for (const p of parts) {
      ctx.save();
      if (p.kind === "dot") {
        ctx.globalAlpha = 0.3 + 0.55 * p.z; ctx.fillStyle = "#fff";
        if (p.z > 0.75) { ctx.shadowColor = "rgba(190,220,250,.9)"; ctx.shadowBlur = 6; }
        ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, TAU); ctx.fill();
      } else {
        ctx.translate(p.x, p.y); ctx.rotate(p.rot);
        ctx.globalAlpha = p.kind === "flake" ? 0.4 + 0.5 * p.z : 0.95;
        if (p.kind === "flake") flake(ctx, p); else if (p.kind === "cane") cane(ctx, p); else mint(ctx, p);
      }
      ctx.restore();
    }
    for (const d of decor) {
      ctx.save(); ctx.translate(d.x, H - Math.min(height(d.x), 24) + 5);
      if (d.kind === "snowman") snowman(ctx, d, t); else if (d.kind === "cookie") cookie(ctx, d); else cone(ctx, d);
      ctx.restore();
    }
    for (const b of balls) {
      ctx.save(); ctx.shadowColor = "rgba(90,120,160,.4)"; ctx.shadowBlur = 8; ctx.shadowOffsetY = 2;
      ball(ctx, b.x, b.y, b.r, "#cfe0f1"); ctx.shadowColor = "transparent";
      ctx.translate(b.x, b.y); ctx.rotate(b.rot); ctx.strokeStyle = "rgba(150,180,215,.55)"; ctx.lineWidth = Math.max(1, b.r * 0.08); ctx.lineCap = "round";
      for (const a of [0.5, 2.4, 4.3]) { ctx.beginPath(); ctx.arc(0, 0, b.r * 0.62, a, a + 0.9); ctx.stroke(); }
      ctx.restore();
    }
    ctx.save();
    const g = ctx.createLinearGradient(0, H - MAX_PILE - 6, 0, H);
    g.addColorStop(0, "rgba(255,255,255,.97)"); g.addColorStop(1, "rgba(206,224,243,.97)");
    ctx.shadowColor = "rgba(120,160,205,.45)"; ctx.shadowBlur = 16; ctx.shadowOffsetY = -3;
    ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(0, H + 2);
    for (let i = 0; i < n; i++) ctx.lineTo(i * STEP, H - pile[i]);
    ctx.lineTo(W + STEP, H + 2); ctx.closePath(); ctx.fill();
    ctx.restore();
    for (const s of glints) {
      const a = 0.5 + 0.5 * Math.sin(t / 500 + s.ph); if (a < 0.55) continue;
      ctx.save(); ctx.translate(s.i * STEP, H - pile[s.i] + 3); ctx.globalAlpha = a; ctx.fillStyle = "#fff"; ctx.shadowColor = "#bfe0ff"; ctx.shadowBlur = 8;
      ctx.beginPath(); for (let k = 0; k < 8; k++) { const rr = k % 2 ? 1.2 : 4.5, an = (k * Math.PI) / 4; ctx.lineTo(Math.cos(an) * rr, Math.sin(an) * rr); }
      ctx.closePath(); ctx.fill(); ctx.restore();
    }
    for (const f of fx) {
      ctx.save(); ctx.globalAlpha = Math.max(0, f.life);
      if (f.t === "puff") { ctx.fillStyle = "#fff"; ctx.shadowColor = "rgba(150,190,230,.8)"; ctx.shadowBlur = 6; ctx.beginPath(); ctx.arc(f.x, f.y, f.s, 0, TAU); ctx.fill(); }
      else {
        ctx.globalAlpha *= 0.55 + 0.45 * Math.sin(t / 60 + f.ph); ctx.translate(f.x, f.y); ctx.rotate(f.rot);
        ctx.fillStyle = f.c; ctx.shadowColor = f.c; ctx.shadowBlur = 8; ctx.beginPath();
        for (let k = 0; k < 8; k++) { const rr = k % 2 ? f.s * 0.3 : f.s, an = (k * Math.PI) / 4; ctx.lineTo(Math.cos(an) * rr, Math.sin(an) * rr); }
        ctx.closePath(); ctx.fill();
      }
      ctx.restore();
    }
  }

  /* ---- interaction ---- */
  const now = () => performance.now();

  /** Returns true when the press was used by the scene (so the page should not also react),
      or "burst" when it only popped a passing flake or candy, which must not swallow a click on a control. */
  function down(x, y, { blocked, ledge }) {
    for (const b of [...balls].reverse()) if (Math.hypot(x - b.x, y - b.y) < b.r + 4) { burstBall(b); return true; }
    for (const p of [...parts].reverse()) {
      if (p.kind === "dot") continue;
      const reach = p.kind === "flake" ? p.s + 8 : p.kind === "cane" ? p.s * 0.75 + 8 : p.s + 6;
      if (Math.hypot(x - p.x, y - p.y) < reach) { glitter(p.x, p.y); spawn(p, true); return "burst"; }
    }
    const man = decor.find((d) => d.kind === "snowman");
    if (man && Math.abs(x - man.x) < 26 * man.s && y > H - 110 * man.s && y < H) { man.hop = 1; glitter(man.x, H - 90 * man.s); return true; }
    if (ledge) {
      if (balls.length >= 10) burstBall(balls[0]);
      const b = { x, y: ledge.top - 5, r: 5, vx: 0, vy: 0, rot: 0, safe: 0 };
      balls.push(b); rolling = { ball: b, lx: x, ly: y, vx: 0, vy: 0, ledge, taken: false };
      return true;
    }
    if (!blocked && y >= H - height(x) - 40) {
      if (balls.length >= 10) burstBall(balls[0]);
      const b = { x, y: H - height(x) - 6, r: 6, vx: 0, vy: 0, rot: 0, safe: 0 };
      balls.push(b); rolling = { ball: b, lx: x, ly: y, vx: 0, vy: 0 };
      return true;
    }
    return false;
  }

  function move(x, y) {
    if (rolling?.ledge) {
      const b = rolling.ball, r = rolling, L = r.ledge, dx = x - r.lx;
      const onLedge = x >= L.left && x <= L.right && y >= L.top - b.r - 16;
      if (onLedge && Math.abs(dx) > 0) {
        const grow = Math.min(L.max - b.r, Math.abs(dx) * 0.08);
        if (grow > 0) { b.r += grow; if (!r.taken) { r.taken = true; L.onTake?.(); } }
        b.rot += dx / b.r;
      }
      b.x = clamp(x, b.r, W - b.r);
      b.y = onLedge ? L.top - b.r + 3 : Math.min(y, H - height(b.x) - b.r + 3);
      r.vx = r.vx * 0.6 + (x - r.lx) * 0.4; r.vy = r.vy * 0.6 + (y - r.ly) * 0.4; r.lx = x; r.ly = y;
      return;
    }
    if (rolling) {
      const b = rolling.ball, r = rolling;
      const dx = x - r.lx;
      const surface = H - height(x) - b.r + 3;
      const onGround = y >= surface - 14;
      if (onGround && Math.abs(dx) > 0) {
        const supply = clamp(height(x) / 8, 0, 1);
        const grow = Math.min(36 - b.r, Math.abs(dx) * 0.07 * supply);
        if (grow > 0) { b.r += grow; bump(x, -grow * 5, 11); }
        b.rot += dx / b.r;
      }
      b.x = clamp(x, b.r, W - b.r);
      b.y = onGround ? H - height(b.x) - b.r + 3 : Math.min(y, surface);
      r.vx = r.vx * 0.6 + (x - r.lx) * 0.4; r.vy = r.vy * 0.6 + (y - r.ly) * 0.4; r.lx = x; r.ly = y;
      return;
    }
    const t = now();
    for (const b of [...balls]) if (t > b.safe && Math.hypot(x - b.x, y - b.y) < b.r) burstBall(b);
  }

  function up() {
    if (!rolling) return;
    const b = rolling.ball;
    b.vx = clamp(rolling.vx * 0.9, -14, 14); b.vy = clamp(rolling.vy * 0.9, -14, 14); b.safe = now() + 900;
    if (b.r < (rolling.ledge ? 6.5 : 8)) balls.splice(balls.indexOf(b), 1);
    rolling = null;
  }

  return { step, draw, down, move, up, debug: () => ({ parts, balls, fx: fx.length, rolling: Boolean(rolling), pile }) };
}
