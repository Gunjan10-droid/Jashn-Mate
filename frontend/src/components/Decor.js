const rng = (seed) => { let s = seed; return () => (s = (s * 16807) % 2147483647) / 2147483647; };
const rd = (v) => Math.round(v * 10) / 10;

function Layer({ depth = 1, children }) {
  return (
    <div
      className="absolute inset-0"
      style={{ transform: `translate3d(calc(var(--mx, 0) * ${-14 * depth}px), calc(var(--my, 0) * ${-8 * depth}px), 0)` }}
    >
      {children}
    </div>
  );
}

function Tree() {
  const r = rng(7);
  const cols = ["#FFFFFF", "#FFD27A", "#7FB2FF", "#FF7A9A", "#8CFFC4"];
  const dots = Array.from({ length: 460 }, () => {
    const t = r();
    const y = 50 + t * 430;
    const hw = 8 + t * 150;
    const x = 200 + (r() * 2 - 1) * hw;
    return { x: rd(x), y: rd(y), rad: rd(0.8 + r() * 1.8), c: cols[Math.floor(r() * cols.length)], d: rd(r() * 3) };
  });
  return (
    <svg viewBox="0 0 400 560" className="absolute bottom-0 right-[2%] h-[90%] w-auto opacity-60 md:opacity-100" aria-hidden="true">
      <defs>
        <radialGradient id="treeGlow"><stop offset="0%" stopColor="#2F5BFF" stopOpacity=".35" /><stop offset="100%" stopColor="#2F5BFF" stopOpacity="0" /></radialGradient>
      </defs>
      <circle cx="200" cy="300" r="260" fill="url(#treeGlow)" />
      <path d="M50 380 C150 300 260 340 350 250" fill="none" stroke="#7FB2FF" strokeOpacity=".35" strokeWidth="10" strokeLinecap="round" style={{ filter: "blur(2px)" }} />
      <path d="M60 300 C160 250 250 290 330 180" fill="none" stroke="#FF7A9A" strokeOpacity=".3" strokeWidth="8" strokeLinecap="round" style={{ filter: "blur(2px)" }} />
      <path d="M80 440 C170 390 270 420 340 340" fill="none" stroke="#8CFFC4" strokeOpacity=".3" strokeWidth="8" strokeLinecap="round" style={{ filter: "blur(2px)" }} />
      {dots.map((d, i) => (
        <circle key={i} className="tw" cx={d.x} cy={d.y} r={d.rad} fill={d.c} style={{ animationDelay: `${d.d}s` }} />
      ))}
      <path d="M200 14 L205 30 L222 35 L205 40 L200 58 L195 40 L178 35 L195 30 Z" fill="#FFF3B0" />
      {[120, 160, 195].map((rx, i) => (
        <ellipse key={rx} cx="200" cy="505" rx={rx} ry={22 + i * 8} fill="none" stroke="#4C8DFF" strokeWidth="2.5" strokeDasharray="1 7" strokeLinecap="round" opacity=".85" />
      ))}
    </svg>
  );
}

function Strands({ xs, lens, flip }) {
  return (
    <svg
      viewBox="0 0 300 380"
      className={`absolute top-0 h-[62%] w-auto ${flip ? "right-0" : "left-0"}`}
      style={flip ? { transform: "scaleX(-1)" } : undefined}
      aria-hidden="true"
    >
      {xs.map((x, i) => (
        <g key={i} className="sway" style={{ transformOrigin: `${x}px 0px`, animationDelay: `${i * 0.4}s` }}>
          <line x1={x} y1="0" x2={x} y2={lens[i]} stroke="#D9A441" strokeWidth="1.2" strokeDasharray="2 3" />
          <g transform={`translate(${x} ${lens[i]})`}>
            <circle cy="-12" r="18" fill="#FFB347" opacity=".25" />
            <path d="M-15 0 Q0 17 15 0 Z" fill="#E8A33D" />
            <path className="flame" d="M0 -2 Q7 -13 0 -24 Q-7 -13 0 -2Z" fill="#FFD27A" />
          </g>
        </g>
      ))}
    </svg>
  );
}

