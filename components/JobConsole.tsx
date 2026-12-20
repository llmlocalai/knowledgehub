"use client";
import { useEffect, useRef } from "react";
import type { Job } from "./JobsProvider";

export function StatusDot({ s }: { s: Job["status"] }) {
  const c = s === "done" ? "bg-ok" : s === "failed" ? "bg-bad" : s === "running" ? "bg-brand pulse" : "bg-mute";
  return <span className={`inline-block h-2 w-2 rounded-full ${c}`} />;
}

export default function JobConsole({ job, height = 260 }: { job?: Job; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  // biome-ignore lint/correctness/useExhaustiveDependencies: scroll to the bottom on each new log line
  useEffect(() => { ref.current?.scrollTo({ top: ref.current.scrollHeight }); }, [job?.log.length]);
  if (!job)
    return (
      <div className="grid place-items-center bg-zinc-950/60 p-6 text-center" style={{ height }}>
        <div><div className="hud-label">standby</div><p className="mt-2 text-sm text-mute">No run selected. Press a trigger or ⌘K to start one.</p></div>
      </div>
    );
  return (
    <div className="overflow-hidden">
      <div className="flex items-center gap-2 border-b border-line/70 px-3 py-2 text-xs">
        <StatusDot s={job.status} /><span className="font-medium">{job.label}</span>
        <span className="chip">{job.mode}</span><span className="chip mono">{job.action}</span>
        <span className="ml-auto text-mute">{job.status}{job.finished ? ` in ${Math.round((job.finished - job.started) / 1000)} s` : ""}</span>
      </div>
      <div className="h-0.5 bg-line/60"><div className="h-0.5 bg-brand shadow-[0_0_8px_var(--brand)] transition-all" style={{ width: `${Math.round(job.progress * 100)}%` }} /></div>
      <div ref={ref} className="mono text-xs leading-5 p-3 overflow-auto bg-zinc-950/80 text-zinc-300" style={{ height }}>
        {job.log.length === 0 ? <span className="text-mute">waiting for output ...</span> : job.log.map((l, i) => (
          <div key={i} className={l.includes("ERROR") || l.includes("FAIL") ? "text-bad" : l.includes(" + ") || l.startsWith("OK") || l.includes(" OK ") ? "text-ok" : ""}>{l}</div>
        ))}
      </div>
    </div>
  );
}
