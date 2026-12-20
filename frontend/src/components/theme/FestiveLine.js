"use client";

import { useFestiveTheme } from "./FestiveTheme";

/** Small pill in the welcome banner that names the active festival look. */
export default function FestiveLine() {
  const festive = useFestiveTheme();
  if (!festive) return null;
  const t = festive.palette.tagline;
  return <span className="jm-festive-line">Dressed for {festive.theme.name}: {t.charAt(0).toLowerCase() + t.slice(1)}</span>;
}
