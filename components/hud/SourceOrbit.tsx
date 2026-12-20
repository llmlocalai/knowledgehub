"use client";
import { motion } from "motion/react";
import { useMemo, useState } from "react";
import type { Source } from "@/lib/data";

const HEALTH: Record<string, string> = { ok: "var(--ok)", degraded: "var(--warn)", failing: "var(--bad)", barren: "var(--warn)", quiet: "var(--muted-foreground)", manual: "var(--raw)" };
const colorOf = (s: Source) => (s.manual ? HEALTH.manual : HEALTH[s.health ?? ""] ?? "var(--muted-foreground)");
const domainOf = (s: Source) => {
  const p = s.dest.replace(/^_raw\//, "").split("/")[0];
  return p;
};

// Orbit map of the collector: domains sit on a ring around collect.py; each source orbits its domain.
// Hover shows the source; click a domain to filter the table.
export function SourceOrbit({ sources, active, onDomain }: { sources: Source[]; active?: string; onDomain: (d?: string) => void }) {
  const [hover, setHover] = useState<Source | null>(null);
  const W = 560, C = W / 2, R = 190;
  const domains = useMemo(() => {
    const m = new Map<string, Source[]>();
    for (const s of sources) m.set(domainOf(s), [...(m.get(domainOf(s)) ?? []), s]);
    return [...m.entries()].sort((a, b) => a[0].localeCompare(b[0]));
  }, [sources]);
  return (
    <div className="relative mx-auto w-full max-w-[560px]">
      <svg viewBox={`0 0 ${W} ${W}`} className="w-full overflow-visible">
        <defs>
          <radialGradient id="core" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="var(--brand)" stopOpacity="0.9" />
            <stop offset="100%" stopColor="var(--brand)" stopOpacity="0" />
          </radialGradient>
        </defs>
        {[R * 0.45, R, R + 62].map((r, i) => (
          <circle key={r} cx={C} cy={C} r={r} fill="none" stroke="var(--border)" strokeDasharray={i === 1 ? "2 6" : undefined} />
        ))}
        <g style={{ transformOrigin: `${C}px ${C}px`, animation: "spin 240s linear infinite" }}>
          {domains.map(([d, list], i) => {
            const a = (i / domains.length) * Math.PI * 2 - Math.PI / 2;
            const x = C + R * Math.cos(a), y = C + R * Math.sin(a);
            const on = !active || active === d;
            return (
              <g key={d} opacity={on ? 1 : 0.45} style={{ transition: "opacity .3s" }}>
                <line x1={C} y1={C} x2={x} y2={y} stroke="var(--brand)" strokeOpacity={active === d ? 0.7 : 0.18} className={active === d ? "kh-flow" : undefined} />
                {list.map((s, j) => {
                  const b = (j / list.length) * Math.PI * 2 + i;
                  const rr = 26 + (j % 3) * 9;
                  const sx = x + rr * Math.cos(b), sy = y + rr * Math.sin(b);
                  return (
                    <circle key={s.id} cx={sx} cy={sy} r={hover?.id === s.id ? 5 : 3.2} fill={colorOf(s)} style={{ filter: `drop-shadow(0 0 4px ${colorOf(s)})`, cursor: "pointer", transition: "r .2s" }}
                      onMouseEnter={() => setHover(s)} onMouseLeave={() => setHover(null)} />
                  );
                })}
                <g onClick={() => onDomain(active === d ? undefined : d)} style={{ cursor: "pointer" }}>
                  <circle cx={x} cy={y} r={14} fill="var(--background)" stroke={active === d ? "var(--brand)" : "var(--border)"} strokeWidth={1.5} />
                  <text x={x} y={y + 3.5} textAnchor="middle" className="fill-[var(--foreground)] font-mono text-[10px]">{d.slice(0, 2)}</text>
                </g>
              </g>
            );
          })}
        </g>
        <circle cx={C} cy={C} r={56} fill="url(#core)" opacity={0.35} />
        <circle cx={C} cy={C} r={30} fill="var(--background)" stroke="var(--brand)" strokeWidth={1.5} style={{ filter: "drop-shadow(0 0 12px var(--brand))" }} />
        <text x={C} y={C - 2} textAnchor="middle" className="fill-[var(--foreground)] font-mono text-[9px] uppercase tracking-widest">collect</text>
        <text x={C} y={C + 10} textAnchor="middle" className="fill-[var(--muted-foreground)] font-mono text-[8px]">.py</text>
      </svg>
      <motion.div key={hover?.id ?? "none"} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }}
        className="pointer-events-none absolute inset-x-0 bottom-0 mx-auto w-fit max-w-full rounded-[12px] border border-line bg-background/90 px-3 py-2 text-center backdrop-blur">
        {hover ? (
          <>
            <div className="font-mono text-xs text-text">{hover.id}</div>
            <div className="mt-0.5 max-w-sm truncate text-[11px] text-mute">{hover.title}</div>
            <div className="hud-label mt-1" style={{ color: colorOf(hover) }}>{hover.manual ? "manual" : hover.health ?? "not run"} · {hover.cadence}</div>
          </>
        ) : (
          <div className="hud-label">hover a source · click a domain to filter</div>
        )}
      </motion.div>
    </div>
  );
}
export { domainOf };
