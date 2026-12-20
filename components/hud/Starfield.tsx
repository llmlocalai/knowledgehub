"use client";
import { useEffect, useRef } from "react";

// Fixed 2D starfield behind the whole app: three depth layers, slow drift, pointer parallax, twinkle.
// Cheap: one canvas, ~700 points, paused when the tab is hidden; still for reduced motion.
export function Starfield() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const cv = ref.current;
    if (!cv) return;
    const ctx = cv.getContext("2d");
    if (!ctx) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let w = 0, h = 0, dpr = 1, raf = 0, px = 0, py = 0, tx = 0, ty = 0;
    type S = { x: number; y: number; z: number; r: number; p: number };
    let stars: S[] = [];
    const resize = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = window.innerWidth; h = window.innerHeight;
      cv.width = w * dpr; cv.height = h * dpr; cv.style.width = `${w}px`; cv.style.height = `${h}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const n = Math.round((w * h) / 2600);
      stars = Array.from({ length: n }, () => {
        const z = Math.random();
        return { x: Math.random() * w, y: Math.random() * h, z, r: 0.25 + z * z * 1.25, p: Math.random() * Math.PI * 2 };
      });
    };
    const move = (e: PointerEvent) => { tx = (e.clientX / w - 0.5) * 2; ty = (e.clientY / h - 0.5) * 2; };
    const frame = (t: number) => {
      px += (tx - px) * 0.03; py += (ty - py) * 0.03;
      ctx.clearRect(0, 0, w, h);
      const dark = document.documentElement.classList.contains("dark");
      const base = dark ? "220,230,255" : "60,70,110";
      for (const s of stars) {
        if (!reduced) { s.x -= 0.02 + s.z * 0.08; if (s.x < -2) s.x = w + 2; }
        const ox = px * s.z * 14, oy = py * s.z * 10;
        const a = (dark ? 0.25 : 0.18) + s.z * (dark ? 0.6 : 0.35) * (0.65 + 0.35 * Math.sin(t * 0.0012 + s.p));
        ctx.fillStyle = `rgba(${base},${a.toFixed(3)})`;
        ctx.beginPath(); ctx.arc(s.x + ox, s.y + oy, s.r, 0, Math.PI * 2); ctx.fill();
      }
      raf = reduced ? 0 : requestAnimationFrame(frame);
    };
    const vis = () => { cancelAnimationFrame(raf); if (!document.hidden) raf = requestAnimationFrame(frame); };
    resize(); raf = requestAnimationFrame(frame);
    window.addEventListener("resize", resize); window.addEventListener("pointermove", move, { passive: true });
    document.addEventListener("visibilitychange", vis);
    return () => { cancelAnimationFrame(raf); window.removeEventListener("resize", resize); window.removeEventListener("pointermove", move); document.removeEventListener("visibilitychange", vis); };
  }, []);
  return <canvas ref={ref} aria-hidden className="pointer-events-none fixed inset-0 -z-10" />;
}
