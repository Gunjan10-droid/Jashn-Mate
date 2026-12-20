"use client";

import { Sparkles } from "lucide-react";
import { themeOptions } from "@/lib/festive-theme";
import { useFestiveTheme } from "./FestiveTheme";

export default function ThemePicker() {
  const { id, mode, setMode, reason, days, theme, palette } = useFestiveTheme();
  const chip = days === null ? null : days === 0 ? theme.festival + " is today" : days + (days === 1 ? " day" : " days") + " to " + theme.festival;

  return (
    <div className="jm-festive-picker">
      {chip && <span className="jm-festive-chip"><i aria-hidden="true" />{chip}</span>}
      <label title={palette.tagline + ". " + reason}>
        <Sparkles aria-hidden="true" />
        <span className="jm-sr-only">Festival theme</span>
        <select value={mode} onChange={(e) => setMode(e.target.value)} aria-label="Festival theme">
          <option value="auto">Auto · {id === "christmas" ? "Secret Santa" : theme.name}</option>
          {themeOptions.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
        </select>
      </label>
    </div>
  );
}
