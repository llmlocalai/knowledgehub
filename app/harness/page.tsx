"use client";
import { useState } from "react";
import { Check, Play } from "lucide-react";
import { useJobs } from "@/components/JobsProvider";
import JobConsole from "@/components/JobConsole";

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
  return (
    <div className="max-w-[1400px] flex flex-col gap-4">
      <div><h1 className="text-2xl font-semibold">Harness: ask to tested script</h1>
        <p className="text-sm text-mute">apps/harness/ask2script.py. A plain-language ask goes in; one script with passing tests and evidence comes out. Nothing is called done without a passing test for every acceptance check.</p></div>
      <div className="card p-4 overflow-x-auto">
        <div className="flex gap-2 min-w-max">
          {STEPS.map(([n, d], i) => (
            <div key={n} className={`w-40 rounded-lg border p-2 ${n === "Approval" ? "border-warn" : "border-line"}`}>
              <div className="text-xs text-mute">{i + 1}</div><div className="text-sm font-medium">{n}</div><div className="text-xs text-mute mt-1">{d}</div>
            </div>
          ))}
        </div>
      </div>
      <div className="grid lg:grid-cols-[1fr_1fr] gap-4">
        <div className="card p-4 flex flex-col gap-3">
          <label className="text-xs text-mute flex flex-col gap-1">Ask
            <textarea rows={4} value={ask} onChange={e => setAsk(e.target.value)} className="bg-panel2 border border-line rounded-md p-2 text-sm text-text" /></label>
          <button className="btn btn-primary w-fit" onClick={() => setSel(start("harness.ask", "Harness: new ask", { ask }, DEMO_ASK))}><Play size={14} />Write the spec</button>
          <div className="border-t border-line pt-3 flex items-end gap-2">
            <label className="text-xs text-mute flex flex-col gap-1 flex-1">Run id to approve
              <input value={run} onChange={e => setRun(e.target.value)} placeholder="20261219-105305-write-unit-cost-breach-py" className="bg-panel2 border border-line rounded-md px-2 py-1 text-sm text-text mono" /></label>
            <button className="btn" disabled={!run} onClick={() => setSel(start("harness.approve", `Harness: approve ${run}`, { run }, DEMO_APPROVE))}><Check size={14} />Approve and build</button>
          </div>
          <div className="text-xs text-mute">Roles from contract.json:
            <div className="grid grid-cols-2 gap-x-4 mt-1">{ROLES.map(([r, m]) => <div key={r}><span className="text-text">{r}</span> {m}</div>)}</div>
            <div className="mt-1">Budgets: 4 build tries, 60 s test timeout, sandbox network off, Ollama ceiling 56 GB.</div></div>
        </div>
        <JobConsole job={job} height={340} />
      </div>
    </div>
  );
}
