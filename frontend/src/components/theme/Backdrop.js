"use client";

import { useSyncExternalStore } from "react";
import { usePathname } from "next/navigation";
import { themes } from "@/lib/themes";
import { TreeArt } from "@/components/ChristmasTree";
import { useFestiveTheme } from "./FestiveTheme";

/* Deterministic random so server and browser draw the same scene. */
const rng = (seed) => { let s = seed; return () => (s = (s * 16807) % 2147483647) / 2147483647; };
const f = (n) => Math.round(n * 10) / 10;
const W = 1440;
const H = 900;

const star4 = (x, y, r) => `M${f(x)} ${f(y - r)}L${f(x + r * 0.25)} ${f(y - r * 0.25)}L${f(x + r)} ${f(y)}L${f(x + r * 0.25)} ${f(y + r * 0.25)}L${f(x)} ${f(y + r)}L${f(x - r * 0.25)} ${f(y + r * 0.25)}L${f(x - r)} ${f(y)}L${f(x - r * 0.25)} ${f(y - r * 0.25)}Z`;

const pine = (x, y, h) =>
  `M${f(x)} ${f(y - h)}L${f(x + h * 0.28)} ${f(y - h * 0.58)}L${f(x + h * 0.15)} ${f(y - h * 0.58)}L${f(x + h * 0.34)} ${f(y - h * 0.26)}L${f(x + h * 0.19)} ${f(y - h * 0.26)}L${f(x + h * 0.4)} ${f(y)}L${f(x - h * 0.4)} ${f(y)}L${f(x - h * 0.19)} ${f(y - h * 0.26)}L${f(x - h * 0.34)} ${f(y - h * 0.26)}L${f(x - h * 0.15)} ${f(y - h * 0.58)}L${f(x - h * 0.28)} ${f(y - h * 0.58)}Z`;

/* Shared props: a balloon floating up and a bird gliding across. */
function balloon(x, c, i, d, dl) {
  return (
    <g key={"bl" + i} className="jm-bk-rise" style={{ "--d": d + "s", "--dl": -dl + "s" }}>
      <g transform={`translate(${x} ${H + 70})`}>
        <path d="M0 2q-7 18 3 36q8 14 -2 28" stroke="#fff" strokeOpacity=".45" fill="none" />
        <ellipse cy="-26" rx="21" ry="26" fill={c} /><ellipse cx="-7" cy="-35" rx="5" ry="9" fill="#fff" opacity=".38" /><path d="M-4 1l4 -5l4 5z" fill={c} />
      </g>
    </g>
  );
}
function bird(i, y, d, dl, c, sc = 1) {
  return (
    <g key={"bd" + i} className="jm-bk-drift" style={{ "--d": d + "s", "--dl": -dl + "s" }}>
      <g transform={`translate(0 ${y}) scale(${sc})`}><g className="jm-bk-flap" style={{ animationDelay: i * 0.27 + "s" }}>
        <path d="M-22 0q10 -14 22 -2q12 -12 22 2q-12 -4 -22 6q-10 -10 -22 -6z" fill={c} /></g></g>
    </g>
  );
}

function burst(cx, cy, r, color, n = 22, w = 2) {
  return (
    <g stroke={color} strokeWidth={w} strokeLinecap="round" fill={color}>
      {Array.from({ length: n }, (_, i) => {
        const a = (i / n) * Math.PI * 2;
        return <line key={i} x1={f(cx + Math.cos(a) * r * 0.45)} y1={f(cy + Math.sin(a) * r * 0.45)} x2={f(cx + Math.cos(a) * r)} y2={f(cy + Math.sin(a) * r)} />;
      })}
      {Array.from({ length: n }, (_, i) => {
        const a = ((i + 0.5) / n) * Math.PI * 2;
        return <circle key={i} cx={f(cx + Math.cos(a) * r * 1.12)} cy={f(cy + Math.sin(a) * r * 1.12)} r="2.4" stroke="none" />;
      })}
    </g>
  );
}

function Christmas({ p, dark, ink }) {
  const r = rng(11);
  const stars = Array.from({ length: 80 }, () => ({ x: r() * W, y: r() * 430, s: 0.6 + r() * 1.7, d: r() * 4 }));
  const back = Array.from({ length: 22 }, (_, i) => ({ x: 40 + i * 68 + r() * 30, y: 742 + Math.sin(i * 0.7) * 16, h: 110 + r() * 90 }));
  const mid = Array.from({ length: 15 }, (_, i) => ({ x: 20 + i * 100 + r() * 50, y: 812 + Math.sin(i) * 10, h: 120 + r() * 80 }));
  return (
    <>
      {stars.map((s, i) => <circle key={i} className="jm-bk-twk" style={{ animationDelay: s.d + "s" }} cx={f(s.x)} cy={f(s.y)} r={f(s.s)} fill={dark ? "#fff" : "#8fb0d0"} />)}
      <circle cx="1130" cy="170" r="120" fill="url(#bk-glow)" />
      <circle cx="1130" cy="170" r="46" fill={dark ? "#fff6d6" : "#ffe9a8"} />
      <circle cx="1146" cy="160" r="44" fill={dark ? "#0b1d33" : "#e6f0fa"} opacity="0" />
      <path d={`M0 770C200 705 430 748 700 716S1180 662 1440 735V${H}H0Z`} fill={dark ? "#12314b" : "#fff"} opacity={dark ? 1 : 0.7} />
      <g fill={ink} opacity={dark ? 0.75 : 1}>{back.map((t, i) => <path key={i} d={pine(t.x, t.y, t.h)} />)}</g>
      <path d={`M0 820C260 760 520 808 820 776S1250 740 1440 790V${H}H0Z`} fill={dark ? "#1b4260" : "#fff"} opacity={dark ? 1 : 0.9} />
      <g fill={ink} opacity={dark ? 0.9 : 1}>{mid.map((t, i) => <path key={i} d={pine(t.x, t.y, t.h)} />)}</g>
      <g transform="translate(230 792)"><rect x="-34" y="-34" width="68" height="40" fill={ink} /><path d="M-42 -32L0 -64L42 -32Z" fill={ink} />
        <rect x="-8" y="-24" width="16" height="18" rx="2" fill="#ffcf6b" className="jm-bk-twk" /></g>
      {dark && <g transform="translate(790 322) scale(.96)"><TreeArt /></g>}
      <path d={`M0 ${H - 70}C300 ${H - 120} 620 ${H - 60} 940 ${H - 100}S1300 ${H - 120} 1440 ${H - 80}V${H}H0Z`} fill="#fff" opacity={dark ? 0.95 : 0.85} />
    </>
  );
}

