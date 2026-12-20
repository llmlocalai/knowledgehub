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

type BridgeState = { online: boolean; checked: boolean; host?: string; detail?: string };

type Ctx = {
  jobs: Job[];
  bridge: BridgeState;
  refreshBridge: () => Promise<void>;
  start: (action: ActionId, label: string, params: Record<string, string | number>, demoLines: string[]) => string;
  clear: () => void;
};

const JobsCtx = createContext<Ctx | null>(null);
const KEY = "kh.jobs.v1";

export function JobsProvider({ children }: { children: React.ReactNode }) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [bridge, setBridge] = useState<BridgeState>({ online: false, checked: false });
  const timers = useRef<Record<string, ReturnType<typeof setInterval>>>({});

  useEffect(() => {
    try { const s = localStorage.getItem(KEY); if (s) setJobs(JSON.parse(s)); } catch {}
  }, []);
  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(jobs.slice(0, 60))); } catch {}
  }, [jobs]);

  const patch = useCallback((id: string, f: (j: Job) => Job) => setJobs(js => js.map(j => (j.id === id ? f(j) : j))), []);

  const refreshBridge = useCallback(async () => {
    try {
      const r = await fetch("/api/bridge/health", { cache: "no-store" });
      const d = await r.json();
      setBridge({ online: !!d.ok, checked: true, host: d.host, detail: d.detail });
    } catch (e) {
      setBridge({ online: false, checked: true, detail: String(e) });
    }
  }, []);
  useEffect(() => { refreshBridge(); const t = setInterval(refreshBridge, 30000); return () => clearInterval(t); }, [refreshBridge]);

  const runDemo = useCallback((id: string, lines: string[], params: Record<string, string | number>) => {
    const p = String(Object.values(params)[0] ?? "");
    const script = (lines.length ? lines : ["started", "working ...", "done"]).map(l => l.replaceAll("{p}", p));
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

  const runLive = useCallback(async (id: string, action: ActionId, params: Record<string, string | number>) => {
    try {
      const r = await fetch("/api/bridge/jobs", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, params }),
      });
      const d = await r.json();
      if (!r.ok || !d.id) throw new Error(d.error || `bridge refused (${r.status})`);
      patch(id, j => ({ ...j, remoteId: d.id, status: "running", log: [...j.log, `bridge job ${d.id}: ${d.cmd ?? action}`] }));
      timers.current[id] = setInterval(async () => {
        try {
          const s = await (await fetch(`/api/bridge/jobs/${d.id}`, { cache: "no-store" })).json();
          patch(id, j => ({
            ...j,
            log: s.tail ?? j.log,
            status: s.status === "running" ? "running" : s.status === "done" ? "done" : s.status === "failed" ? "failed" : j.status,
            progress: s.status === "running" ? Math.min(0.95, j.progress + 0.03) : 1,
            finished: s.status === "running" ? undefined : Date.now(),
          }));
          if (s.status !== "running") clearInterval(timers.current[id]);
        } catch { /* keep polling */ }
      }, 2500);
    } catch (e) {
      patch(id, j => ({ ...j, status: "failed", finished: Date.now(), log: [...j.log, `ERROR ${String(e)}`] }));
    }
  }, [patch]);

  const start = useCallback<Ctx["start"]>((action, label, params, demoLines) => {
    const id = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
    const mode: Job["mode"] = bridge.online ? "live" : "demo";
    const job: Job = { id, action, label, params, mode, status: "queued", started: Date.now(), log: [], progress: 0 };
    setJobs(js => [job, ...js]);
    if (mode === "live") runLive(id, action, params); else runDemo(id, demoLines, params);
    return id;
  }, [bridge.online, runDemo, runLive]);

  // Toast once per status change: started, finished, failed.
  const seen = useRef<Record<string, Job["status"]>>({});
  useEffect(() => {
    for (const j of jobs) {
      const prev = seen.current[j.id];
      if (prev === j.status) continue;
      seen.current[j.id] = j.status;
      if (prev === undefined && j.status !== "queued" && j.status !== "running") continue; // restored from storage
      const tag = j.mode === "live" ? "on the Mac" : "demo";
      if (prev === undefined) toast(`${j.label}`, { id: j.id, description: `Started (${tag})` });
      else if (j.status === "done") toast.success(j.label, { id: j.id, description: `Finished (${tag})` });
      else if (j.status === "failed") toast.error(j.label, { id: j.id, description: j.log.at(-1) ?? "Failed" });
    }
  }, [jobs]);

  const clear = useCallback(() => {
    Object.values(timers.current).forEach(clearInterval);
    setJobs([]);
  }, []);

  return <JobsCtx.Provider value={{ jobs, bridge, refreshBridge, start, clear }}>{children}</JobsCtx.Provider>;
}

export function useJobs() {
  const c = useContext(JobsCtx);
  if (!c) throw new Error("useJobs outside JobsProvider");
  return c;
}
