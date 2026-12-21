"use client";
import { Play } from "lucide-react";
import { useState } from "react";
import type { Stage } from "@/lib/pipeline";
import { useJobs } from "./JobsProvider";
import { useCatalog } from "./useCatalog";

export default function StageTrigger({ stage, onStarted }: { stage: Stage; onStarted?: (id: string) => void }) {
  const { start, mode } = useJobs();
  const { sources } = useCatalog();
  const [vals, setVals] = useState<Record<string, string | number>>(Object.fromEntries((stage.params ?? []).map(p => [p.key, p.default ?? ""])));
  if (!stage.action) return <p className="text-sm">No button. It runs inside {stage.id === "learn" ? "the nightly cycle" : stage.id === "serve" ? "the agent server" : "Index"}.</p>;
  const action = stage.action;
  return (
    <div className="flex flex-wrap items-end gap-2">
      {(stage.params ?? []).map(p => (
        <label key={p.key} className="flex min-w-0 max-w-full flex-col gap-1.5">
          <span className="hud-label">{p.label}</span>
          {p.kind === "source" ? (
            <select className="field max-w-72" value={String(vals[p.key])} onChange={e => setVals(v => ({ ...v, [p.key]: e.target.value }))}>
              {sources.filter(s => !s.manual).map(s => <option key={s.id} value={s.id}>{s.id}{s.raw ? "  (raw)" : ""}</option>)}
            </select>
          ) : (
            <input className="field max-w-72" type={p.kind === "number" ? "number" : "text"} value={String(vals[p.key])}
              onChange={e => setVals(v => ({ ...v, [p.key]: p.kind === "number" ? Number(e.target.value) : e.target.value }))} />
          )}
        </label>
      ))}
      <button type="button" className="btn btn-primary" onClick={() => onStarted?.(start(action, `${stage.name}: ${stage.actionLabel}`, vals, stage.demo))}>
        <Play size={13} />{mode.canRun ? stage.actionLabel : `Rehearse: ${stage.actionLabel}`}
      </button>
    </div>
  );
}
