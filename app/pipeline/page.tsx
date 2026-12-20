"use client";
import { motion } from "motion/react";
import { useState } from "react";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import JobConsole, { StatusDot } from "@/components/JobConsole";
import { useJobs } from "@/components/JobsProvider";
import StageTrigger from "@/components/StageTrigger";
import { STAGES } from "@/lib/pipeline";

const tone = (id: string, action?: string) => (id === "raw" ? "var(--raw)" : action ? "var(--brand)" : "var(--ok)");

export default function Pipeline() {
  const { jobs } = useJobs();
  const [focus, setFocus] = useState<string | undefined>();
  const job = jobs.find(j => j.id === focus);
  const triggers = STAGES.filter(s => s.action).length;
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-8">
      <PageHeader
        index="02"
        section="Knowledge / Pipeline"
        title="Nine stages,"
        accent="one chain of custody"
        description="Every stage is a real script on the Mac Studio. Triggers run a whitelisted command; extract and embed run inside Index; Learn runs in the nightly cycle. Nothing reaches an answer without a source."
        meta={[["Stages", STAGES.length], ["Triggers", triggers], ["Automatic", STAGES.length - triggers]]}
      />
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_460px]">
        <ol className="relative flex flex-col gap-4 pl-14">
          <div className="absolute bottom-6 left-[19px] top-6 w-px bg-gradient-to-b from-brand via-raw to-ok opacity-60" />
          {STAGES.map((s, i) => {
            const last = jobs.find(j => j.action === s.action);
            const c = tone(s.id, s.action);
            return (
              <motion.li key={s.id} initial={{ opacity: 0, x: -12 }} whileInView={{ opacity: 1, x: 0 }} viewport={{ once: true, margin: "-30px" }}
                transition={{ duration: 0.55, delay: i * 0.04, ease: [0.16, 1, 0.3, 1] }} className="relative">
                <div className="absolute -left-14 top-4 grid size-10 place-items-center rounded-full border bg-background font-mono text-xs"
                  style={{ borderColor: c, color: c, boxShadow: `0 0 18px -4px ${c}` }}>
                  {String(s.n).padStart(2, "0")}
                </div>
                <div className="card p-5">
                  <div className="flex flex-wrap items-center gap-3">
                    <h3 className="text-lg font-semibold tracking-tight">{s.name}</h3>
                    <span className="hud-label">{s.short}</span>
                    <span className="chip" style={{ color: c, borderColor: `color-mix(in oklch, ${c} 40%, transparent)` }}>{s.action ? "trigger" : "automatic"}</span>
                    {last && (
                      <button type="button" onClick={() => setFocus(last.id)} className="ml-auto flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-mute hover:text-text">
                        <StatusDot s={last.status} />last run
                      </button>
                    )}
                  </div>
                  <p className="mt-2 text-sm leading-relaxed text-mute">{s.what}</p>
                  <dl className="mt-4 grid gap-x-8 gap-y-2 border-t border-line/60 pt-3 text-xs md:grid-cols-2">
                    <div><dt className="hud-label">Runs</dt><dd className="mono mt-1 text-text/90">{s.runsOn}</dd></div>
                    <div><dt className="hud-label">Output</dt><dd className="mt-1 text-text/90">{s.output}</dd></div>
                    {s.guard && <div className="md:col-span-2"><dt className="hud-label">Guard</dt><dd className="mt-1 text-text/90">{s.guard}</dd></div>}
                  </dl>
                  <div className="mt-4"><StageTrigger stage={s} compact onStarted={setFocus} /></div>
                </div>
              </motion.li>
            );
          })}
        </ol>
        <div className="sticky top-28">
          <Panel label="Console" code="LIVE TAIL" status={job?.status === "running" ? "live" : "idle"} flush>
            <JobConsole job={job ?? jobs[0]} height={560} />
          </Panel>
        </div>
      </div>
    </div>
  );
}
