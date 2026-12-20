"use client";
import { motion } from "motion/react";

// 270-degree arc gauge with tick marks. value 0..1; pass null for an indeterminate spinner.
export function RadialGauge({ value, size = 132, color = "var(--brand)", label, sub, marker }: {
  value: number | null; size?: number; color?: string; label?: React.ReactNode; sub?: React.ReactNode; marker?: number;
}) {
  const r = size / 2 - 10, c = size / 2, len = 2 * Math.PI * r * 0.75;
  const arc = (a0: number, a1: number) => {
    const p = (a: number) => [c + r * Math.cos(a), c + r * Math.sin(a)];
    const [x0, y0] = p(a0), [x1, y1] = p(a1);
    return `M ${x0} ${y0} A ${r} ${r} 0 ${a1 - a0 > Math.PI ? 1 : 0} 1 ${x1} ${y1}`;
  };
  const start = Math.PI * 0.75, end = Math.PI * 2.25, d = arc(start, end);
  const v = value == null ? 0.18 : Math.max(0, Math.min(1, value));
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="absolute inset-0 overflow-visible">
        {Array.from({ length: 28 }, (_, i) => {
          const a = start + ((end - start) * i) / 27, r0 = r + 5, r1 = r + (i % 9 === 0 ? 9 : 7);
          return <line key={i} x1={c + r0 * Math.cos(a)} y1={c + r0 * Math.sin(a)} x2={c + r1 * Math.cos(a)} y2={c + r1 * Math.sin(a)} stroke="var(--border)" strokeWidth={1} />;
        })}
        <path d={d} fill="none" stroke="var(--border)" strokeWidth={4} strokeLinecap="round" />
        <motion.path d={d} fill="none" stroke={color} strokeWidth={4} strokeLinecap="round" strokeDasharray={len}
          initial={{ strokeDashoffset: len }} animate={{ strokeDashoffset: len * (1 - v) }} transition={{ duration: 1.2, ease: [0.16, 1, 0.3, 1] }}
          style={{ filter: `drop-shadow(0 0 6px ${color})`, transformBox: "view-box", transformOrigin: `${c}px ${c}px`, animation: value == null ? "spin 1.6s linear infinite" : undefined }} />
        {marker != null && (() => {
          const a = start + (end - start) * marker;
          return <line x1={c + (r - 8) * Math.cos(a)} y1={c + (r - 8) * Math.sin(a)} x2={c + (r + 10) * Math.cos(a)} y2={c + (r + 10) * Math.sin(a)} stroke="var(--warn)" strokeWidth={2} />;
        })()}
      </svg>
      <div className="relative max-w-[72%] text-center">
        <div className="font-mono text-xl font-semibold tabular-nums tracking-tight">{label}</div>
        {sub && <div className="mt-1 font-mono text-[9.5px] uppercase leading-tight tracking-[0.08em] text-mute">{sub}</div>}
      </div>
    </div>
  );
}