function NewYear({ p, dark, ink }) {
  const r = rng(5);
  let x = 0;
  const towers = [];
  while (x < W) { const w = 40 + r() * 70, h = 90 + r() * 250; towers.push({ x, w, h }); x += w + 4 + r() * 10; }
  return (
    <>
      {[[280, 230, 110, p.gold, 24, 0], [500, 110, 80, "#ff8fc8", 20, 1.3], [1170, 270, 130, "#7fd6ff", 26, 2.6], [980, 430, 60, "#a98bff", 16, 3.5], [520, 400, 70, "#9be58a", 18, 0.8]].map(([x, y, r, c, n, d], i) => (
        <g key={i} className="jm-bk-pop" style={{ animationDelay: d + "s" }}>{burst(x, y, r, c, n)}</g>))}
      <g transform="translate(720 118)">
        <circle r="62" fill="none" stroke={p.gold} strokeWidth="4" opacity=".9" /><circle r="52" fill={dark ? "#0b0a24" : "#fff"} opacity=".5" />
        {Array.from({ length: 12 }, (_, i) => <line key={i} x1="0" y1="-46" x2="0" y2={i % 3 ? -41 : -37} stroke={p.gold} strokeWidth={i % 3 ? 1.5 : 3} transform={`rotate(${i * 30})`} />)}
        <line y2="-30" stroke="#fff" strokeWidth="4" strokeLinecap="round" opacity=".9" /><line y2="-42" stroke="#fff" strokeWidth="3" strokeLinecap="round" transform="rotate(-8)" opacity=".9" />
        <g className="jm-bk-spin" style={{ animationDuration: "12s" }}><line y2="-46" stroke="#ff5d73" strokeWidth="2" strokeLinecap="round" /></g><circle r="4" fill={p.gold} />
      </g>
      {Array.from({ length: 36 }, (_, i) => <path key={i} className="jm-bk-twk" style={{ animationDelay: (i % 7) * 0.5 + "s" }} d={star4(r() * W, r() * 600, 3 + r() * 6)} fill={i % 2 ? p.gold : "#fff"} />)}
      <g fill={ink} opacity={dark ? 0.85 : 1}>{towers.map((t, i) => <rect key={i} x={f(t.x)} y={f(H - t.h)} width={f(t.w)} height={t.h} />)}</g>
      <g fill="#fff" opacity=".92">{towers.map((t, i) => <path key={i} d={`M${f(t.x - 2)} ${f(H - t.h)}q${f(t.w / 4)} -9 ${f(t.w / 2)} -4q${f(t.w / 4)} -6 ${f(t.w / 2 + 2)} 4v3h${f(-t.w - 2)}z`} />)}</g>
      <path d={`M0 ${H - 26}C240 ${H - 46} 520 ${H - 18} 800 ${H - 38}S1260 ${H - 40} 1440 ${H - 24}V${H}H0Z`} fill="#fff" opacity=".95" />
      {dark && towers.flatMap((t, i) => Array.from({ length: 4 }, (_, k) => <rect key={i + "-" + k} className="jm-bk-twk" style={{ animationDelay: ((i + k) % 5) * 0.6 + "s" }} x={f(t.x + 6 + (k % 2) * (t.w / 2 - 4))} y={f(H - t.h + 14 + Math.floor(k / 2) * 26)} width="6" height="9" fill={p.gold} opacity=".8" />))}
      {[[160, "#ff8fc8", 18, 0], [420, p.gold, 21, 7], [1020, "#7fd6ff", 19, 3], [1290, "#a98bff", 23, 11], [840, "#9be58a", 20, 15]].map(([x, c, d, dl], i) => balloon(x, c, i, d, dl))}
      <g transform={`translate(1190 ${H - 118})`}>
        {[-1, 1].map((s) => (
          <g key={s} className={s < 0 ? "jm-bk-clink-l" : "jm-bk-clink-r"}>
            <g transform={`translate(${s * 22} 0)`}>
              <path d="M-13 -86h26l-5 50q-8 10 -16 0z" fill="#ffe7a0" opacity=".9" /><path d="M-13 -86h26l-5 50q-8 10 -16 0z" fill="none" stroke="#fff" strokeOpacity=".7" strokeWidth="1.5" />
              <path d="M-11 -78h22" stroke="#fff" strokeOpacity=".8" strokeWidth="2" /><path d="M0 -30v38M-12 10h24" stroke="#fff" strokeOpacity=".8" strokeWidth="2" strokeLinecap="round" />
              {[0, 1, 2, 3].map((k) => <circle key={k} className="jm-bk-fizz" style={{ animationDelay: k * 0.5 + s * 0.2 + "s" }} cx={-4 + k * 3} cy="-44" r="1.6" fill="#fff" />)}
            </g>
          </g>
        ))}
        <g className="jm-bk-pop" style={{ animationDuration: "3.6s" }}>{burst(0, -96, 26, p.gold, 12, 1.5)}</g>
      </g>
    </>
  );
}

