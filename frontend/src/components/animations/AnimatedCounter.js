"use client";

import { useEffect, useRef } from "react";

export default function AnimatedCounter({ value }) {
  const display = useRef(null);

  useEffect(() => {
    const node = display.current;
    node.textContent = value;
    if (value < 2) return;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (motion.matches) return;

    let frame;
    let start;
    function draw(time) {
      start ??= time;
      const progress = Math.min((time - start) / 240, 1);
      node.textContent = Math.round(value * (1 - (1 - progress) ** 3));
      if (progress < 1) frame = requestAnimationFrame(draw);
    }
    function finish() {
      cancelAnimationFrame(frame);
      node.textContent = value;
    }
    frame = requestAnimationFrame(draw);
    motion.addEventListener("change", finish);
    return () => {
      motion.removeEventListener("change", finish);
      cancelAnimationFrame(frame);
    };
  }, [value]);

  return (
    <>
      <span className="jm-sr-only">{value}</span>
      <span aria-hidden="true" ref={display}>{value}</span>
    </>
  );
}
