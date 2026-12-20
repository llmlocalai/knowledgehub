"use client";
import type { SceneStage } from "./PipelineScene";

const C = { action: "#ff7a45", raw: "#a78bfa", auto: "#38bdf8" } as const;

// Flat SVG version of the 3D pipeline for browsers without WebGL. Same stages, same clicks.
export default function PipelineFallback({ stages, selected, onSelect }: { stages: SceneStage[]; selected: string; onSelect: (id: string) => void }) {
  const W = 1000, pts = stages.map((_, i) => ({ x: 60 + (i * (W - 120)) / (stages.length - 1), y: 190 + Math.sin((i / (stages.length - 1)) * Math.PI * 2) * 40 }));
  return (
    <svg viewBox={`0 0 ${W} 380`} className="absolute inset-0 h-full w-full" preserveAspectRatio="xMidYMid meet">
      <polyline points={pts.map(p => `${p.x},${p.y}`).join(" ")} fill="none" stroke="var(--brand)" strokeOpacity={0.7} strokeWidth={1.5} className="kh-flow" />
      {stages.map((s, i) => (
        <g key={s.id} onClick={() => onSelect(s.id)} style={{ cursor: "pointer" }}>
          <circle cx={pts[i].x} cy={pts[i].y} r={s.id === selected ? 26 : 20} fill="var(--background)" stroke={C[s.kind]} strokeWidth={s.id === selected ? 2.5 : 1.5} style={{ filter: `drop-shadow(0 0 10px ${C[s.kind]})` }} />
          <circle cx={pts[i].x} cy={pts[i].y} r={7} fill={C[s.kind]} />
          <text x={pts[i].x} y={pts[i].y + 46} textAnchor="middle" className="fill-[var(--foreground)] text-[14px] font-bold" style={{ fontFamily: "var(--font-display)" }}>{s.name}</text>
          <text x={pts[i].x} y={pts[i].y + 62} textAnchor="middle" className="fill-[var(--foreground)] text-[10px] font-semibold">{s.short}</text>
        </g>
      ))}
    </svg>
  );
}
