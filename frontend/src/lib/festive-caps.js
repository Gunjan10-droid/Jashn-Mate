/**
 * Seamless SVG tiles for the trim that sits on the top edge of cards and buttons.
 * Christmas gets snow that builds up; the other festivals get their own garland, bunting or lamps.
 * Each tile repeats horizontally, so its first and last column must match.
 */
const svg = (w, h, body) => `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">${body}</svg>`;
const uri = (s) => `url("data:image/svg+xml,${encodeURIComponent(s)}")`;

const flower = (x, y, r, a, b, c) =>
  `<circle cx="${x}" cy="${y}" r="${r}" fill="${a}"/><circle cx="${x}" cy="${y}" r="${r * 0.68}" fill="${b}"/><circle cx="${x}" cy="${y}" r="${r * 0.3}" fill="${c}"/>`;

const tiles = {
  christmas: (p) => ({ w: 64, h: 12, grow: true, svg: svg(64, 12,
    `<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#dbe9f7"/></linearGradient></defs>
     <path d="M0 12V8C6 3 12 3 18 6C24 9 28 2 36 2C44 2 46 7 52 6C58 5 61 4 64 8V12Z" fill="url(#g)"/>
     <path d="M3 7C8 4.5 12 4.5 16 6.2" stroke="#fff" stroke-width="1" fill="none" opacity=".9"/>
     <circle cx="38" cy="4.2" r=".9" fill="#fff"/><circle cx="22" cy="8" r=".7" fill="#cfe2f4"/>`) }),
  newyear: (p) => ({ w: 64, h: 14, svg: svg(64, 14,
    `<path d="M0 14V9C10 4 22 12 32 8C42 4 54 12 64 9V14Z" fill="${p.gold}" opacity=".9"/>
     <circle cx="8" cy="5" r="2" fill="#ff8fc8"/><circle cx="22" cy="3" r="1.6" fill="#7fd6ff"/><circle cx="40" cy="5" r="2" fill="#a98bff"/><circle cx="54" cy="3" r="1.6" fill="${p.gold}"/>
     <path d="M32 0L33 3L36 4L33 5L32 8L31 5L28 4L31 3Z" fill="#fff6c8"/><rect x="14" y="6" width="3" height="1.4" fill="#ff8fc8" transform="rotate(30 15 6)"/><rect x="48" y="7" width="3" height="1.4" fill="#7fd6ff" transform="rotate(-25 49 7)"/>`) }),
  kite: (p) => ({ w: 64, h: 20, sway: true, svg: svg(64, 20,
    `<path d="M0 3C16 7 48 -1 64 3" stroke="${p.navy}" stroke-opacity=".35" stroke-width="1" fill="none"/>
     <path d="M16 4V9" stroke="${p.navy}" stroke-opacity=".4"/><path d="M16 9L21 14L16 19L11 14Z" fill="${p.lights[0]}"/><path d="M16 9V19M11 14H21" stroke="#fff" stroke-opacity=".6" stroke-width=".7"/>
     <path d="M46 2V7" stroke="${p.navy}" stroke-opacity=".4"/><path d="M46 7L50 12L46 17L42 12Z" fill="${p.lights[1]}"/><path d="M46 7V17M42 12H50" stroke="#fff" stroke-opacity=".6" stroke-width=".7"/>`) }),
  republic: () => ({ w: 63, h: 15, sway: true, svg: svg(63, 15,
    `<path d="M0 1.5C10 4 21 4 31.5 1.5S52 4 63 1.5" stroke="#6b5a40" stroke-opacity=".55" fill="none"/>
     <path d="M1 2L20 2L10.5 14Z" fill="#ff9933"/><path d="M22 2L41 2L31.5 14Z" fill="#ffffff" stroke="#d9dde6" stroke-width=".6"/><path d="M43 2L62 2L52.5 14Z" fill="#138808"/>
     <circle cx="31.5" cy="7" r="2.3" fill="none" stroke="#1d4fa8" stroke-width=".7"/>`) }),
  holi: () => ({ w: 64, h: 14, svg: svg(64, 14,
    `<rect y="11" width="64" height="3" fill="#ff2e93" opacity=".85"/>
     <circle cx="9" cy="11" r="6" fill="#ff2e93"/><circle cx="26" cy="11" r="7.5" fill="#ffd400"/><circle cx="43" cy="11" r="6.5" fill="#00c2ff"/><circle cx="57" cy="11" r="5" fill="#7cff4d"/><circle cx="64" cy="11" r="3" fill="#ff2e93"/><circle cx="0" cy="11" r="3" fill="#ff2e93"/>
     <circle cx="14" cy="3" r="1" fill="#ffd400"/><circle cx="34" cy="2" r="1.2" fill="#ff2e93"/><circle cx="50" cy="3" r="1" fill="#7cff4d"/><circle cx="22" cy="1" r=".8" fill="#00c2ff"/>`) }),
  diwali: (p) => ({ w: 64, h: 17, flick: true, svg: svg(64, 17,
    `<defs><radialGradient id="o"><stop offset="0" stop-color="#ffd76a" stop-opacity=".85"/><stop offset="1" stop-color="#ff7a2f" stop-opacity="0"/></radialGradient></defs>
     <rect y="15" width="64" height="2" fill="${p.gold}" opacity=".8"/>
     <circle cx="32" cy="8" r="8" fill="url(#o)"/>
     <path d="M21 14.5Q32 21 43 14.5Z" fill="#b4531f"/><path d="M23 14.5H41" stroke="#e08a4a" stroke-width="1"/>
     <path d="M32 3C35.5 7 35 11 32 12.6C29 11 28.5 7 32 3Z" fill="#ff8a1f"/><path d="M32 7C33.6 9 33.4 10.8 32 11.6C30.6 10.8 30.4 9 32 7Z" fill="#ffe27a"/>
     <circle cx="8" cy="12" r="1.4" fill="${p.gold}"/><circle cx="56" cy="12" r="1.4" fill="${p.gold}"/>`) }),
  eid: (p) => ({ w: 64, h: 18, sway: true, svg: svg(64, 18,
    `<path d="M0 2C16 5 48 -1 64 2" stroke="${p.gold}" stroke-opacity=".8" stroke-width="1" fill="none"/>
     <path d="M16 3.5V7" stroke="${p.gold}" stroke-opacity=".8"/><path d="M16 17a5.2 5.2 0 1 1 0-10.4a4 4 0 1 0 0 10.4Z" fill="${p.gold}"/>
     <path d="M48 2V6" stroke="${p.gold}" stroke-opacity=".8"/><path d="M48 6L49.6 10L54 10.4L50.6 13.2L51.7 17.4L48 15L44.3 17.4L45.4 13.2L42 10.4L46.4 10Z" fill="#f3e2a6"/>`) }),
  navratri: (p) => ({ w: 64, h: 15, sway: true, svg: svg(64, 15,
    `<path d="M0 3C16 7 48 -1 64 3" stroke="#3a7d44" stroke-width="1.2" fill="none"/>
     ${flower(8, 7.5, 5, "#ff8a00", "#ffc233", "#d6336c")}${flower(24, 8.4, 5, "#d6336c", "#ff8aa8", "#ffe08a")}${flower(40, 7.5, 5, "#ff8a00", "#ffc233", "#d6336c")}${flower(56, 8.4, 5, "#7b2cbf", "#c08af0", "#ffe08a")}`) }),
};

export function capFor(id, palette) {
  const make = tiles[id] ?? tiles.christmas;
  const t = make(palette);
  return { image: uri(t.svg), w: t.w + "px", h: t.h + "px", mode: t.grow ? "grow" : t.sway ? "sway" : t.flick ? "flick" : "still" };
}
