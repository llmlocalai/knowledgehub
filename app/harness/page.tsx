"use client";
import { useState } from "react";
import { Check, Play } from "lucide-react";
import { useJobs } from "@/components/JobsProvider";
import JobConsole from "@/components/JobConsole";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";

const STEPS = [
  ["Intake", "Reads the ask, finds named files and interfaces."],
  ["Spec", "Worker writes a specification with acceptance checks; the checker reviews it."],
  ["Approval", "Stops. The owner approves the spec (autonomy: propose)."],
  ["Tests", "Hidden-from-build tests, one per acceptance check."],
  ["Build", "Worker writes the script; up to 4 tries."],
  ["Static", "Flags network imports and secrets patterns before anything runs."],
  ["Verify", "Runs tests in a sandbox with network off; checker disputes weak evidence."],
  ["Deliver", "Script, tests and evidence.json land in workspace/<run>/."],
  ["Record", "runs.jsonl: status, attempts, model calls, tokens, seconds."],
];
const ROLES = [["worker", "qwen3.8:27b"], ["checker", "inkling-2-mini:26b-a5b-nvfp4"], ["decision", "Qwen3.5-9B-4bit (mlx)"], ["specialist", "Qwen3.5-9B-4bit :8082"]];
const DEMO_ASK = [
  "run 20261219-xxxx  intake: names unit_cost_breach.py",
  "spec: 6 acceptance checks (significant 15%/30%, critical 25%/50%, Decimal only)",
  "checker: spec OK",
  "STOP: spec written to workspace/<run>/spec.md, waiting for approval",
];
const DEMO_APPROVE = ["approved", "tests: 6 written", "build try 1: 2/6 failing", "build try 2: 6/6 passing", "static: no network imports, no secrets", "verify: checker PASS", "delivered unit_cost_breach.py + evidence.json", "record: status=delivered attempts=2 seconds=251"];

export default function Harness() {
  const { start, jobs } = useJobs();
  const [ask, setAsk] = useState("Write reconcile_cvn79.py that matches J-book P-40 line items to USAspending obligations by fiscal year and budget line item, and reports breaks over $1M.");
  const [run, setRun] = useState("");
  const [sel, setSel] = useState<string>();
  const job = jobs.find(j => j.id === sel) ?? jobs.find(j => j.action.startsWith("harness"));
  // Light up the stepper from the console: each log line moves the run one step on.
  const stepOf = (() => {
    if (!job) return -1;
    const text = job.log.join("\n").toLowerCase();
    const marks = ["intake", "spec", "stop", "tests", "build", "static", "verify", "delivered", "record"];
    let k = -1;
    marks.forEach((m, i) => { if (text.includes(m)) k = i; });
    return job.status === "done" && job.action === "harness.approve" ? 8 : k;
  })();
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-8">
      <PageHeader
        index="10"
        section="AI / Harness"
        title="Ask in plain words."
        accent="Get tested code."
        description={<><span className="mono text-text">apps/harness/ask2script.py</span>. An ask goes in; one script with passing tests and evidence comes out. Nothing is called done without a passing test for every acceptance check.</>}
        meta={[["Steps", STEPS.length], ["Build tries", 4], ["Sandbox", "net off"]]}
      />
      <Panel label="Run path" code={stepOf >= 0 ? `STEP ${stepOf + 1} / 9` : "IDLE"} status={job?.status === "running" ? "live" : "idle"}>
        <div className="relative grid grid-cols-3 gap-3 md:grid-cols-9">
          <div className="absolute left-[5%] right-[5%] top-[18px] hidden h-px bg-line md:block" />
          <div className="absolute left-[5%] top-[18px] hidden h-px bg-brand shadow-[0_0_8px_var(--brand)] transition-all duration-700 md:block"
            style={{ width: `${Math.max(0, stepOf) / 8 * 90}%` }} />
          {STEPS.map(([n, d], i) => {
            const state = i < stepOf ? "done" : i === stepOf ? "now" : "todo";
            return (
              <div key={n} className="relative flex flex-col items-center text-center">
                <div className={`relative z-10 grid size-9 place-items-center rounded-full border bg-background font-mono text-xs transition-all ${state === "done" ? "border-brand text-brand" : state === "now" ? "border-brand bg-brand text-primary-foreground shadow-[0_0_18px_var(--brand)]" : n === "Approval" ? "border-warn/60 text-warn" : "border-line text-mute"}`}>
                  {state === "done" ? <Check size={14} /> : String(i + 1).padStart(2, "0")}
                </div>
                <div className="mt-2 text-sm font-medium">{n}</div>
                <div className="mt-1 text-[11px] leading-snug text-mute">{d}</div>
              </div>
            );
          })}
        </div>
      </Panel>
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel label="Mission brief" code="NEW ASK">
          <div className="flex flex-col gap-4">
            <label className="flex flex-col gap-2"><span className="hud-label">Ask</span>
              <textarea rows={5} value={ask} onChange={e => setAsk(e.target.value)} className="field resize-none leading-relaxed" /></label>
            <button type="button" className="btn btn-primary w-fit" onClick={() => setSel(start("harness.ask", "Harness: new ask", { ask }, DEMO_ASK))}><Play size={13} />Write the spec</button>
            <div className="flex items-end gap-2 border-t border-line/60 pt-4">
              <label className="flex flex-1 flex-col gap-2"><span className="hud-label">Run id to approve</span>
                <input value={run} onChange={e => setRun(e.target.value)} placeholder="20261219-105305-write-unit-cost-breach-py" className="field font-mono text-xs" /></label>
              <button type="button" className="btn" disabled={!run} onClick={() => setSel(start("harness.approve", `Harness: approve ${run}`, { run }, DEMO_APPROVE))}><Check size={13} />Approve and build</button>
            </div>
            <div className="grid grid-cols-2 gap-2 border-t border-line/60 pt-4">
              {ROLES.map(([r, m]) => (
                <div key={r} className="rounded-[12px] border border-line/70 bg-background/40 px-3 py-2"><div className="hud-label">{r}</div><div className="mono mt-1 truncate text-xs">{m}</div></div>
              ))}
            </div>
            <div className="hud-label">Budgets · 4 build tries · 60 s test timeout · sandbox network off · Ollama ceiling 56 GB</div>
          </div>
        </Panel>
        <Panel label="Console" code={job?.action ?? "IDLE"} status={job?.status === "running" ? "live" : "idle"} flush>
          <JobConsole job={job} height={470} />
        </Panel>
      </div>
    </div>
  );
}
