"use client";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useMemo, useState } from "react";
import { ArrowRight, MousePointerClick, Play } from "lucide-react";
import { motion } from "motion/react";
import { CountUp } from "@/components/CountUp";
import type { SceneStage } from "@/components/three/PipelineScene";
import { STAGES, SPECIAL_ACTIONS } from "@/lib/pipeline";
import { LIVE, RAW, SNAPSHOT_AT, SOURCES, sum } from "@/lib/data";
import { num } from "@/lib/format";
import { useJobs } from "@/components/JobsProvider";
import JobConsole, { StatusDot } from "@/components/JobConsole";
import StageTrigger from "@/components/StageTrigger";
import { StorageChart } from "@/components/StorageChart";

const PipelineScene = dynamic(() => import("@/components/three/PipelineScene"), {
  ssr: false,
  loading: () => <div className="absolute inset-0 animate-pulse bg-[radial-gradient(ellipse_at_center,#111a33,#05070d_70%)]" />,
});

function Tile({ label, value, sub, tone, i }: { label: string; value: React.ReactNode; sub?: string; tone?: string; i: number }) {
  return (
    <motion.div
      className="card p-5"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.15 + i * 0.07, duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className="text-[11px] font-medium uppercase tracking-[0.12em] text-mute">{label}</div>
      <div className="mt-2 text-3xl font-semibold tracking-tight" style={{ color: tone }}>{value}</div>
      {sub && <div className="mt-1.5 text-xs leading-relaxed text-mute">{sub}</div>}
    </motion.div>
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
  const sceneStages: SceneStage[] = useMemo(
    () => STAGES.map(s => ({ id: s.id, n: s.n, name: s.name, short: s.short, kind: s.id === "raw" ? "raw" : s.action ? "action" : "auto" })),
    [],
  );
  const runningStages = STAGES.filter(s => s.action && jobs.some(j => j.action === s.action && (j.status === "running" || j.status === "queued"))).map(s => s.id);

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-6">
      <section className="relative h-[540px] overflow-hidden rounded-2xl border border-white/10 bg-[#05070d] shadow-2xl shadow-black/40">
        <PipelineScene stages={sceneStages} selected={stageId} running={runningStages} onSelect={setStageId} />
        <div className="pointer-events-none absolute inset-x-0 top-0 flex items-start justify-between gap-4 p-6">
          <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}>
            <div className="font-mono text-[11px] uppercase tracking-[0.2em] text-white/50">MACLLP · Mac Studio M3 Ultra · /Volumes/AI_DATA</div>
            <h1 className="mt-2 text-4xl font-semibold tracking-tight text-white md:text-5xl">
              Knowledge <span className="bg-gradient-to-r from-[#8fb0ff] via-[#c4b5fd] to-[#5eead4] bg-clip-text text-transparent">pipeline</span>
            </h1>
            <p className="mt-2 max-w-md text-sm text-white/60">From 84 public sources to cited answers. Every stage is a real script on the Mac. Pick one and run it.</p>
          </motion.div>
          <div className="glass flex items-center gap-2 rounded-full px-3 py-1.5 text-xs text-white/80">
            <span className={`size-2 rounded-full ${bridge.online ? "bg-emerald-400 shadow-[0_0_12px] shadow-emerald-400" : "bg-amber-400 shadow-[0_0_12px] shadow-amber-400"}`} />
            {bridge.online ? "Live: Mac bridge" : "Demo mode"}
          </div>
        </div>
        <div className="pointer-events-none absolute bottom-[132px] left-6 flex items-center gap-1.5 text-[11px] text-white/40">
          <MousePointerClick className="size-3.5" /> click a stage · move to orbit
        </div>
        <motion.div
          key={stage.id}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
          className="glass absolute inset-x-4 bottom-4 grid gap-4 rounded-xl p-4 text-white lg:grid-cols-[1fr_auto]"
        >
          <div className="min-w-0 text-sm">
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs text-white/50">{String(stage.n).padStart(2, "0")}</span>
              <span className="font-semibold">{stage.name}</span>
              <span className="rounded-full border border-white/15 px-2 py-0.5 text-[10px] uppercase tracking-wide text-white/60">{stage.action ? "trigger" : "automatic"}</span>
              <Link href="/pipeline" className="pointer-events-auto ml-auto flex items-center gap-1 text-xs text-[#8fb0ff] hover:underline">stage detail <ArrowRight size={12} /></Link>
            </div>
            <p className="mt-1 line-clamp-2 text-white/70">{stage.what}</p>
            <div className="mt-1.5 truncate font-mono text-[11px] text-white/45">{stage.runsOn}</div>
          </div>
          <div className="min-w-64 [&_.btn]:border-white/15 [&_.btn]:bg-white/10 [&_.btn]:text-white [&_label]:text-white/60 [&_select]:border-white/15 [&_select]:bg-white/5 [&_input]:border-white/15 [&_input]:bg-white/5 [&_.chip]:border-white/15 [&_.chip]:text-white/60">
            <StageTrigger stage={stage} onStarted={setSel} compact />
          </div>
        </motion.div>
      </section>

      <section className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <Tile i={0} label="Raw store" value={<><CountUp to={raw.bytes / 1e9} decimals={1} /> GB</>} sub={`${num(raw.files)} original files, not extracted`} tone="var(--color-raw)" />
        <Tile i={1} label="Live knowledge bank" value={<><CountUp to={live.bytes / 1e9} decimals={1} /> GB</>} sub={`${num(live.files)} files in the indexed tree`} />
        <Tile i={2} label="Registered sources" value={<CountUp to={SOURCES.length} />} sub={Object.entries(health).map(([k, v]) => `${v} ${k}`).join(" / ")} />
        <Tile i={3} label="Learned atoms" value={<><CountUp to={5.77} decimals={2} />M</>} sub="48,958 verified claims (audit 2026-12-13)" tone="var(--color-ok)" />
        <Tile i={4} label="Runs this session" value={String(jobs.length)} sub={`${jobs.filter(j => j.status === "running").length} running · catalog ${SNAPSHOT_AT.slice(0, 10)}`} tone="var(--color-brand)" />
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
