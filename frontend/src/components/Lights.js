const colors = ["#FF5A5A", "#FFD24A", "#5FD4FF", "#7CE08A"];
const DROP = [10, 26, 16, 34, 20, 30];
const SWAG = 220;
const PER = 5;

/** Landing-page fairy lights: a draped wire with bulbs dangling on cords of different lengths, each swinging gently. */
export default function Lights() {
  const swags = 12;
  const yAt = (t) => 2 + 4 * t * (1 - t) * 26;
  return (
    <div aria-hidden="true" className="pointer-events-none absolute left-0 right-0 top-0 overflow-hidden" style={{ height: 96 }}>
      <svg width={SWAG * swags} height="96" viewBox={`0 0 ${SWAG * swags} 96`} style={{ display: "block" }}>
        {Array.from({ length: swags }, (_, s) => (
          <g key={s} transform={`translate(${s * SWAG} 0)`}>
            <path d={`M0 2Q${SWAG / 2} 54 ${SWAG} 2`} fill="none" stroke="rgba(220,230,255,.35)" strokeWidth="1.5" />
            {Array.from({ length: PER }, (_, k) => {
              const t = (k + 0.5) / PER, i = s * PER + k, len = DROP[i % DROP.length], c = colors[i % colors.length];
              return (
                <g key={k} transform={`translate(${SWAG * t} ${yAt(t)})`}>
                  <g className="jm-bulb-hang" style={{ "--i": i }}>
                    <line y2={len} stroke="rgba(220,230,255,.35)" strokeWidth="1" />
                    <g className="bulb" style={{ animationDelay: `${(i % 6) * 0.3}s` }} transform={`translate(0 ${len})`}>
                      <circle cy="12" r="13" fill={c} opacity=".28" />
                      <rect x="-3" y="-1" width="6" height="6" rx="1.2" fill="#2b3350" />
                      <path d="M0 4C-6 9 -6.5 16 0 20.5C6.5 16 6 9 0 4Z" fill={c} />
                      <ellipse cx="-2" cy="10" rx="1.2" ry="2.6" fill="rgba(255,255,255,.7)" />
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
