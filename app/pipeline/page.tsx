"use client";
import { useState } from "react";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import JobConsole, { StatusDot } from "@/components/JobConsole";
import { useJobs } from "@/components/JobsProvider";
import StageTrigger from "@/components/StageTrigger";
import { STAGES } from "@/lib/pipeline";

export default function Pipeline() {
  const { jobs } = useJobs();
  const [focus, setFocus] = useState<string>();
  const job = jobs.find(j => j.id === focus) ?? jobs[0];
  const buttons = STAGES.filter(s => s.action).length;
  return (
    <div className="page">
      <PageHeader section="Library / Pipeline" title="From a public source to" accent="a cited answer"
        description="Nine stages, each one a real script on the Mac Studio. Extract and Embed run inside Index. Learn runs at night."
        meta={[["Stages", STAGES.length], ["With a button", buttons], ["Automatic", STAGES.length - buttons]]} />
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_440px]">
        <ol className="grid gap-4">
          {STAGES.map(s => {
            const last = jobs.find(j => j.action === s.action);
            const c = s.id === "raw" ? "var(--mag)" : s.action ? "var(--acc)" : "var(--ok)";
            return (
              <li key={s.id} className="card border-l-[9px] p-4" style={{ borderLeftColor: c }}>
                <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                  <h2 className="text-xl">{s.n}. {s.name}</h2>
                  <span className="text-sm text-mute">{s.short}</span>
                  {last && <button type="button" onClick={() => setFocus(last.id)} className="ml-auto flex items-center gap-2 text-sm underline underline-offset-4"><StatusDot s={last.status} />Last run</button>}
                </div>
                <p className="mt-1.5 max-w-[80ch]">{s.what}</p>
                <dl className="my-4 grid gap-x-8 gap-y-3 border-t border-line pt-3 text-sm md:grid-cols-2">
                  <div className="min-w-0"><dt className="hud-label">Script</dt><dd className="mono mt-1 break-words text-xs">{s.runsOn}</dd></div>
                  <div className="min-w-0"><dt className="hud-label">What it leaves</dt><dd className="mt-1">{s.output}</dd></div>
                  {s.guard && <div className="md:col-span-2"><dt className="hud-label">Safety rule</dt><dd className="mt-1">{s.guard}</dd></div>}
                </dl>
                <StageTrigger stage={s} onStarted={setFocus} />
              </li>
            );
          })}
        </ol>
        <Panel label="Log" flush className="xl:sticky xl:top-[calc(var(--hd,57px)+16px)]"><JobConsole job={job} height={560} /></Panel>
      </div>
    </div>
  );
}
