/* A lush, fully dressed fir: feathered boughs with needle texture and soft light from the top left,
   a spiral string of glowing fairy lights that wraps behind the tree, glossy ornaments, snow-tipped
   branches, a radiant star and gifts on a snowy mound. Pure SVG + CSS: renders on the server, animates without JS. */

const f = (n) => Math.round(n * 10) / 10;
const CX = 200;
const TOP = 62; // tree apex (under the star)
const BASE = 486; // lowest hem
const TIERS = [
  { a: 62, y: 150, hw: 70, tips: 5 },
  { a: 104, y: 226, hw: 100, tips: 7 },
  { a: 160, y: 304, hw: 130, tips: 9 },
  { a: 222, y: 386, hw: 158, tips: 11 },
  { a: 290, y: 470, hw: 186, tips: 13 },
];
/** Half-width of the whole silhouette at height y, for placing lights and ornaments on the surface. */
const widthAt = (y) => Math.max(0, ((y - TOP) / (BASE - TOP)) * 186 * 0.92);

const LIGHTS = ["#ffd98a", "#ff6b81", "#ffd98a", "#7fd6ff", "#ffd98a", "#b8f28a", "#ffb3e6"];
const ORN = [
  ["#e23b4e", "#ff8d99"], ["#f2b84b", "#ffe3a1"], ["#2f86d6", "#9fd1ff"], ["#c9d2de", "#ffffff"], ["#8e44c9", "#d6a8ff"],
];

/** Bough silhouette: concave sides falling to a hem of feathered, downward-pointing tips. */
function bough({ a, y, hw, tips }, grow = 1) {
  const w = hw * grow, step = (w * 2) / tips;
  let d = `M${CX} ${a}Q${f(CX + w * 0.32)} ${f(a + (y - a) * 0.72)} ${f(CX + w)} ${f(y + 8)}`;
  for (let k = 0; k < tips; k++) {
    const x0 = CX + w - k * step, x1 = x0 - step, mid = (x0 + x1) / 2;
    const drop = 15 + ((k * 7) % 5) * 1.6; // uneven tips read as real branches
    d += `Q${f(x0 - step * 0.18)} ${f(y - 4)} ${f(mid + step * 0.1)} ${f(y + drop)}`;
    d += `Q${f(mid - step * 0.05)} ${f(y + 2)} ${f(x1)} ${f(y + 8)}`;
  }
  return d + `Q${f(CX - w * 0.32)} ${f(a + (y - a) * 0.72)} ${CX} ${a}Z`;
}

/** Points along a helix around the cone; z > 0 is the side facing us. */
function spiral(turns, n, phase) {
  return Array.from({ length: n }, (_, i) => {
    const u = i / (n - 1), y = TOP + 34 + u * (BASE - TOP - 50), ang = u * turns * Math.PI * 2 + phase;
    return { x: CX + Math.sin(ang) * widthAt(y), y: y + Math.cos(ang) * 6, z: Math.cos(ang), u };
  });
}

const star5 = (cx, cy, R, r) =>
  Array.from({ length: 10 }, (_, i) => {
    const ang = -Math.PI / 2 + (i * Math.PI) / 5, rad = i % 2 ? r : R;
    return `${i ? "L" : "M"}${f(cx + Math.cos(ang) * rad)} ${f(cy + Math.sin(ang) * rad)}`;
  }).join("") + "Z";
const twinkle = (x, y, r) => `M${x} ${y - r}Q${x} ${y} ${x + r} ${y}Q${x} ${y} ${x} ${y + r}Q${x} ${y} ${x - r} ${y}Q${x} ${y} ${x} ${y - r}Z`;