function Kite({ p, dark, ink }) {
  const spots = [[210, 190, 0], [520, 120, 1], [820, 250, 2], [1120, 150, 3], [1320, 320, 0], [380, 360, 2]];
  const wave = (y, a, op, fill) => <path d={`M0 ${y}C240 ${y - a} 480 ${y + a} 720 ${y}S1200 ${y - a} 1440 ${y}V${H}H0Z`} fill={fill} opacity={op} />;
  return (
    <>
      <circle cx="1080" cy="640" r="150" fill="url(#bk-sun)" /><circle cx="1080" cy="640" r="64" fill={p.gold} opacity=".95" />
      {spots.map(([x, y, c], i) => (
        <g key={i} className="jm-bk-float" style={{ animationDelay: i * 0.8 + "s", animationDuration: 6 + i + "s" }}>
          <path d={`M${x} ${y + 30}Q${x - 80} ${y + 260} 120 ${H}`} stroke={ink} strokeOpacity=".4" fill="none" />
          <path d={`M${x} ${y - 30}L${x + 24} ${y}L${x} ${y + 40}L${x - 24} ${y}Z`} fill={p.lights[c]} />
          <path d={`M${x} ${y - 30}V${y + 40}M${x - 24} ${y}H${x + 24}`} stroke="#fff" strokeOpacity=".6" />
          <path d={`M${x} ${y + 40}q8 14 0 26t0 26t0 26`} stroke={p.lights[(c + 1) % 4]} strokeWidth="3" fill="none" strokeLinecap="round" />
        </g>
      ))}
      {[[110, 0, 95], [330, 40, 120], [250, 70, 80]].map(([y, dl, d], i) => (
        <g key={"c" + i} className="jm-bk-drift" style={{ "--d": d + "s", "--dl": -dl + "s" }}>
          <g transform={`translate(0 ${y + i * 38})`} fill="#fff" opacity={dark ? 0.2 : 0.7}><ellipse rx="70" ry="20" /><ellipse cx="-34" cy="-8" rx="36" ry="22" /><ellipse cx="22" cy="-14" rx="40" ry="26" /></g></g>))}
      {[[200, 0, 46], [300, 14, 52], [420, 30, 40]].map(([y, dl, d], i) => (
        <g key={"b" + i} className="jm-bk-drift" style={{ "--d": d + "s", "--dl": -dl + "s" }}>
          <g transform={`translate(0 ${y})`}><g className="jm-bk-flap" style={{ animationDelay: i * 0.3 + "s" }}><path d="M-14 0q7 -10 14 0q7 -10 14 0" stroke={ink} strokeWidth="2.4" fill="none" strokeLinecap="round" /></g></g></g>))}
      {[[250, 0, 70, 2], [380, 25, 90, 0], [470, 50, 62, 3], [150, 35, 80, 1]].map(([y, dl, d, c], i) => (
        <g key={"k" + i} className="jm-bk-drift" style={{ "--d": d + "s", "--dl": -dl + "s" }}>
          <g transform={`translate(0 ${y}) scale(.7)`}><g className="jm-bk-float" style={{ animationDelay: i * 0.6 + "s" }}>
            <path d="M0 -30L24 0L0 40L-24 0Z" fill={p.lights[c]} /><path d="M0 -30V40M-24 0H24" stroke="#fff" strokeOpacity=".6" />
            <path d="M0 40q8 14 0 26t0 26t0 26" stroke={p.lights[(c + 2) % 4]} strokeWidth="3" fill="none" strokeLinecap="round" /></g></g></g>))}
      {wave(780, 24, dark ? 0.55 : 0.7, p.lights[3])}{wave(830, 20, dark ? 0.7 : 0.8, p.pine)}{wave(870, 14, dark ? 0.9 : 0.9, dark ? "#082a40" : p.navy)}
      <g fill={ink} opacity={dark ? 0.95 : 1}>
        {[[0, 150, 120], [160, 120, 170], [300, 170, 110], [490, 130, 150], [640, 190, 100], [850, 140, 160], [1010, 160, 120], [1190, 250, 140]].map(([x, w, h], i) => (
          <g key={"rf" + i}><rect x={x} y={H - h} width={w} height={h} /><rect x={x - 4} y={H - h - 10} width={w + 8} height="10" />
            {i % 3 === 0 && <rect x={x + w - 46} y={H - h - 38} width="30" height="28" rx="3" />}</g>
        ))}
      </g>
      {[[240, 160, 520, 160, 0], [910, 140, 1120, 150, 2]].map(([x, h, kx, ky, c], i) => (
        <g key={"fl" + i}>
          <path d={`M${x + 14} ${H - h - 66}Q${(x + kx) / 2} ${(H - h + ky) / 2 + 60} ${kx} ${ky + 40}`} stroke="#fff" strokeOpacity=".5" fill="none" />
          <g fill={ink}><circle cx={x} cy={H - h - 62} r="8" /><path d={`M${x - 9} ${H - h - 10}l3 -42h12l3 42z`} /><path d={`M${x + 4} ${H - h - 50}l12 -16`} stroke={ink} strokeWidth="4" strokeLinecap="round" /></g>
          <g transform={`translate(${x - 22} ${H - h - 24})`}><circle r="9" fill={p.lights[c + 1]} /><circle r="4" fill={ink} /></g>
          <g className="jm-bk-float" style={{ animationDelay: i + "s" }}><path d={`M${kx} ${ky}l22 26l-22 36l-22 -36z`} fill={p.lights[c]} /><path d={`M${kx} ${ky}v62M${kx - 22} ${ky + 26}h44`} stroke="#fff" strokeOpacity=".6" /></g>
        </g>
      ))}
    </>
  );
}

