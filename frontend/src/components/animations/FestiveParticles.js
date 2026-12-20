"use client";

import ChristmasTree from "@/components/ChristmasTree";
import Decor from "@/components/Decor";
import { useFestiveTheme } from "@/components/theme/FestiveTheme";

export default function FestiveParticles() {
  const { id, theme } = useFestiveTheme();

  if (id !== "christmas") {
    return <div className="jm-winter-scene jm-festive-scene" aria-hidden="true"><Decor id={theme.decor} /></div>;
  }
  return (
    <div className="jm-winter-scene" aria-hidden="true">
      <span className="jm-scene-ring" />
      <span className="jm-scene-moon" />
      <ChristmasTree className="jm-banner-tree" />
    </div>
  );
}
