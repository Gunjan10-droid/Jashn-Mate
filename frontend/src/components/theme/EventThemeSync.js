"use client";

import { useEffect } from "react";
import { useEvents } from "@/hooks/useEvents";
import { setFestiveEvents } from "./FestiveTheme";

/** Feeds the signed-in user's events to the theme so it can match the next festival event. */
export default function EventThemeSync() {
  const { data } = useEvents();
  const list = Array.isArray(data) ? data : data?.events ?? data?.items;
  useEffect(() => { setFestiveEvents(list); return () => setFestiveEvents([]); }, [list]);
  return null;
}