function Republic({ p, dark, ink }) {
  const spokes = Array.from({ length: 24 }, (_, i) => (i / 24) * Math.PI * 2);
  const stone = dark ? "#0a1426" : p.navy;
  return (
    <>
      <defs>
        <linearGradient id="rp-sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#ff9933" stopOpacity={dark ? 0.42 : 0.5} /><stop offset=".38" stopColor="#ff9933" stopOpacity="0" />
          <stop offset=".5" stopColor="#ffffff" stopOpacity={dark ? 0.06 : 0.3} /><stop offset=".62" stopColor="#138808" stopOpacity="0" />
          <stop offset="1" stopColor="#138808" stopOpacity={dark ? 0.45 : 0.4} />
        </linearGradient>
        {[["#ff9933", "a"], ["#ffffff", "b"], ["#22a045", "c"]].map(([c, k]) => <linearGradient key={k} id={"rp-t" + k} x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor={c} stopOpacity="0" /><stop offset="1" stopColor={c} stopOpacity=".95" /></linearGradient>)}
      </defs>
      <rect width={W} height={H} fill="url(#rp-sky)" />
      <g className="jm-bk-spin" transform="translate(1130 330)" stroke="#2d5fc0" fill="none" opacity={dark ? 0.5 : 0.6}>
        <circle r="170" strokeWidth="6" /><circle r="26" strokeWidth="5" /><circle r="146" strokeWidth="1.5" />
        {spokes.map((a, i) => <g key={i}><line x1={f(Math.cos(a) * 26)} y1={f(Math.sin(a) * 26)} x2={f(Math.cos(a) * 168)} y2={f(Math.sin(a) * 168)} strokeWidth="2.4" /><circle cx={f(Math.cos(a + 0.13) * 152)} cy={f(Math.sin(a + 0.13) * 152)} r="4" fill="#2d5fc0" stroke="none" /></g>)}
      </g>
      {[[0, 16, 0], [1, 19, 7]].map(([row, d, dl], i) => (
        <g key={"j" + i} className="jm-bk-drift" style={{ "--d": d + "s", "--dl": -dl + "s" }}>
          <g transform={`translate(0 ${170 + row * 150})`}>
            {[["a", -30, 26], ["b", 0, 0], ["c", 30, 26]].map(([k, dy, dx]) => (
              <g key={k} transform={`translate(${-dx} ${dy})`}>
                <rect x="-420" y="-5" width="392" height="10" rx="5" fill={`url(#rp-t${k})`} />
                <path d="M30 0L-6 -4L-20 -15L-15 -3L-26 -2L-31 -9L-35 -9L-31 0L-35 9L-31 9L-26 2L-15 3L-20 15L-6 4Z" fill={dark ? "#dfe6f0" : "#5d6676"} />
              </g>
            ))}
          </g></g>))}
      <g transform="translate(330 900)">
        <rect x="-200" y="-26" width="400" height="26" fill={stone} /><rect x="-176" y="-44" width="352" height="18" fill={stone} />
        <path d={`M-150 -44V-300H150V-44H70V-170A70 70 0 0 0 -70 -170V-44Z`} fill={stone} />
        <rect x="-166" y="-322" width="332" height="22" fill={stone} /><rect x="-120" y="-360" width="240" height="38" fill={stone} />
        <rect x="-80" y="-384" width="160" height="24" fill={stone} /><path d="M-36 -384Q0 -414 36 -384Z" fill={stone} />
        <g stroke={dark ? "#ffffff" : "#ffffff"} strokeOpacity=".14" fill="none"><path d="M-150 -250H150M-150 -200H-70M70 -200H150" /><path d="M-70 -170A70 70 0 0 1 70 -170" /></g>
        <g className="jm-bk-flick" style={{ transformOrigin: "50% 100%" }}><circle cy="-410" r="16" fill="url(#bk-glow)" /><path d="M0 -398c6 -8 6 -14 0 -22c-6 8 -6 14 0 22z" fill="#ffb23f" /></g>
      </g>
      <g stroke="#6b5a40" strokeOpacity=".5" fill="none"><path d="M0 40C240 90 480 0 720 40S1200 90 1440 40" /></g>
      {Array.from({ length: 22 }, (_, i) => <path key={i} d={`M${i * 68 + 8} ${46 + Math.sin(i * 0.5) * 14}h50l-25 38z`} fill={["#ff9933", "#ffffff", "#138808"][i % 3]} stroke="#d9dde6" strokeWidth=".6" />)}
      <g transform="translate(1340 430)"><rect x="-4" y="0" width="8" height="470" rx="3" fill={dark ? "#9aa1b0" : "#6b6f7a"} /><circle cy="-2" r="8" fill={p.gold} />
        <g transform="scale(-1 1)"><g className="jm-bk-wave"><rect x="4" y="8" width="150" height="34" fill="#ff9933" /><rect x="4" y="42" width="150" height="34" fill="#fff" /><rect x="4" y="76" width="150" height="34" fill="#138808" />
          <circle cx="79" cy="59" r="13" fill="none" stroke="#1d4fa8" strokeWidth="2" />{Array.from({ length: 12 }, (_, i) => <line key={i} x1="79" y1="59" x2="79" y2="46" stroke="#1d4fa8" strokeWidth="1" transform={`rotate(${i * 30} 79 59)`} />)}</g></g></g>
      {[[540, "#ff9933", 17, 0], [760, "#ffffff", 20, 6], [980, "#138808", 18, 12], [640, "#ff9933", 22, 15], [880, "#138808", 19, 3]].map(([x, c, d, dl], i) => balloon(x, c, i, d, dl))}
      {[[0, 260, 34, 0, 0.9], [1, 300, 40, 9, 0.7], [2, 230, 37, 20, 0.8]].map(([i, y, d, dl, sc]) => bird(i, y, d, dl, "#ffffff", sc))}
    </>
  );
}

