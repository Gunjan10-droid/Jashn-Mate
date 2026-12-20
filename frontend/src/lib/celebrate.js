/** Fire a themed confetti burst. The ambience layer listens for this event. */
export function celebrate(detail = {}) {
  if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent("jm-celebrate", { detail }));
}