export function TreeArt() {
  const lights = spiral(4.5, 120, 0.6);
  const front = lights.filter((p) => p.z > -0.1);
  // ornaments: a few per bough, on the lit front, kept off the light string
  const orns = [];
  TIERS.forEach((t, i) => {
    const n = 2 + i;
    for (let k = 0; k < n; k++) {
      const u = (k + 0.5) / n, yy = t.y - 6 - ((k * 13) % 3) * 9;
      const x = CX + (u * 2 - 1) * widthAt(yy) * 0.82;
      orns.push({ x, y: yy, r: 6.5 + ((i + k) % 3) * 1.6, c: ORN[(i * 2 + k) % ORN.length], d: (i + k) * 0.37 });
    }
  });

  return (
    <>
      <defs>
        <radialGradient id="ct-halo"><stop offset="0" stopColor="#ffd98a" stopOpacity=".5" /><stop offset=".45" stopColor="#ffb85c" stopOpacity=".16" /><stop offset="1" stopColor="#ffb85c" stopOpacity="0" /></radialGradient>
        <radialGradient id="ct-leaf" cx=".32" cy=".18" r=".95">
          <stop offset="0" stopColor="#5cc08a" /><stop offset=".45" stopColor="#24774f" /><stop offset="1" stopColor="#0f4430" />
        </radialGradient>
        <linearGradient id="ct-back" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#0c3a29" /><stop offset="1" stopColor="#072519" /></linearGradient>
        <pattern id="ct-needles" width="12" height="9" patternUnits="userSpaceOnUse">
          <path d="M2 2l3 4l3 -4M8 6.5l2.5 2.5" stroke="#a8e6c1" strokeWidth=".8" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        </pattern>
        <linearGradient id="ct-trunk" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#4a2d17" /><stop offset=".45" stopColor="#8a5a33" /><stop offset="1" stopColor="#3d2312" /></linearGradient>
        <linearGradient id="ct-snow" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#ffffff" /><stop offset="1" stopColor="#cfe2f4" /></linearGradient>
        <radialGradient id="ct-mound" cx=".5" cy=".2" r=".8"><stop offset="0" stopColor="#ffffff" /><stop offset="1" stopColor="#bcd4ea" /></radialGradient>
        <linearGradient id="ct-gold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#fff2b8" /><stop offset=".45" stopColor="#ffcf4d" /><stop offset="1" stopColor="#d98a1c" /></linearGradient>
        <linearGradient id="ct-ray" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#fff4c4" stopOpacity="0" /><stop offset="1" stopColor="#fff4c4" stopOpacity=".7" /></linearGradient>
        {ORN.map(([c, hi], i) => (
          <radialGradient key={i} id={"ct-o" + i} cx=".35" cy=".3" r=".75"><stop offset="0" stopColor="#fff" stopOpacity=".95" /><stop offset=".18" stopColor={hi} /><stop offset=".7" stopColor={c} /><stop offset="1" stopColor="#1a0b12" stopOpacity=".85" /></radialGradient>
        ))}
        <filter id="ct-blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3.2" /></filter>
        <filter id="ct-soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="6" /></filter>
      </defs>

      {/* warm glow behind, ground mound and trunk */}
      <ellipse className="jm-tree-halo" cx={CX} cy="292" rx="196" ry="262" fill="url(#ct-halo)" />
      <ellipse cx={CX} cy="532" rx="200" ry="26" fill="url(#ct-mound)" />
      <ellipse cx={CX} cy="512" rx="120" ry="10" fill="#0b2a1d" opacity=".35" filter="url(#ct-soft)" />
      <path d="M184 452h32l5 66h-42z" fill="url(#ct-trunk)" />

      {/* light string, back half (seen through the branches) */}
      <g className="jm-tree-lights" opacity=".35">{lights.filter((p) => p.z <= -0.1).map((p, i) => <circle key={i} cx={f(p.x)} cy={f(p.y)} r="1.6" fill={LIGHTS[i % LIGHTS.length]} />)}</g>

      {/* boughs, bottom first so each upper tier overlaps the one below */}
      {TIERS.map((t, i) => [t, i]).reverse().map(([t, i]) => {
        const d = bough(t);
        const span = t.y - t.a;
        return (
          <g key={i} className="jm-tree-tier" style={{ animationDelay: `${0.12 + (TIERS.length - 1 - i) * 0.15}s` }}>
            <ellipse cx={CX} cy={t.y + 16} rx={t.hw * 0.86} ry="11" fill="#04170f" opacity=".45" filter="url(#ct-soft)" />
            <path d={bough(t, 1.025)} fill="url(#ct-back)" transform="translate(0 2)" />
            <path d={d} fill="url(#ct-leaf)" />
            <path d={d} fill="url(#ct-needles)" opacity=".12" />
            {/* branch structure fanning out from the trunk */}
            <g stroke="#7fd3a2" strokeWidth="1.3" fill="none" strokeLinecap="round" opacity=".38">
              {[0.35, 0.62, 0.86].flatMap((v, k) => [-1, 1].map((s) => {
                const y0 = t.a + span * v * 0.62, y1 = t.a + span * Math.min(1, v + 0.2) + 4;
                const reach = t.hw * (0.25 + v * 0.62);
                return <path key={k + "" + s} d={`M${CX} ${f(y0)}Q${f(CX + s * reach * 0.5)} ${f(y0 + 2)} ${f(CX + s * reach)} ${f(y1)}`} />;
              }))}
            </g>
            <path d={`M${CX} ${t.a}Q${f(CX + t.hw * 0.32)} ${f(t.a + span * 0.72)} ${f(CX + t.hw)} ${f(t.y + 8)}L${CX} ${f(t.y + 8)}Z`} fill="#000" opacity=".14" />
            {/* snow resting on the tips */}
            {Array.from({ length: t.tips }, (_, k) => {
              if ((k + i) % 2) return null;
              const step = (t.hw * 2) / t.tips, x = CX + t.hw - (k + 0.5) * step;
              return <path key={k} d={`M${f(x - step * 0.42)} ${f(t.y + 4)}q${f(step * 0.2)} -7 ${f(step * 0.44)} -4q${f(step * 0.26)} -4 ${f(step * 0.4)} 4q${f(-step * 0.42)} 5 ${f(-step * 0.84)} 0z`} fill="url(#ct-snow)" />;
            })}
          </g>
        );
      })}

      {/* front of the light string: wire, halos (one blur for all), bulbs */}
      <g className="jm-tree-lights">
      <path d={front.reduce((acc, p, i) => {
        const prev = front[i - 1];
        return acc + (prev && p.u - prev.u < 0.02 ? `L${f(p.x)} ${f(p.y)}` : `M${f(p.x)} ${f(p.y)}`);
      }, "")} fill="none" stroke="#1d2b22" strokeWidth=".8" opacity=".4" />
      <g filter="url(#ct-blur)">{front.map((p, i) => i % 2 ? null : <circle key={i} className="jm-tree-bulb" style={{ animationDelay: `${(i % 9) * -0.31}s` }} cx={f(p.x)} cy={f(p.y)} r={f(5 + p.z * 3)} fill={LIGHTS[i % LIGHTS.length]} />)}</g>
      {front.map((p, i) => i % 2 ? null : <circle key={i} className="jm-tree-bulb" style={{ animationDelay: `${(i % 9) * -0.31}s` }} cx={f(p.x)} cy={f(p.y)} r={f(1.8 + p.z * 1.1)} fill="#fffbea" />)}
      </g>

      {/* ornaments, canes and bows drop on after the boughs */}
      <g className="jm-tree-orns">
      {orns.map((o, i) => (
        <g key={i} className="jm-tree-ball" style={{ animationDelay: `${o.d}s` }}>
          <line x1={f(o.x)} y1={f(o.y - o.r - 9)} x2={f(o.x)} y2={f(o.y - o.r)} stroke="#e8c76a" strokeWidth=".8" />
          <circle cx={f(o.x)} cy={f(o.y)} r={f(o.r)} fill={`url(#ct-o${ORN.indexOf(o.c)})`} />
          <rect x={f(o.x - 2.4)} y={f(o.y - o.r - 2.6)} width="4.8" height="3.4" rx="1" fill="#e8c76a" />
          <path d={`M${f(o.x - o.r * 0.7)} ${f(o.y + 1)}q${f(o.r * 0.7)} ${f(o.r * 0.35)} ${f(o.r * 1.4)} 0`} stroke="#fff" strokeOpacity=".35" fill="none" strokeWidth=".9" />
        </g>
      ))}

      {/* candy canes and a couple of red bows */}
      {[[132, 360, -14], [276, 278, 12]].map(([x, y, r], i) => (
        <g key={"cc" + i} transform={`rotate(${r} ${x} ${y})`}>
          <path d={`M${x} ${y + 20}V${y}a7 7 0 0 1 14 0`} stroke="#fff" strokeWidth="4" fill="none" strokeLinecap="round" />
          <path d={`M${x} ${y + 20}V${y}a7 7 0 0 1 14 0`} stroke="#e23b4e" strokeWidth="4" fill="none" strokeLinecap="round" strokeDasharray="3 3" />
        </g>
      ))}
      {[[248, 196], [150, 430]].map(([x, y], i) => (
        <g key={"bw" + i} fill="#d62f45"><path d={`M${x} ${y}l-11 -7v14z M${x} ${y}l11 -7v14z`} /><circle cx={x} cy={y} r="3" fill="#a81f33" /><path d={`M${x - 2} ${y + 2}l-4 10M${x + 2} ${y + 2}l4 10`} stroke="#d62f45" strokeWidth="2.4" strokeLinecap="round" /></g>
      ))}

      </g>

      {/* star with slowly turning rays: it ignites last */}
      <g transform={`translate(${CX} 50)`}>
        <g className="jm-tree-ignite">
        <g className="jm-tree-rays">
          {Array.from({ length: 12 }, (_, i) => <path key={i} d="M-3 -18L0 -64L3 -18Z" fill="url(#ct-ray)" transform={`rotate(${i * 30})`} opacity={i % 2 ? 0.5 : 0.9} />)}
        </g>
        <circle r="34" fill="url(#ct-halo)" className="jm-tree-halo" />
        <g className="jm-tree-star">
          <path d={star5(0, 0, 25, 10.5)} fill="url(#ct-gold)" stroke="#fff6d0" strokeWidth="1.4" strokeLinejoin="round" />
          <path d={star5(0, 0, 12, 5)} fill="#fff8d8" opacity=".7" />
        </g>
        </g>
      </g>

      {/* gifts on the snow */}
      <g className="jm-tree-gifts">
        {[
          { x: 92, y: 492, w: 54, h: 40, c: "#c7283f", c2: "#e8475d", rib: "#ffd36b" },
          { x: 238, y: 498, w: 50, h: 34, c: "#1f7a5a", c2: "#2f9a73", rib: "#ffffff" },
          { x: 292, y: 508, w: 36, h: 24, c: "#2f6fd0", c2: "#4b8de6", rib: "#ffd36b" },
          { x: 58, y: 512, w: 30, h: 20, c: "#7d3fbf", c2: "#9b5fdc", rib: "#ffffff" },
          { x: 150, y: 510, w: 32, h: 22, c: "#e0a92c", c2: "#f4c656", rib: "#c7283f" },
        ].map((g, i) => (
          <g key={i}>
            <rect x={g.x} y={g.y} width={g.w} height={g.h} rx="3" fill={g.c} />
            <rect x={g.x} y={g.y} width={g.w} height={g.h * 0.28} rx="3" fill={g.c2} />
            <rect x={g.x + g.w / 2 - 4} y={g.y} width="8" height={g.h} fill={g.rib} opacity=".95" />
            <path d={`M${g.x + g.w / 2} ${g.y}c-10 -12 -20 -4 -11 1zM${g.x + g.w / 2} ${g.y}c10 -12 20 -4 11 1z`} fill={g.rib} />
          </g>
        ))}
        <path d="M30 532q170 -16 340 0" stroke="#fff" strokeWidth="6" strokeLinecap="round" opacity=".7" />
      </g>

      {/* sparkles around the tree */}
      {[[60, 160, 7], [344, 120, 9], [36, 330, 6], [372, 300, 7], [86, 60, 5], [318, 420, 6], [20, 470, 5], [384, 210, 5]].map(([x, y, r], i) => (
        <path key={"sp" + i} className="jm-tree-bulb" style={{ animationDelay: `${i * -0.45}s`, animationDuration: "3s" }} d={twinkle(x, y, r)} fill="#fff6d6" />
      ))}
    </>
  );
}

export default function ChristmasTree({ className, style }) {
  return (
    <svg viewBox="0 0 400 560" className={className} style={style} aria-hidden="true" preserveAspectRatio="xMidYMax meet">
      <TreeArt />
    </svg>
  );
}