function Holi({ p, dark }) {
  const r = rng(9);
  const blobs = [[220, 200, 220], [640, 90, 190], [1080, 220, 240], [1330, 520, 200], [150, 640, 230], [560, 700, 220], [900, 760, 200], [1260, 830, 170]];
  return (
    <>
      <g filter="url(#bk-blur)" opacity={dark ? 0.6 : 0.8}>{blobs.map(([x, y, rad], i) => <circle key={i} className="jm-bk-float" style={{ animationDelay: i * 0.7 + "s", animationDuration: 8 + i + "s" }} cx={x} cy={y} r={rad} fill={p.lights[i % 4]} />)}</g>
      <defs>{p.lights.map((c, i) => <radialGradient key={i} id={"hl-" + i}><stop offset="0" stopColor={c} stopOpacity=".95" /><stop offset=".6" stopColor={c} stopOpacity=".5" /><stop offset="1" stopColor={c} stopOpacity="0" /></radialGradient>)}</defs>
      {[[330, 330, 150, 0], [780, 520, 170, 1.4], [1130, 250, 160, 2.8], [560, 160, 120, 4.1], [1250, 640, 140, 0.7], [200, 650, 130, 2.1]].map(([x, y, r, d], i) => (
        <g key={"pop" + i} className="jm-bk-pop" style={{ animationDelay: d + "s", animationDuration: "6s" }}>
          <circle cx={x} cy={y} r={r} fill={`url(#hl-${i % 4})`} />
          {Array.from({ length: 14 }, (_, k) => { const a = (k / 14) * Math.PI * 2, rr = r * (0.9 + (k % 3) * 0.22); return <circle key={k} cx={f(x + Math.cos(a) * rr)} cy={f(y + Math.sin(a) * rr)} r={4 + (k % 4) * 2} fill={p.lights[(i + k) % 4]} />; })}
        </g>))}
      {[["M-20 860C200 560 420 560 640 800", 0], ["M1460 880C1250 580 1030 560 820 780", 2]].map(([d, c], i) => <path key={"w" + i} className="jm-bk-dash" d={d} stroke={p.lights[c + 1]} strokeWidth="7" strokeLinecap="round" fill="none" opacity=".75" style={{ animationDelay: i * 0.4 + "s" }} />)}
      {Array.from({ length: 14 }, (_, i) => <g key={"r" + i} className="jm-bk-rise" style={{ "--d": 9 + (i % 5) * 2 + "s", "--dl": -i * 1.1 + "s" }}><circle cx={60 + i * 100} cy={H} r={5 + (i % 3) * 3} fill={p.lights[i % 4]} /></g>)}
      {Array.from({ length: 90 }, (_, i) => <circle key={i} cx={f(r() * W)} cy={f(r() * H)} r={f(1 + r() * 3.4)} fill={p.lights[i % 4]} opacity={dark ? 0.7 : 0.75} />)}
      {[[230, 0], [560, 1], [900, 2], [1230, 3]].map(([x, k], i) => (
        <g key={"th" + i} transform={`translate(${x} ${H - 26})`}>
          <ellipse rx="90" ry="16" fill="#d9a441" /><ellipse rx="78" ry="11" fill="#f2c94c" />
          {[-44, 0, 44].map((dx, j) => <path key={j} d={`M${dx - 26} -4q26 -${34 + j * 4} 52 0z`} fill={p.lights[(k + j) % 4]} />)}
          <g className="jm-bk-pop" style={{ animationDuration: "4.2s", animationDelay: i * 0.9 + "s" }}><circle cy="-58" r="34" fill={`url(#hl-${k % 4})`} /></g>
        </g>
      ))}
      {[[120, 470, 0], [420, 560, 1], [1060, 520, 2], [1340, 430, 3]].map(([x, y, k], i) => (
        <g key={"wb" + i} className="jm-bk-float" style={{ animationDelay: i * 0.7 + "s", animationDuration: "5s" }}>
          <path d={`M${x} ${y - 24}c18 0 24 18 18 30c-6 12 -30 12 -36 0c-6 -12 0 -30 18 -30z`} fill={p.lights[k]} opacity=".9" /><path d={`M${x - 3} ${y + 12}l3 5l3 -5z`} fill={p.lights[k]} /><ellipse cx={x - 7} cy={y - 12} rx="4" ry="6" fill="#fff" opacity=".45" />
        </g>
      ))}
    </>
  );
}

