"use client";
import { useState } from "react";
import { STAGES } from "@/lib/pipeline";
import { useJobs } from "@/components/JobsProvider";
import JobConsole, { StatusDot } from "@/components/JobConsole";
import StageTrigger from "@/components/StageTrigger";

export default function Pipeline() {
  const { jobs } = useJobs();
  const [focus, setFocus] = useState<string | undefined>();
  const job = jobs.find(j => j.id === focus);
  return (
    <div className="max-w-[1400px] flex flex-col gap-4">
      <div>
        <h1 className="text-2xl font-semibold">Knowledge pipeline</h1>
        <p className="text-sm text-mute">Nine stages. Stages with a trigger run a whitelisted command on the Mac (or a simulation in demo mode). Extract and embed run inside the Index trigger; Learn runs in the nightly cycle.</p>
      </div>
      <div className="grid lg:grid-cols-[1fr_480px] gap-4 items-start">
        <ol className="flex flex-col gap-3">
          {STAGES.map(s => {
            const last = jobs.find(j => j.action === s.action);
            return (
              <li key={s.id} className={`card p-4 ${s.id === "raw" ? "border-dashed" : ""}`}>
                <div className="flex items-start gap-4">
                  <div className="h-8 w-8 shrink-0 rounded-full border border-line grid place-items-center text-sm" style={{ color: s.id === "raw" ? "var(--color-raw)" : undefined }}>{s.n}</div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2"><span className="font-medium">{s.name}</span><span className="text-xs text-mute">{s.short}</span>
                      {last && <button onClick={() => setFocus(last.id)} className="ml-auto flex items-center gap-1 text-xs text-mute"><StatusDot s={last.status} />last run</button>}</div>
                    <p className="text-sm text-mute mt-1">{s.what}</p>
                    <div className="grid md:grid-cols-2 gap-x-6 gap-y-1 text-xs mt-2">
                      <div><span className="text-mute">runs </span><span className="mono">{s.runsOn}</span></div>
                      <div><span className="text-mute">output </span>{s.output}</div>
                      {s.guard && <div className="md:col-span-2"><span className="text-mute">guard </span>{s.guard}</div>}
                    </div>
                    <div className="mt-3"><StageTrigger stage={s} compact onStarted={setFocus} /></div>
                  </div>
                </div>
              </li>
            );
          })}
        </ol>
        <div className="sticky top-6"><JobConsole job={job ?? jobs[0]} height={520} /></div>
      </div>
    </div>
  );
}
