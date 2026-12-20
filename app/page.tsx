"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { ArrowRight, Play } from "lucide-react";
import { STAGES, SPECIAL_ACTIONS } from "@/lib/pipeline";
import { LIVE, RAW, SNAPSHOT_AT, SOURCES, sum } from "@/lib/data";
import { gb, num } from "@/lib/format";
import { useJobs } from "@/components/JobsProvider";
import JobConsole, { StatusDot } from "@/components/JobConsole";
import StageTrigger from "@/components/StageTrigger";
import { StorageChart } from "@/components/StorageChart";

function Tile({ label, value, sub, tone }: { label: string; value: string; sub?: string; tone?: string }) {
  return (
    <div className="card p-4">
      <div className="text-xs text-mute">{label}</div>
      <div className="text-2xl font-semibold mt-1" style={{ color: tone }}>{value}</div>
      {sub && <div className="text-xs text-mute mt-1">{sub}</div>}
    </div>
  );
}

export default function Home() {
  const { jobs, start, bridge } = useJobs();
  const [sel, setSel] = useState<string | undefined>();
  const [stageId, setStageId] = useState("collect");
  const raw = sum(RAW), live = sum(LIVE);
  const health = useMemo(() => {
    const c: Record<string, number> = {};
    SOURCES.forEach(s => { const k = s.manual ? "manual" : s.health ?? "not run"; c[k] = (c[k] ?? 0) + 1; });
    return c;
  }, []);
  const stage = STAGES.find(s => s.id === stageId)!;
  const job = jobs.find(j => j.id === sel) ?? jobs[0];
  const lastByAction = (a?: string) => jobs.find(j => j.action === a);

  return (
    <div className="flex flex-col gap-6 max-w-[1400px]">
      <header className="flex items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Command center</h1>
          <p className="text-sm text-mute">Every AI preparation step on the Mac Studio, from collection to served answers. Pick a stage, trigger it, watch it run.</p>
        </div>
        <div className="text-xs text-mute text-right">catalog snapshot {SNAPSHOT_AT.replace("T", " ")}<br />{bridge.online ? "live bridge connected" : "demo mode"}</div>
      </header>

      <section className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <Tile label="Raw store" value={gb(raw.bytes)} sub={`${num(raw.files)} original files, not extracted`} tone="var(--color-raw)" />
        <Tile label="Live knowledge bank" value={gb(live.bytes)} sub={`${num(live.files)} files in the indexed tree`} />
        <Tile label="Registered sources" value={String(SOURCES.length)} sub={Object.entries(health).map(([k, v]) => `${v} ${k}`).join(" / ")} />
        <Tile label="Learned atoms" value="5.77M" sub="48,958 verified claims (audit 2026-12-13)" tone="var(--color-ok)" />
        <Tile label="Runs this session" value={String(jobs.length)} sub={`${jobs.filter(j => j.status === "running").length} running`} tone="var(--color-brand)" />
      </section>

      <section className="card p-4">
        <div className="flex items-center justify-between mb-3">
          <h2 className="font-medium">Knowledge pipeline</h2>
          <Link href="/pipeline" className="text-xs text-brand flex items-center gap-1">stage detail <ArrowRight size={12} /></Link>
        </div>
        <div className="flex items-stretch gap-1 overflow-x-auto pb-2">
          {STAGES.map((s, i) => {
            const last = lastByAction(s.action);
            const active = s.id === stageId;
            return (
              <div key={s.id} className="flex items-center gap-1">
                <button onClick={() => setStageId(s.id)}
                  className={`text-left rounded-lg border px-3 py-2 w-36 shrink-0 ${active ? "border-brand bg-panel2" : "border-line hover:border-mute"} ${s.id === "raw" ? "border-dashed" : ""}`}>
                  <div className="flex items-center gap-2 text-xs text-mute">{s.n}{last && <StatusDot s={last.status} />}{!s.action && <span className="ml-auto">auto</span>}</div>
                  <div className="text-sm font-medium" style={{ color: s.id === "raw" ? "var(--color-raw)" : undefined }}>{s.name}</div>
                  <div className="text-xs text-mute">{s.short}</div>
                </button>
                {i < STAGES.length - 1 && <ArrowRight size={14} className="text-mute shrink-0" />}
              </div>
            );
          })}
        </div>
        <div className="grid lg:grid-cols-[1fr_auto] gap-4 mt-3 border-t border-line pt-3">
          <div className="text-sm">
            <div className="font-medium">{stage.n}. {stage.name}</div>
            <p className="text-mute mt-1">{stage.what}</p>
            <div className="text-xs mt-2"><span className="text-mute">runs:</span> <span className="mono">{stage.runsOn}</span></div>
            {stage.guard && <div className="text-xs mt-1"><span className="text-mute">guard:</span> {stage.guard}</div>}
          </div>
          <div className="min-w-64"><StageTrigger stage={stage} onStarted={setSel} /></div>
        </div>
      </section>

      <section className="card p-4">
        <div className="flex items-baseline justify-between mb-2">
          <h2 className="font-medium">Storage by domain</h2>
          <span className="text-xs text-mute">GB per numbered folder: raw originals vs the indexed live bank</span>
        </div>
        <StorageChart />
      </section>

      <section className="grid lg:grid-cols-[1fr_360px] gap-4">
        <JobConsole job={job} height={300} />
        <div className="flex flex-col gap-3">
          <div className="card p-4">
            <h2 className="font-medium mb-2">Download jobs</h2>
            <div className="flex flex-col gap-2">
              {SPECIAL_ACTIONS.map(a => (
                <div key={a.action} className="flex items-center gap-2">
                  <div className="flex-1 min-w-0"><div className="text-sm">{a.label}</div><div className="text-xs text-mute truncate">{a.what}</div></div>
                  <button className="btn" onClick={() => setSel(start(a.action, a.label, {}, a.demo))}><Play size={12} /></button>
                </div>
              ))}
            </div>
          </div>
          <div className="card p-4">
            <h2 className="font-medium mb-2">Recent runs</h2>
            {jobs.length === 0 && <div className="text-xs text-mute">None yet.</div>}
            <div className="flex flex-col gap-1 max-h-48 overflow-auto">
              {jobs.slice(0, 12).map(j => (
                <button key={j.id} onClick={() => setSel(j.id)} className={`flex items-center gap-2 text-left text-xs rounded px-2 py-1 ${job?.id === j.id ? "bg-panel2" : ""}`}>
                  <StatusDot s={j.status} /><span className="truncate flex-1">{j.label}</span><span className="text-mute">{j.mode}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
