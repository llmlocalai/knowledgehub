"use client";
import { toast } from "sonner";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import type { ActionId } from "@/lib/pipeline";

export type JobStatus = "queued" | "running" | "done" | "failed";
export type Job = {
  id: string;
  action: ActionId;
  label: string;
  params: Record<string, string | number>;
  mode: "live" | "demo";
  status: JobStatus;
  started: number;
  finished?: number;
  log: string[];
  progress: number; // 0..1
  remoteId?: string;
};

// online: the bridge answers. writable: the deployment allows live triggers (HUB_PASS is set).
type BridgeState = { online: boolean; writable: boolean; checked: boolean; flows?: boolean; login?: boolean; host?: string; detail?: string };

type Ctx = {
  jobs: Job[];
  bridge: BridgeState;
  mode: { live: boolean; canRun: boolean; label: string }; // the one status every page shows
  refreshBridge: () => Promise<void>;
  start: (action: ActionId, label: string, params: Record<string, string | number>, demoLines: string[]) => string;
  clear: () => void;
};

const JobsCtx = createContext<Ctx | null>(null);
const KEY = "kh.jobs.v1";

export function JobsProvider({ children }: { children: React.ReactNode }) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [bridge, setBridge] = useState<BridgeState>({ online: false, writable: false, checked: false });
  const timers = useRef<Record<string, ReturnType<typeof setInterval>>>({});
  const seen = useRef<Record<string, Job["status"]>>({});

  // Restore history. A simulated run that was mid-flight when the page closed cannot resume,
  // so it is closed as interrupted; a live run is re-attached to its bridge job further down.
  const restored = useRef<Job[]>([]);
  useEffect(() => {
    try {
      const s = localStorage.getItem(KEY);
      if (!s) return;
      const list: Job[] = JSON.parse(s);
      const fixed = list.map(j =>
        (j.status === "running" || j.status === "queued") && !(j.mode === "live" && j.remoteId)
          ? { ...j, status: "failed" as const, finished: j.finished ?? Date.now(), log: [...j.log, "interrupted: the page was closed before this run finished"] }
          : j,
      );
      restored.current = fixed.filter(j => j.mode === "live" && j.remoteId && (j.status === "running" || j.status === "queued"));
      for (const j of fixed) seen.current[j.id] = j.status;
      setJobs(fixed);
    } catch {}
  }, []);
  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(jobs.slice(0, 60))); } catch {}
  }, [jobs]);

  const patch = useCallback((id: string, f: (j: Job) => Job) => setJobs(js => js.map(j => (j.id === id ? f(j) : j))), []);

  const refreshBridge = useCallback(async () => {
    try {
      const r = await fetch("/api/bridge/health", { cache: "no-store" });
      const d = await r.json();
      if (r.status === 401 && d.signin) { window.top?.location.assign(`/login?next=${encodeURIComponent(window.location.pathname + window.location.search)}`); return; }
      setBridge({ online: !!d.ok, writable: !!d.ok && d.writable !== false, checked: true, flows: !!d.flows, login: !!d.login, host: d.host, detail: d.detail });
    } catch (e) {
      setBridge({ online: false, writable: false, checked: true, detail: String(e) });
    }
  }, []);
  useEffect(() => { refreshBridge(); const t = setInterval(refreshBridge, 30000); return () => clearInterval(t); }, [refreshBridge]);

  const runDemo = useCallback((id: string, lines: string[], params: Record<string, string | number>) => {
    const p = String(Object.values(params)[0] ?? "");
    const script = ["REHEARSAL: nothing runs on the Mac. The lines below are an example of the log.", ...(lines.length ? lines : ["started", "working ...", "done"])].map(l => l.replaceAll("{p}", p));
    let i = 0;
    patch(id, j => ({ ...j, status: "running" }));
    timers.current[id] = setInterval(() => {
      if (i < script.length) {
        const line = `[${new Date().toLocaleTimeString()}] ${script[i]}`;
        i++;
        patch(id, j => ({ ...j, log: [...j.log, line], progress: i / script.length }));
      } else {
        clearInterval(timers.current[id]);
        patch(id, j => ({ ...j, status: "done", finished: Date.now(), progress: 1 }));
      }
    }, 650 + Math.random() * 500);
  }, [patch]);

  // Follow one bridge job until it ends. A 404 means the bridge restarted and forgot the job,
  // so the run is closed instead of polling forever; network errors are retried.
  const follow = useCallback((id: string, remoteId: string) => {
    clearInterval(timers.current[id]);
    let misses = 0;
    timers.current[id] = setInterval(async () => {
      try {
        const r = await fetch(`/api/bridge/jobs/${remoteId}`, { cache: "no-store" });
        if (r.status === 404) {
          clearInterval(timers.current[id]);
          patch(id, j => ({ ...j, status: "failed", finished: Date.now(), log: [...j.log, "lost: the bridge no longer knows this job (it was restarted)"] }));
          return;
        }
        const s = await r.json();
        if (!r.ok) throw new Error(s.error ?? `HTTP ${r.status}`);
        misses = 0;
        const st: JobStatus = s.status === "done" ? "done" : s.status === "failed" || s.status === "lost" ? "failed" : "running";
        patch(id, j => ({
          ...j,
          log: s.tail?.length ? s.tail : s.waiting ? [`waiting: ${s.waiting}`] : j.log,
          status: st,
          progress: st === "running" ? Math.min(0.95, j.progress + 0.03) : 1,
          finished: st === "running" ? undefined : Date.now(),
        }));
        if (st !== "running") clearInterval(timers.current[id]);
      } catch {
        if (++misses >= 24) {
          clearInterval(timers.current[id]);
          patch(id, j => ({ ...j, status: "failed", finished: Date.now(), log: [...j.log, "disconnected: no answer from the bridge for a minute; the job may still be running on the Mac (see Runs or Monitor)"] }));
        }
      }
    }, 2500);
  }, [patch]);

  const runLive = useCallback(async (id: string, action: ActionId, params: Record<string, string | number>) => {
    try {
      const r = await fetch("/api/bridge/jobs", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, params }),
      });
      const d = await r.json();
      if (!r.ok || !d.id) throw new Error(d.error || `bridge refused (${r.status})`);
      patch(id, j => ({ ...j, remoteId: d.id, status: "running", log: [...j.log, `bridge job ${d.id}: ${d.cmd ?? action}`] }));
      follow(id, d.id);
    } catch (e) {
      patch(id, j => ({ ...j, status: "failed", finished: Date.now(), log: [...j.log, `ERROR ${e instanceof Error ? e.message : String(e)}`] }));
    }
  }, [patch, follow]);

  // Re-attach live runs restored from storage once the bridge answers.
  useEffect(() => {
    if (!bridge.online || restored.current.length === 0) return;
    for (const j of restored.current) if (j.remoteId) follow(j.id, j.remoteId);
    restored.current = [];
  }, [bridge.online, follow]);

  const start = useCallback<Ctx["start"]>((action, label, params, demoLines) => {
    const id = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
    // Live only when the bridge answers AND the deployment allows writes; otherwise simulate and say why.
    const mode: Job["mode"] = bridge.online && bridge.writable ? "live" : "demo";
    if (bridge.online && !bridge.writable) toast.warning("Live triggers are off", { description: "Set HUB_PASS on the Vercel project to run jobs on the Mac. Running a simulation." });
    const job: Job = { id, action, label, params, mode, status: "queued", started: Date.now(), log: [], progress: 0 };
    setJobs(js => [job, ...js]);
    if (mode === "live") runLive(id, action, params); else runDemo(id, demoLines, params);
    return id;
  }, [bridge.online, bridge.writable, runDemo, runLive]);

  // Toast once per status change: started, finished, failed.
  useEffect(() => {
    for (const j of jobs) {
      const prev = seen.current[j.id];
      if (prev === j.status) continue;
      seen.current[j.id] = j.status;
      const tag = j.mode === "live" ? "on the Mac" : "rehearsal";
      if (prev === undefined) toast(`${j.label}`, { id: j.id, description: `Started (${tag})` });
      else if (j.status === "done") toast.success(j.label, { id: j.id, description: `Finished (${tag})` });
      else if (j.status === "failed") toast.error(j.label, { id: j.id, description: j.log.at(-1) ?? "Failed" });
    }
  }, [jobs]);

  const clear = useCallback(() => {
    Object.values(timers.current).forEach(clearInterval);
    setJobs([]);
  }, []);

  // The same words and the same test as the command center.
  const live = bridge.online && !!bridge.flows;
  const mode = {
    live,
    canRun: bridge.online && bridge.writable,
    label: !bridge.checked ? "Checking" : live ? (bridge.writable ? "Live on the Mac" : "Live, read only") : bridge.online ? "Bridge needs the update" : "Rehearsal",
  };

  return <JobsCtx.Provider value={{ jobs, bridge, mode, refreshBridge, start, clear }}>{children}</JobsCtx.Provider>;
}

export function useJobs() {
  const c = useContext(JobsCtx);
  if (!c) throw new Error("useJobs outside JobsProvider");
  return c;
}
