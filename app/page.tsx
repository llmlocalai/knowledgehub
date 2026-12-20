"use client";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ArrowRight, MousePointerClick, Play } from "lucide-react";
import { motion } from "motion/react";
import { CountUp } from "@/components/CountUp";
import type { SceneStage } from "@/components/three/PipelineScene";
import PipelineFallback from "@/components/three/PipelineFallback";
import { hasWebGL, SceneBoundary } from "@/components/three/SceneBoundary";
import { STAGES, SPECIAL_ACTIONS } from "@/lib/pipeline";
import { SNAPSHOT_AT, sum } from "@/lib/data";
import { useCatalog } from "@/components/useCatalog";
import { num } from "@/lib/format";
import { useJobs } from "@/components/JobsProvider";
import JobConsole, { StatusDot } from "@/components/JobConsole";
import StageTrigger from "@/components/StageTrigger";
import { StorageChart } from "@/components/StorageChart";
import { Panel } from "@/components/hud/Panel";

const PipelineScene = dynamic(() => import("@/components/three/PipelineScene"), {
  ssr: false,
  loading: () => <div className="absolute inset-0 animate-pulse bg-[radial-gradient(ellipse_at_center,#141a27,#0a0d14_70%)]" />,
});

function Tile({ label, value, sub, tone, i }: { label: string; value: React.ReactNode; sub?: string; tone?: string; i: number }) {
  return (
    <motion.div
      className="card p-5"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.15 + i * 0.07, duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className="hud-label">{label}</div>
      <div className="font-display mt-2 text-2xl font-extrabold tracking-[-0.03em]" style={{ color: tone }}>{value}</div>
      {sub && <div className="mt-1.5 text-xs leading-relaxed text-mute">{sub}</div>}
    </motion.div>
  );
}

export default function Home() {
  const { jobs, start, bridge } = useJobs();
  const [sel, setSel] = useState<string | undefined>();
  const [stageId, setStageId] = useState("collect");
  const [gl, setGl] = useState<boolean | null>(null);
  useEffect(() => setGl(hasWebGL()), []);
  const { sources: SOURCES, raw: RAW, live: LIVE, isLive, at } = useCatalog();
  const raw = sum(RAW), live = sum(LIVE);
  const health = useMemo(() => {
    const c: Record<string, number> = {};
    SOURCES.forEach(s => { const k = s.manual ? "manual" : s.health ?? "not run"; c[k] = (c[k] ?? 0) + 1; });
    return c;
  }, [SOURCES]);
  const stage = STAGES.find(s => s.id === stageId)!;
  const job = jobs.find(j => j.id === sel) ?? jobs[0];
  const sceneStages: SceneStage[] = useMemo(
    () => STAGES.map(s => ({ id: s.id, n: s.n, name: s.name, short: s.short, kind: s.id === "raw" ? "raw" : s.action ? "action" : "auto" })),
    [],
  );
  const runningStages = STAGES.filter(s => s.action && jobs.some(j => j.action === s.action && (j.status === "running" || j.status === "queued"))).map(s => s.id);

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-6">
      <section className="relative h-[560px] overflow-hidden rounded-[24px] border border-white/10 bg-[#0a0d14] shadow-[0_40px_120px_-40px_rgba(255,122,69,.28)]">
        {gl === false ? (
          <PipelineFallback stages={sceneStages} selected={stageId} onSelect={setStageId} />
        ) : (
          <SceneBoundary fallback={<PipelineFallback stages={sceneStages} selected={stageId} onSelect={setStageId} />}>
            <PipelineScene stages={sceneStages} selected={stageId} running={runningStages} onSelect={setStageId} />
          </SceneBoundary>
        )}
        <div className="pointer-events-none absolute inset-x-0 top-0 flex items-start justify-between gap-4 p-6">
          <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}>
            <div className="eyebrow text-white/50">MACLLP · Mac Studio M3 Ultra · /Volumes/AI_DATA</div>
            <h1 className="mt-2 text-3xl text-white">
              Knowledge <span className="text-accent-grad">pipeline</span>
            </h1>
            <p className="mt-2 max-w-md text-sm text-white/60">From 84 public sources to cited answers. Every stage is a real script on the Mac. Pick one and run it.</p>
          </motion.div>
          <div className="glass flex items-center gap-2 rounded-full px-3 py-1.5 text-xs text-white/80">
            <span className={`size-2 rounded-full ${bridge.online ? "bg-ok shadow-[0_0_12px_var(--ok)]" : "bg-warn shadow-[0_0_12px_var(--warn)]"}`} />
            {bridge.online ? (bridge.writable ? "Live: Mac bridge" : "Live · read-only") : "Demo mode"}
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
              <Link href="/pipeline" className="pointer-events-auto ml-auto flex items-center gap-1 text-xs text-brand-2 hover:underline">stage detail <ArrowRight size={12} /></Link>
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
        <Tile i={4} label="Runs this session" value={String(jobs.length)} sub={`${jobs.filter(j => j.status === "running").length} running · ${isLive ? `live ${at?.slice(11, 16) ?? ""}` : `catalog ${SNAPSHOT_AT.slice(0, 10)}`}`} tone="var(--color-brand)" />
      </section>

      <Panel label="Storage by domain" code="GB · RAW VS LIVE" status="live">
        <StorageChart raw={RAW} live={LIVE} />
      </Panel>

      <section className="grid lg:grid-cols-[1fr_360px] gap-4">
        <Panel label="Console" code={job?.action ?? "IDLE"} status={job?.status === "running" ? "live" : "idle"} flush>
          <JobConsole job={job} height={330} />
        </Panel>
        <div className="flex flex-col gap-3">
          <Panel label="Download jobs" code="4 STREAMS">
            <div className="flex flex-col gap-2">
              {SPECIAL_ACTIONS.map(a => (
                <div key={a.action} className="flex items-center gap-2">
                  <div className="flex-1 min-w-0"><div className="text-sm">{a.label}</div><div className="text-xs text-mute truncate">{a.what}</div></div>
                  <button type="button" className="btn" onClick={() => setSel(start(a.action, a.label, {}, a.demo))}><Play size={12} /></button>
                </div>
              ))}
            </div>
          </Panel>
          <Panel label="Recent runs" code={`${jobs.length}`}>
            {jobs.length === 0 && <div className="text-xs text-mute">None yet.</div>}
            <div className="flex flex-col gap-1 max-h-48 overflow-auto">
              {jobs.slice(0, 12).map(j => (
                <button key={j.id} onClick={() => setSel(j.id)} className={`flex items-center gap-2 text-left text-xs rounded px-2 py-1 ${job?.id === j.id ? "bg-panel2" : ""}`}>
                  <StatusDot s={j.status} /><span className="truncate flex-1">{j.label}</span><span className="text-mute">{j.mode}</span>
                </button>
              ))}
            </div>
          </Panel>
        </div>
      </section>
    </div>
  );
}