function Mandala() {
  return (
    <div className="absolute inset-0 flex items-center justify-center">
      <svg viewBox="0 0 500 500" className="spin-slow w-[min(95vw,760px)] opacity-[0.14]" aria-hidden="true">
        {[190, 140, 90].map((r) => <circle key={r} cx="250" cy="250" r={r} fill="none" stroke="#C7A8FF" strokeWidth="1.5" />)}
        {Array.from({ length: 16 }, (_, i) => (
          <ellipse key={i} cx="250" cy="120" rx="24" ry="70" fill="none" stroke="#C7A8FF" strokeWidth="1.5" transform={`rotate(${i * 22.5} 250 250)`} />
        ))}
      </svg>
    </div>
  );
}

function Crescent() {
  const lan = [{ x: 290, len: 140 }, { x: 335, len: 230 }, { x: 378, len: 95 }];
  const stars = [[60, 90], [120, 40], [250, 70], [40, 200], [300, 330]];
  return (
    <svg viewBox="0 0 400 560" className="absolute right-[2%] top-0 h-[88%] w-auto opacity-70 md:opacity-100" aria-hidden="true">
      <defs>
        <mask id="cres"><rect width="400" height="560" fill="white" /><circle cx="215" cy="225" r="100" fill="black" /></mask>
      </defs>
      <circle cx="170" cy="250" r="170" fill="#F6E7B4" opacity=".1" />
      <circle cx="170" cy="250" r="120" fill="#F6E7B4" mask="url(#cres)" />
      {stars.map(([x, y], i) => (
        <path key={i} className="tw" transform={`translate(${x} ${y})`} d="M0 -8 L2 -2 L8 0 L2 2 L0 8 L-2 2 L-8 0 L-2 -2Z" fill="#FFF3B0" style={{ animationDelay: `${i * 0.5}s` }} />
      ))}
      {lan.map((l, i) => (
        <g key={i} className="sway" style={{ transformOrigin: `${l.x}px 0px`, animationDelay: `${i * 0.6}s` }}>
          <line x1={l.x} y1="0" x2={l.x} y2={l.len} stroke="#D9A441" strokeWidth="1.2" />
          <g transform={`translate(${l.x} ${l.len})`}>
            <circle cy="16" r="26" fill="#FFB347" opacity=".25" />
            <rect x="-6" y="-4" width="12" height="5" fill="#8C5A1C" />
            <rect x="-11" y="0" width="22" height="30" rx="7" fill="#E9A23B" />
            <rect x="-5" y="30" width="10" height="4" fill="#8C5A1C" />
          </g>
        </g>
      ))}
    </svg>
  );
}

function Sun() {
  return (
    <div className="absolute right-[4%] top-[6%]">
      <svg viewBox="0 0 400 400" className="spin-slow w-[min(48vw,460px)] opacity-90" aria-hidden="true">
        <defs>
          <radialGradient id="sunG"><stop offset="0%" stopColor="#FFF3B0" /><stop offset="45%" stopColor="#FFC947" stopOpacity=".9" /><stop offset="100%" stopColor="#FFC947" stopOpacity="0" /></radialGradient>
        </defs>
        <circle cx="200" cy="200" r="190" fill="url(#sunG)" />
        {Array.from({ length: 16 }, (_, i) => (
          <line key={i} x1="200" y1="200" x2="200" y2="6" stroke="#FFE08A" strokeOpacity=".35" strokeWidth="3" transform={`rotate(${i * 22.5} 200 200)`} />
        ))}
        <circle cx="200" cy="200" r="52" fill="#FFE9A3" />
      </svg>
    </div>
  );
}

