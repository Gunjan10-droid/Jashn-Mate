"use client";

const SWAG = 160;
const COUNT = 26;
const SAG = 24;
const ENDS = 3;
const TS = [0.1, 0.3, 0.5, 0.7, 0.9];
const DROP = [9, 21, 13, 26, 17]; // cord lengths, so the bulbs hang at different heights

const yAt = (t) => (1 - t) ** 2 * ENDS + 2 * (1 - t) * t * SAG + t * t * ENDS;

/** A draped wire with bulbs dangling on cords. Each bulb swings gently; colours come from --jm-bulb-* variables. */
export default function Garland() {
  const wire = `M0 ${ENDS} Q${SWAG / 2} ${SAG * 2 - ENDS} ${SWAG} ${ENDS}`;
  const swags = Array.from({ length: COUNT }, (_, s) => s);
  return (
    <div className="jm-garland" aria-hidden="true">
      <svg width={SWAG * COUNT} height="72" viewBox={`0 0 ${SWAG * COUNT} 72`}>
        {swags.map((s) => (
          <g key={s} transform={`translate(${s * SWAG} 0)`}>
            <path d={wire} fill="none" stroke="rgba(40,52,46,.6)" strokeWidth="1.5" />
            {TS.map((t, k) => {
              const x = SWAG * t, y = yAt(t), idx = s * TS.length + k, len = DROP[(k + s) % DROP.length];
              return (
                <g key={k} transform={`translate(${x} ${y})`}>
                  <g className="jm-bulb-hang" style={{ "--i": idx }}>
                    <line x1="0" y1="0" x2="0" y2={len} stroke="rgba(40,52,46,.55)" strokeWidth="1" />
                    <g className="jm-bulb" style={{ "--i": idx, "--c": `var(--jm-bulb-${"abcd"[idx % 4]})` }} transform={`translate(0 ${len})`}>
                      <circle className="jm-bulb-glow" cy="11" r="11" />
                      <rect x="-2.4" y="-0.5" width="4.8" height="5" rx="1" fill="#39453f" />
                      <path className="jm-bulb-body" d="M0 4 C-5 8 -5.5 14 0 17.5 C5.5 14 5 8 0 4 Z" />
                      <ellipse cx="-1.6" cy="9" rx="1" ry="2.2" fill="rgba(255,255,255,.65)" />
                    </g>
                  </g>
                </g>
              );
            })}
          </g>
        ))}
      </svg>
    </div>
  );
}
