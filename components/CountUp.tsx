"use client";
import { animate, useInView } from "motion/react";
import { useEffect, useRef } from "react";

// Counts from 0 to `to` the first time the number scrolls into view.
export function CountUp({ to, decimals = 0, suffix = "", duration = 1.4 }: { to: number; decimals?: number; suffix?: string; duration?: number }) {
  const ref = useRef<HTMLSpanElement>(null);
  const seen = useInView(ref, { once: true });
  useEffect(() => {
    if (!seen || !ref.current) return;
    const el = ref.current;
    const c = animate(0, to, {
      duration,
      ease: [0.16, 1, 0.3, 1],
      onUpdate: v => {
        el.textContent = v.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + suffix;
      },
    });
    return () => c.stop();
  }, [seen, to, decimals, suffix, duration]);
  return <span ref={ref} className="tabular-nums">0{suffix}</span>;
}
