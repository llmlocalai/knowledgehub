"use client";
import { useState } from "react";
import { Play } from "lucide-react";
import type { Stage } from "@/lib/pipeline";
import { useCatalog } from "./useCatalog";
import { useJobs } from "./JobsProvider";

export default function StageTrigger({ stage, onStarted, compact }: { stage: Stage; onStarted?: (id: string) => void; compact?: boolean }) {
  const { start, bridge } = useJobs();
  const { sources: SOURCES } = useCatalog();
  const [vals, setVals] = useState<Record<string, string | number>>(
    Object.fromEntries((stage.params ?? []).map(p => [p.key, p.default ?? ""])),
  );
  if (!stage.action) return <span className="chip">observe only: runs inside {stage.id === "learn" ? "the nightly cycle" : "kb_sync"}</span>;
  return (
    <div className={`flex ${compact ? "flex-row items-end" : "flex-col"} gap-2`}>
      {(stage.params ?? []).map(p => (
        <label key={p.key} className="text-xs text-mute flex flex-col gap-1">
          {p.label}
          {p.kind === "source" ? (
            <select className="bg-panel2 border border-line rounded-md px-2 py-1 text-text text-sm max-w-xs"
              value={String(vals[p.key])} onChange={e => setVals(v => ({ ...v, [p.key]: e.target.value }))}>
              {SOURCES.filter(s => !s.manual).map(s => <option key={s.id} value={s.id}>{s.id}{s.raw ? "  (raw)" : ""}</option>)}
            </select>
          ) : (
            <input className="bg-panel2 border border-line rounded-md px-2 py-1 text-text text-sm"
              type={p.kind === "number" ? "number" : "text"} value={String(vals[p.key])}
              onChange={e => setVals(v => ({ ...v, [p.key]: p.kind === "number" ? Number(e.target.value) : e.target.value }))} />
          )}
        </label>
      ))}
      <button className="btn btn-primary w-fit"
        onClick={() => { const id = start(stage.action!, `${stage.name}: ${stage.actionLabel}`, vals, stage.demo); onStarted?.(id); }}>
        <Play size={14} />{stage.actionLabel}{bridge.online && bridge.writable ? "" : " (demo)"}
      </button>
    </div>
  );
}