function Diwali({ p, dark, ink }) {
  const r = rng(21);
  const petals = Array.from({ length: 16 }, (_, i) => (i / 16) * 360);
  return (
    <>
      <g className="jm-bk-spin" transform="translate(1180 300)" fill="none" stroke={p.gold} opacity={dark ? 0.55 : 0.9}>
        {[230, 190, 150, 105, 60].map((rad, i) => <circle key={i} r={rad} strokeWidth={i === 0 ? 2 : 1.4} strokeDasharray={i % 2 ? "3 9" : "none"} />)}
        {petals.map((a, i) => <ellipse key={i} cx="0" cy="-168" rx="16" ry="46" transform={`rotate(${a})`} strokeWidth="1.4" />)}
        {petals.map((a, i) => <circle key={i} cx="0" cy="-236" r="4" fill={p.gold} stroke="none" transform={`rotate(${a + 11})`} />)}
      </g>
      {[[300, 190, 100, p.lights[2], 22, 0], [720, 120, 70, p.lights[3], 18, 1.6], [980, 470, 60, "#ffd76a", 16, 3.1]].map(([x, y, r, c, n, d], i) => (
        <g key={i} className="jm-bk-pop" style={{ animationDelay: d + "s" }}>{burst(x, y, r, c, n)}</g>))}
      {[[420, 0], [880, 3.5], [1130, 6.2]].map(([x, dl], i) => <g key={"rk" + i} className="jm-bk-rise" style={{ "--d": "7s", "--dl": -dl + "s" }}><line x1={x} y1={H - 60} x2={x} y2={H - 20} stroke={p.gold} strokeWidth="3" strokeLinecap="round" /><circle cx={x} cy={H - 66} r="4" fill="#fff6c8" /></g>)}
      <g transform={`translate(720 ${H - 52}) scale(1 .36)`}>
        <g className="jm-bk-spin" style={{ animationDuration: "80s" }}>
          <circle r="170" fill="none" stroke={p.gold} strokeWidth="3" strokeDasharray="2 10" strokeLinecap="round" />
          {Array.from({ length: 16 }, (_, i) => <ellipse key={"o" + i} cx="0" cy="-128" rx="20" ry="40" fill={p.lights[i % 4]} transform={`rotate(${i * 22.5})`} />)}
          {Array.from({ length: 16 }, (_, i) => <circle key={"d" + i} cx="0" cy="-160" r="6" fill="#fff6c8" transform={`rotate(${i * 22.5 + 11.25})`} />)}
          {Array.from({ length: 8 }, (_, i) => <ellipse key={"i" + i} cx="0" cy="-62" rx="16" ry="30" fill={["#ff8a1f", "#d6336c"][i % 2]} transform={`rotate(${i * 45})`} />)}
          <circle r="34" fill={p.gold} /><circle r="18" fill="#d6336c" /><circle r="7" fill="#fff6c8" />
        </g>
      </g>
      {[160, 440, 760, 1010].map((x, i) => (
        <g key={i}><line x1={x} y1="0" x2={x} y2={150 + i * 36} stroke={p.gold} strokeOpacity=".6" />
          <g className="jm-bk-float" style={{ animationDelay: i * 0.5 + "s" }}><rect x={x - 16} y={150 + i * 36} width="32" height="44" rx="10" fill={p.lights[i % 4]} opacity=".95" /><circle cx={x} cy={172 + i * 36} r="40" fill="url(#bk-glow)" /></g></g>
      ))}
      <g fill={ink} opacity={dark ? 0.7 : 1}>
        <path d={`M0 ${H}V${H - 120}Q40 ${H - 190} 80 ${H - 120}V${H - 90}H160V${H - 150}Q200 ${H - 230} 240 ${H - 150}V${H}Z`} />
        <path d={`M1200 ${H}V${H - 110}Q1250 ${H - 200} 1300 ${H - 110}V${H - 150}Q1340 ${H - 230} 1380 ${H - 150}V${H}Z`} />
      </g>
      {Array.from({ length: 17 }, (_, i) => (
        <g key={i} transform={`translate(${42 + i * 86} ${H - 22})`}>
          <circle cy="-10" r="22" fill="url(#bk-glow)" className="jm-bk-flick" style={{ animationDelay: (i % 5) * 0.3 + "s" }} />
          <path d="M-16 -8Q0 10 16 -8Z" fill="#b4531f" /><path d="M0 -26C7 -18 6 -12 0 -9C-6 -12 -7 -18 0 -26Z" fill="#ff8a1f" className="jm-bk-flick" style={{ animationDelay: (i % 5) * 0.3 + "s" }} />
        </g>
      ))}
      {Array.from({ length: 30 }, (_, i) => <path key={i} className="jm-bk-twk" style={{ animationDelay: (i % 6) * 0.5 + "s" }} d={star4(r() * W, r() * 520, 3 + r() * 4)} fill={p.gold} opacity=".8" />)}
      <g>
        <path d="M0 6C360 26 1080 26 1440 6" stroke="#8a5a2b" strokeWidth="2" fill="none" />
        {Array.from({ length: 36 }, (_, i) => { const x = 20 + i * 40, y = 8 + Math.sin((i / 35) * Math.PI) * 12; return i % 2
          ? <g key={"tr" + i}><circle cx={x} cy={y + 10} r="9" fill="#ff9f1c" /><circle cx={x} cy={y + 10} r="5" fill="#ffd166" /></g>
          : <path key={"tr" + i} d={`M${x} ${y}q11 20 0 44q-11 -24 0 -44z`} fill="#3f9d4b" />; })}
      </g>
      {[300, 620, 1000, 1330].map((x, i) => (
        <g key={"an" + i} transform={`translate(${x} ${H - 30})`}>
          <g className="jm-bk-fount" style={{ animationDelay: i * 0.3 + "s" }}>
            <circle cy="-60" r="46" fill="url(#bk-glow)" />
            {Array.from({ length: 15 }, (_, k) => { const a = -Math.PI / 2 + (k - 7) * 0.14, l = 60 + ((k * 37) % 50); return <line key={k} x1="0" y1="-30" x2={f(Math.cos(a) * l)} y2={f(-30 + Math.sin(a) * l)} stroke={k % 3 ? "#ffd76a" : "#fff6c8"} strokeWidth="2" strokeLinecap="round" strokeDasharray="1 7" />; })}
          </g>
          <path d="M-14 0L14 0L6 -30L-6 -30Z" fill="#c0392b" /><path d="M-11 -10h22M-8 -20h16" stroke="#f2c94c" strokeWidth="2" />
        </g>
      ))}
      {[[200, 0, 15], [760, 6, 18], [1240, 11, 16]].map(([x, dl, d], i) => (
        <g key={"sl" + i} className="jm-bk-rise" style={{ "--d": d + "s", "--dl": -dl + "s" }}>
          <circle cx={x} cy={H - 40} r="34" fill="url(#bk-glow)" /><path d={`M${x - 14} ${H - 24}h28l-6 -36h-16z`} fill="#ff9f43" opacity=".95" /><ellipse cx={x} cy={H - 26} rx="6" ry="3" fill="#fff3b0" />
        </g>
      ))}
    </>
  );
}

