"use client";
import { Trash2 } from "lucide-react";
import { useState } from "react";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import JobConsole, { StatusDot } from "@/components/JobConsole";
import { useJobs } from "@/components/JobsProvider";

export default function Runs() {
  const { jobs, clear } = useJobs();
  const [sel, setSel] = useState<string | undefined>();
  const job = jobs.find(j => j.id === sel) ?? jobs[0];
  const count = (s: string) => jobs.filter(j => j.status === s).length;
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-8">
      <PageHeader
        index="11"
        section="Operations / Runs"
        title="Flight"
        accent="recorder"
        description="Every trigger from this browser, live or simulated, with its full log. Kept in local storage on this device."
        meta={[["Total", jobs.length], ["Done", count("done")], ["Failed", count("failed")], ["Running", count("running")]]}
        actions={<button type="button" className="btn" onClick={clear}><Trash2 size={12} />Clear history</button>}
      />
      <div className="grid items-start gap-4 lg:grid-cols-[420px_1fr]">
        <Panel label="Runs" code={`${jobs.length} ENTRIES`} flush>
          {jobs.length === 0 && <div className="p-6 text-center"><div className="hud-label">no runs yet</div><p className="mt-2 text-sm text-mute">Press any trigger or ⌘K to start one.</p></div>}
          <div className="max-h-[620px] overflow-auto">
            {jobs.map(j => (
              <button type="button" key={j.id} onClick={() => setSel(j.id)}
                className={`flex w-full items-center gap-3 border-b border-line/40 px-4 py-3 text-left transition-colors ${job?.id === j.id ? "bg-brand/10 shadow-[inset_2px_0_0_var(--brand)]" : "hover:bg-muted/40"}`}>
                <StatusDot s={j.status} />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm text-text">{j.label}</div>
                  <div className="mono truncate text-[11px] text-mute">{j.action} {JSON.stringify(j.params)}</div>
                </div>
                <div className="text-right font-mono text-[10.5px] uppercase text-mute">{j.mode}<br />{new Date(j.started).toLocaleTimeString()}</div>
              </button>
            ))}
          </div>
        </Panel>
        <Panel label="Console" code={job ? job.action : "IDLE"} status={job?.status === "running" ? "live" : "idle"} flush>
          <JobConsole job={job} height={600} />
        </Panel>
      </div>
    </div>
  );
}
