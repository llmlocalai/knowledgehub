"use client";
import { Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import JobConsole, { modeName, StatusDot } from "@/components/JobConsole";
import { useJobs } from "@/components/JobsProvider";
import { useSync } from "@/components/useSync";
import { sync } from "@/lib/sync";

export default function Runs() {
  const { jobs, clear } = useJobs();
  const { list } = useSync();
  const [sel, setSel] = useState<string>();
  const job = jobs.find(j => j.id === sel) ?? jobs[0];
  const count = (s: string) => jobs.filter(j => j.status === s).length;
  return (
    <div className="page">
      <PageHeader section="System / Job log" title="Every job started" accent="from this browser"
        description={<>Kept on this device only. Missions keep their own record on the Mac, on the <Link href={"/missions" as "/"} className="text-link underline underline-offset-4">Missions</Link> page.</>}
        meta={[["Jobs", jobs.length], ["Done", count("done")], ["Failed", count("failed")], ["Running", count("running")]]}
        actions={jobs.length > 0 && <button type="button" className="btn" onClick={clear}><Trash2 size={13} />Clear the list</button>} />
      {list.length > 0 && (
        <Panel label="Waiting to be sent" code={`Goes out at ${new Date(sync.next()).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}, or press Sync now`} flush>
          {list.map(a => (
            <div key={a.key} className="flex items-center gap-3 border-b border-line px-4 py-3 last:border-0">
              <span className="min-w-0 flex-1 truncate text-sm font-semibold">{a.label}</span>
              <button type="button" className="btn" onClick={() => sync.send([a.key])}>Send now</button>
              <button type="button" className="btn" onClick={() => sync.drop(a.key)}>Remove</button>
            </div>
          ))}
        </Panel>
      )}
      <div className="grid items-start gap-6 lg:grid-cols-[420px_minmax(0,1fr)]">
        <Panel label="Jobs" flush>
          {jobs.length === 0 && <p className="p-4 text-sm">No jobs yet. Start one from Pipeline, Sources or Downloads.</p>}
          <div className="max-h-[640px] overflow-auto">
            {jobs.map(j => (
              <button type="button" key={j.id} onClick={() => setSel(j.id)} className={`flex w-full items-center gap-3 border-b border-line px-4 py-3 text-left ${job?.id === j.id ? "sel" : "hover:bg-ink"}`}>
                <StatusDot s={j.status} />
                <span className="min-w-0 flex-1"><span className="block truncate text-sm font-semibold">{j.label}</span><span className="block text-xs text-mute">{modeName(j.mode)}</span></span>
                <span className="text-xs">{new Date(j.started).toLocaleTimeString()}</span>
              </button>
            ))}
          </div>
        </Panel>
        <Panel label="Log" flush><JobConsole job={job} height={600} /></Panel>
      </div>
    </div>
  );
}
