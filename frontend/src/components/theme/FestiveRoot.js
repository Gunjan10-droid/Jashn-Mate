"use client";

import { Suspense } from "react";
import Ambience from "./Ambience";
import Backdrop from "./Backdrop";
import FancyFx from "./FancyFx";
import { FestiveThemeProvider } from "./FestiveTheme";

/** Site-wide festive layer: theme state plus the animated scene, on every page. */
export default function FestiveRoot({ children }) {
  return <FestiveThemeProvider><Suspense fallback={null}><Backdrop /></Suspense><Ambience /><FancyFx />{children}</FestiveThemeProvider>;
}
