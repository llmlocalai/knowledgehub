"use client";
import { useEffect, useRef } from "react";
import { type Job, useJobs } from "./JobsProvider";

export const modeName = (m: Job["mode"]) => (m === "live" ? "on the Mac" : "rehearsal");

export function StatusDot({ s }: { s: Job["status"] }) {
  const c = s === "done" ? "bg-ok" : s === "failed" ? "bg-bad" : s === "running" ? "bg-link" : "bg-mute";
  return <span className={`inline-block size-[9px] shrink-0 rounded-full ${c}`} />;
}

export default function JobConsole({ job, height = 260 }: { job?: Job; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const { stop } = useJobs();
  // biome-ignore lint/correctness/useExhaustiveDependencies: scroll to the bottom on each new log line
  useEffect(() => { ref.current?.scrollTo({ top: ref.current.scrollHeight }); }, [job?.log.length]);
  if (!job) return <p className="p-4 text-sm">Nothing has run yet. Start a job and its log appears here.</p>;
  return (
    <div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-line px-4 py-2.5 text-sm">
        <StatusDot s={job.status} /><b className="font-semibold">{job.label}</b>
        <span className={`chip ${job.mode === "live" ? "text-ok" : "text-raw"}`}>{modeName(job.mode)}</span>
        <span className="ml-auto">{job.status === "queued" && job.key ? "waiting to be sent" : job.status}{job.finished ? ` in ${Math.round((job.finished - job.started) / 1000)} s` : ""}</span>
        {job.mode === "live" && (job.status === "running" || job.status === "queued") && <button type="button" className="btn" onClick={() => stop(job)}>{job.remoteId ? "Stop" : "Remove"}</button>}
      </div>
      <div className="bar"><i style={{ width: `${Math.round(job.progress * 100)}%` }} /></div>
      <div ref={ref} className="console overflow-auto p-4" style={{ maxHeight: height, minHeight: 120 }}>
        {job.log.length === 0 ? "Waiting for output…" : job.log.map((l, i) => (
          <div key={i} className={l.includes("ERROR") || l.includes("FAIL") ? "text-bad" : l.startsWith("REHEARSAL") ? "text-raw" : l.includes(" + ") || l.startsWith("OK") || l.includes(" OK ") ? "text-ok" : ""}>{l}</div>
        ))}
      </div>
    </div>
  );
}
