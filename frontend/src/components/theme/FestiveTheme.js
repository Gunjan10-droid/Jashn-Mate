"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useSyncExternalStore } from "react";
import { capFor } from "@/lib/festive-caps";
import { palettes, pickTheme } from "@/lib/festive-theme";
import { daysUntil, themes } from "@/lib/themes";

const KEY = "jm-festive-mode";
const CHANGE = "jm-festive-change";
const Context = createContext(null);

// Events live in a tiny store so any page can feed them in; the dashboard does, other pages use the season.
let eventList = [];
const eventListeners = new Set();
export function setFestiveEvents(list) {
  eventList = Array.isArray(list) ? list : [];
  eventListeners.forEach((fn) => fn());
}
const subscribeEvents = (fn) => { eventListeners.add(fn); return () => eventListeners.delete(fn); };

const subscribe = (fn) => {
  window.addEventListener(CHANGE, fn);
  window.addEventListener("storage", fn);
  return () => { window.removeEventListener(CHANGE, fn); window.removeEventListener("storage", fn); };
};
const noop = () => () => {};
const readToday = () => new Date().toDateString();
const readMode = () => { try { return window.localStorage.getItem(KEY) || "auto"; } catch { return "auto"; } };
const fallback = { id: "christmas", mode: "auto", setMode: () => {}, theme: themes.christmas, palette: palettes.christmas, reason: "Matched to the season", days: null };

export function useFestiveTheme() {
  return useContext(Context) ?? fallback;
}

export function FestiveThemeProvider({ children }) {
  const mode = useSyncExternalStore(subscribe, readMode, () => "auto");
  // Date is read only in the browser so server and client render the same first frame.
  const today = useSyncExternalStore(noop, readToday, () => "");
  const events = useSyncExternalStore(subscribeEvents, () => eventList, () => eventList);

  const setMode = useCallback((next) => {
    try { window.localStorage.setItem(KEY, next); } catch { /* storage unavailable */ }
    window.dispatchEvent(new Event(CHANGE));
  }, []);

  const value = useMemo(() => {
    const now = today ? new Date(today) : null;
    const auto = now ? pickTheme(events, now) : { id: "christmas", reason: "Matched to the season" };
    const id = mode !== "auto" && themes[mode] ? mode : auto.id;
    const base = themes[id];
    const days = now && base.date ? daysUntil(base.date[0], base.date[1], now) : null;
    return { id, mode, setMode, theme: base, palette: palettes[id], reason: mode === "auto" ? auto.reason : "Chosen by you", days };
  }, [events, mode, setMode, today]);

  useEffect(() => {
    const root = document.documentElement;
    const cap = capFor(value.id, value.palette);
    root.dataset.festival = value.id;
    root.dataset.cap = cap.mode;
    root.style.setProperty("--jm-cap", cap.image);
    root.style.setProperty("--jm-cap-w", cap.w);
    root.style.setProperty("--jm-cap-h", cap.h);
    return () => { delete root.dataset.festival; delete root.dataset.cap; };
  }, [value.id, value.palette]);

  return <Context.Provider value={value}>{children}</Context.Provider>;
}