function Eid({ p, dark, ink }) {
  const r = rng(33);
  return (
    <>
      <defs><mask id="bk-cres"><rect width={W} height={H} fill="#fff" /><circle cx="1182" cy="190" r="104" fill="#000" /></mask></defs>
      <circle cx="1150" cy="200" r="200" fill="url(#bk-glow)" />
      <path d={`M0 ${H - 150}C200 ${H - 220} 420 ${H - 170} 640 ${H - 210}S1080 ${H - 250} 1440 ${H - 180}V${H}H0Z`} fill={dark ? "#0c3a3a" : p.line} opacity={dark ? 0.9 : 0.8} />
      <g className="jm-bk-drift" style={{ "--d": "110s" }}>
        <g transform={`translate(0 ${H - 236}) scale(.62)`} fill={dark ? "#05201f" : p.navy}>
          {[0, 1, 2, 3].map((k) => (
            <g key={k} transform={`translate(${-k * 86} ${k % 2 ? 4 : 0})`}>
              <path d="M-30 -14q2 -16 16 -14q8 -16 20 -2q10 -8 14 -2l8 -16q3 -6 9 -3l3 4l-6 2l-6 18q-3 8 -10 10v30h-5v-26h-20v26h-5v-26q-8 0 -12 -4v30h-5v-30q-6 -4 -6 -10z" />
              {k === 0 && <path d="M-6 -32l2 -14h6l2 14z" />}
            </g>
          ))}
        </g>
      </g>
      <circle cx="1150" cy="200" r="120" fill={dark ? "#f3e2a6" : p.gold} mask="url(#bk-cres)" />
      <path className="jm-bk-twk" d={star4(1262, 232, 26)} fill="#f3e2a6" />
      {Array.from({ length: 60 }, (_, i) => <path key={i} className="jm-bk-twk" style={{ animationDelay: (i % 8) * 0.45 + "s" }} d={star4(r() * W, r() * 520, 2 + r() * 6)} fill={i % 3 ? "#fff" : p.gold} />)}
      {[120, 340, 560, 800].map((x, i) => (
        <g key={i} className="jm-bk-float" style={{ animationDelay: i * 0.6 + "s", animationDuration: "7s" }}>
          <line x1={x} y1="0" x2={x} y2={110 + i * 30} stroke={p.gold} strokeOpacity=".7" />
          <path d={`M${x - 14} ${130 + i * 30}h28l-6 -22h-16z`} fill={p.lights[i % 4]} opacity=".95" /><rect x={x - 17} y={130 + i * 30} width="34" height="40" rx="7" fill={p.gold} opacity=".9" /><circle cx={x} cy={150 + i * 30} r="46" fill="url(#bk-glow)" />
        </g>
      ))}
      <g fill={ink} opacity={dark ? 0.86 : 1} transform={`translate(330 ${H})`}>
        <rect x="-260" y="-150" width="520" height="150" />
        <path d="M-120 -150C-130 -230 -60 -270 0 -330C60 -270 130 -230 120 -150Z" /><rect x="-3" y="-372" width="6" height="44" /><path d="M8 -382a14 14 0 1 1 0 -20a11 11 0 1 0 0 20z" />
        <path d="M-250 -150C-252 -190 -214 -206 -196 -228C-178 -206 -140 -190 -142 -150Z" /><path d="M142 -150C140 -190 178 -206 196 -228C214 -206 252 -190 250 -150Z" />
        {[-330, 302].map((x) => <g key={x}><rect x={x} y="-420" width="28" height="420" /><rect x={x - 8} y="-300" width="44" height="10" rx="3" /><rect x={x - 6} y="-180" width="40" height="8" rx="3" /><path d={`M${x - 2} -420L${x + 14} -470L${x + 30} -420Z`} /></g>)}
      </g>
      <g fill={p.gold} opacity={dark ? 0.75 : 0.9} transform={`translate(330 ${H})`}>
        {[-200, -140, -80, 80, 140, 200].map((x) => <path key={x} d={`M${x - 14} -40v-40a14 14 0 0 1 28 0v40z`} className={dark ? "jm-bk-twk" : undefined} style={{ animationDelay: (x % 7) * 0.3 + "s" }} />)}
        <path d="M-28 0v-70a28 28 0 0 1 56 0v70z" opacity=".85" />
      </g>
      {[[300, 0, 13], [620, 4, 16], [960, 8, 12], [1240, 2, 15], [80, 6, 14]].map(([x, dl, d], i) => (
        <g key={"sk" + i} className="jm-bk-rise" style={{ "--d": d + "s", "--dl": -dl + "s" }}>
          <circle cx={x} cy={H - 30} r="30" fill="url(#bk-glow)" /><path d={`M${x - 11} ${H - 22}h22l-4 -26h-14z`} fill={p.lights[i % 4]} opacity=".95" /><path d={`M${x - 8} ${H - 22}h16l-2 -8h-12z`} fill="#fff6c8" /></g>))}
      <g fill="none" stroke={p.gold} strokeWidth="1.4" opacity={dark ? 0.4 : 0.55}>{Array.from({ length: 19 }, (_, i) => { const x = 40 + i * 78, y = H - 22; return <g key={"ar" + i}><rect x={x - 11} y={y - 11} width="22" height="22" /><rect x={x - 11} y={y - 11} width="22" height="22" transform={`rotate(45 ${x} ${y})`} /></g>; })}</g>
    </>
  );
}