function Chakra() {
  return (
    <>
      <div className="absolute inset-0 flex items-center justify-end pr-[6%]">
        <svg viewBox="0 0 400 400" className="spin-slow w-[min(60vw,480px)] opacity-30" aria-hidden="true">
          <circle cx="200" cy="200" r="175" fill="none" stroke="#5B7CFF" strokeWidth="6" />
          <circle cx="200" cy="200" r="24" fill="none" stroke="#5B7CFF" strokeWidth="6" />
          {Array.from({ length: 24 }, (_, i) => (
            <g key={i} transform={`rotate(${i * 15} 200 200)`}>
              <line x1="200" y1="176" x2="200" y2="25" stroke="#5B7CFF" strokeWidth="3" />
              <circle cx="200" cy="42" r="5" fill="#5B7CFF" />
            </g>
          ))}
        </svg>
      </div>
      <div className="absolute inset-x-0 bottom-0 h-40" style={{ background: "linear-gradient(to top, rgba(19,136,8,.5) 0%, rgba(255,255,255,.18) 40%, rgba(255,153,51,.45) 75%, transparent 100%)" }} />
    </>
  );
}

function Year() {
  return (
    <div className="absolute inset-0 flex items-center justify-end pr-[5%]">
      <svg viewBox="0 0 520 220" className="w-[min(56vw,560px)] opacity-70 md:opacity-100" style={{ filter: "drop-shadow(0 0 14px #F5C542)" }} aria-hidden="true">
        <text x="260" y="170" textAnchor="middle" fontSize="190" fontWeight="700" fill="none" stroke="#F5C542" strokeWidth="3">2027</text>
      </svg>
    </div>
  );
}

function Garland() {
  const strands = [{ y0: 14, d: 46 }, { y0: 48, d: 70 }];
  const cols = ["#FF9F1C", "#FFC857", "#F26B21"];
  return (
    <svg viewBox="0 0 1000 200" preserveAspectRatio="xMidYMin slice" className="absolute left-0 top-0 h-40 w-full md:h-52" aria-hidden="true">
      {strands.map((s, k) => (
        <g key={k} className="sway" style={{ transformOrigin: "500px 0px", animationDelay: `${k * 0.7}s` }}>
          {Array.from({ length: 36 }, (_, i) => {
            const t = i / 35;
            return <circle key={i} cx={rd(t * 1000)} cy={rd(s.y0 + s.d * 4 * t * (1 - t))} r="9" fill={cols[i % 3]} />;
          })}
        </g>
      ))}
    </svg>
  );
}

function Powder() {
  return (
    <>
      <div className="absolute -left-24 top-10 h-[420px] w-[420px] rounded-full opacity-40 blur-3xl" style={{ background: "#FF2E93" }} />
      <div className="absolute -right-24 top-1/3 h-[460px] w-[460px] rounded-full opacity-35 blur-3xl" style={{ background: "#00C2FF" }} />
      <div className="absolute bottom-[-120px] left-1/3 h-[420px] w-[420px] rounded-full opacity-35 blur-3xl" style={{ background: "#FFD400" }} />
    </>
  );
}

export default function Decor({ id }) {
  return (
    <>
      {id === "tree" && <Layer depth={1.2}><Tree /></Layer>}
      {id === "year" && <Layer depth={1}><Year /></Layer>}
      {id === "sun" && <Layer depth={0.8}><Sun /></Layer>}
      {id === "chakra" && <Layer depth={0.8}><Chakra /></Layer>}
      {id === "powder" && <Layer depth={0.6}><Powder /></Layer>}
      {id === "crescent" && <Layer depth={1.2}><Crescent /></Layer>}
      {id === "garland" && <Layer depth={1.2}><Garland /></Layer>}
      {id === "diyas" && (
        <>
          <Layer depth={0.4}><Mandala /></Layer>
          <Layer depth={1.6}>
            <Strands xs={[24, 70, 116, 162, 208, 254]} lens={[120, 200, 90, 260, 150, 220]} />
            <Strands xs={[24, 70, 116, 162, 208, 254]} lens={[150, 100, 230, 120, 280, 170]} flip />
          </Layer>
        </>
      )}
    </>
  );
}