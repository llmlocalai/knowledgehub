"use client";
import { useState } from "react";
import { useJobs } from "@/components/JobsProvider";
import JobConsole, { StatusDot } from "@/components/JobConsole";

export default function Runs() {
  const { jobs, clear } = useJobs();
  const [sel, setSel] = useState<string | undefined>();
  const job = jobs.find(j => j.id === sel) ?? jobs[0];
  return (
    <div className="max-w-[1400px] flex flex-col gap-4">
      <div className="flex items-end justify-between">
        <div><h1 className="text-2xl font-semibold">Runs</h1><p className="text-sm text-mute">Every trigger from this browser, live or demo, with its full log. Kept in local storage.</p></div>
        <button className="btn" onClick={clear}>Clear history</button>
      </div>
      <div className="grid lg:grid-cols-[420px_1fr] gap-4 items-start">
        <div className="card divide-y divide-line">
          {jobs.length === 0 && <div className="p-4 text-sm text-mute">No runs yet.</div>}
          {jobs.map(j => (
            <button key={j.id} onClick={() => setSel(j.id)} className={`w-full text-left p-3 flex items-center gap-3 ${job?.id === j.id ? "bg-panel2" : ""}`}>
              <StatusDot s={j.status} />
              <div className="flex-1 min-w-0"><div className="text-sm truncate">{j.label}</div><div className="text-xs text-mute mono truncate">{j.action} {JSON.stringify(j.params)}</div></div>
              <div className="text-xs text-mute text-right">{j.mode}<br />{new Date(j.started).toLocaleTimeString()}</div>
            </button>
          ))}
        </div>
        <JobConsole job={job} height={560} />
      </div>
    </div>
  );
}
