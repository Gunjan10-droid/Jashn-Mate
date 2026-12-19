"use client";
import { useEffect, useRef } from "react";
import FestiveScene from "@/components/FestiveScene";
import Decor from "@/components/Decor";
import Lights from "@/components/Lights";

export default function Backdrop({ theme }) {
  const box = useRef(null);
  const pointer = useRef({ x: 0, y: 0 });

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let tx = 0, ty = 0, raf = 0;
    const onMove = (e) => {
      tx = (e.clientX / window.innerWidth) * 2 - 1;
      ty = (e.clientY / window.innerHeight) * 2 - 1;
    };
    const tick = () => {
      const p = pointer.current;
      p.x += (tx - p.x) * 0.06;
      p.y += (ty - p.y) * 0.06;
      if (box.current) {
        box.current.style.setProperty("--mx", p.x.toFixed(3));
        box.current.style.setProperty("--my", p.y.toFixed(3));
      }
      raf = requestAnimationFrame(tick);
    };
    window.addEventListener("pointermove", onMove);
    raf = requestAnimationFrame(tick);
    return () => { window.removeEventListener("pointermove", onMove); cancelAnimationFrame(raf); };
  }, []);

  return (
    <div
      ref={box}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden"
      style={{ background: `linear-gradient(180deg, ${theme.top}, ${theme.bottom})` }}
    >
      <Decor id={theme.decor} />
      <div className="absolute inset-0 bg-black/30 md:bg-gradient-to-r md:from-black/55 md:via-black/15 md:to-transparent" />
      <FestiveScene key={theme.scene} scene={theme.scene} pointer={pointer} />
      {theme.lights && <Lights />}
    </div>
  );
}