function Navratri({ p, dark, ink }) {
  const r = rng(44);
  const swag = (x1, x2, y, sag, seed) => {
    const mid = (x1 + x2) / 2, n = 11;
    const pts = Array.from({ length: n }, (_, i) => { const t = (i + 0.5) / n; return [f((1 - t) * (1 - t) * x1 + 2 * (1 - t) * t * mid + t * t * x2), f((1 - t) * (1 - t) * y + 2 * (1 - t) * t * (y + sag * 2) + t * t * y)]; });
    return (
      <g key={seed}><path d={`M${x1} ${y}Q${mid} ${y + sag * 2} ${x2} ${y}`} stroke="#3a7d44" strokeWidth="3" fill="none" />
        {pts.map(([x, yy], i) => <g key={i}><circle cx={x} cy={yy + 6} r="13" fill={["#ff8a00", "#ffc233", "#d6336c"][(i + seed) % 3]} /><circle cx={x} cy={yy + 6} r="7" fill={["#ffc233", "#ff8a00", "#ff8aa8"][(i + seed) % 3]} /><circle cx={x} cy={yy + 6} r="3" fill="#7b2cbf" /></g>)}</g>
    );
  };
  return (
    <>
      {swag(-20, 520, 10, 50, 0)}{swag(500, 1000, 10, 60, 1)}{swag(980, 1480, 10, 50, 2)}
      <g className="jm-bk-spin" transform="translate(1160 470)" fill="none" stroke={p.gold} opacity={dark ? 0.6 : 0.95}>
        {[200, 160, 120, 80].map((rad, i) => <circle key={i} r={rad} strokeWidth="1.6" strokeDasharray={i % 2 ? "4 8" : "none"} />)}
        {Array.from({ length: 12 }, (_, i) => <path key={i} d="M0 -80C26 -110 26 -150 0 -196C-26 -150 -26 -110 0 -80Z" transform={`rotate(${i * 30})`} strokeWidth="1.5" />)}
      </g>
      <g transform="translate(250 760)" opacity={dark ? 0.95 : 1}>
        {[-1, 1].map((d) => <g key={d} transform={`rotate(${d * 22})`}><g className="jm-bk-sway" style={{ animationDuration: "1.6s", animationDelay: d * 0.4 + "s" }}><rect x="-8" y="-230" width="16" height="250" rx="8" fill="#8a4f22" />{[-190, -140, -90].map((y, i) => <rect key={i} x="-8" y={y} width="16" height="14" fill={p.lights[i % 4]} />)}</g></g>)}
      </g>
      {Array.from({ length: 11 }, (_, i) => {
        const x = 90 + i * 128, c = p.lights[i % 4], c2 = ["#ff8a00", "#d6336c", "#7b2cbf", "#ffc233"][i % 4];
        return (
          <g key={"d" + i} transform={`translate(${x} ${H - 8})`}><g className="jm-bk-sway" style={{ animationDelay: (i % 4) * -0.5 + "s", animationDuration: 2.2 + (i % 3) * 0.4 + "s" }}>
            <path d="M-20 0L-9 -50H9L20 0Q0 9 -20 0Z" fill={c2} /><path d="M-15 -8Q0 0 15 -8" stroke={c} strokeWidth="2.5" fill="none" />
            <rect x="-9" y="-72" width="18" height="24" rx="6" fill={c} opacity=".95" /><circle cy="-84" r="11" fill="#5a3a22" />
            <path d="M-9 -66L-26 -98M9 -66L26 -98" stroke="#5a3a22" strokeWidth="5" strokeLinecap="round" /><rect x="-30" y="-110" width="5" height="20" rx="2" fill={p.gold} transform="rotate(-18 -28 -100)" /><rect x="25" y="-110" width="5" height="20" rx="2" fill={p.gold} transform="rotate(18 28 -100)" />
          </g></g>);
      })}
      {Array.from({ length: 28 }, (_, i) => <circle key={i} cx={f(r() * W)} cy={f(r() * 640 + 60)} r={f(2 + r() * 3)} fill={["#ff8a00", "#d6336c", "#ffc233"][i % 3]} opacity=".5" />)}
      {[[300, 150], [760, 210], [1220, 160]].map(([x, len], i) => (
        <g key={"gb" + i} className="jm-bk-hang" style={{ animationDelay: i * -0.8 + "s" }}>
          <line x1={x} y1="40" x2={x} y2={len} stroke={p.gold} strokeOpacity=".7" />
          <g transform={`translate(${x} ${len + 40})`}>
            <circle r="60" fill="url(#bk-glow)" />
            <ellipse rx="40" ry="36" fill="#b8541f" /><ellipse rx="40" ry="36" fill="none" stroke="#ffcf6b" strokeWidth="2" strokeDasharray="2 5" /><rect x="-16" y="-42" width="32" height="10" rx="3" fill="#8f3d15" />
            {Array.from({ length: 14 }, (_, k) => { const a = (k / 14) * Math.PI * 2, r = 14 + (k % 2) * 12; return <circle key={k} className="jm-bk-twk" style={{ animationDelay: k * 0.21 + "s" }} cx={f(Math.cos(a) * r)} cy={f(Math.sin(a) * r * 0.85)} r="3" fill="#ffe08a" />; })}
            <path className="jm-bk-flick" d="M0 -42c8 -10 8 -18 0 -28c-8 10 -8 18 0 28z" fill="#ffb23f" />
          </g>
        </g>
      ))}
    </>
  );
}

const scenes = { christmas: Christmas, newyear: NewYear, kite: Kite, republic: Republic, holi: Holi, diwali: Diwali, eid: Eid, navratri: Navratri };

/** Full-page themed background: a gradient sky and a festival scene. Light behind the dashboard, deep after dark. */
const noop = () => () => {};

export default function Backdrop() {
  const pathname = usePathname();
  const mounted = useSyncExternalStore(noop, () => true, () => false); // paint after hydration: the saved festival is only known in the browser
  const { id, palette: p } = useFestiveTheme();
  if (!mounted || (pathname === "/" && id === "christmas")) return null; // the Christmas landing paints its own tree backdrop
  const dark = !pathname.startsWith("/dashboard");
  const Scene = scenes[id] ?? Christmas;
  const sky = dark ? [themes[id].top, themes[id].bottom] : p.sky;
  const ink = dark ? "#04101c" : id === "christmas" ? "#a9c0d6" : p.navy;
  return (
    <div className="jm-backdrop" data-tone={dark ? "dark" : "light"} aria-hidden="true"
      style={{ background: `linear-gradient(180deg, ${sky[0]}, ${sky[1]})` }}>
      <svg key={id + (dark ? "d" : "l")} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMax slice" className="jm-backdrop-scene" style={{ opacity: dark ? 1 : id === "christmas" ? 0.7 : 0.26 }}>
        <defs>
          <radialGradient id="bk-glow"><stop offset="0" stopColor={p.gold} stopOpacity=".6" /><stop offset="1" stopColor={p.gold} stopOpacity="0" /></radialGradient>
          <radialGradient id="bk-sun"><stop offset="0" stopColor={p.gold} stopOpacity=".55" /><stop offset="1" stopColor={p.gold} stopOpacity="0" /></radialGradient>
          <filter id="bk-blur" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="46" /></filter>
        </defs>
        <Scene p={p} dark={dark} ink={ink} />
      </svg>
    </div>
  );
}
