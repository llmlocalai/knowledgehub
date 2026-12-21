"use client";
import { toast } from "sonner";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import type { ActionId } from "@/lib/pipeline";
import { type Health, sync } from "@/lib/sync";
import { useSync } from "./useSync";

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
  key?: string; // its place on the waiting list
};

type Ctx = {
  jobs: Job[];
  bridge: { online: boolean; health?: Health };
  mode: { live: boolean; canRun: boolean; label: string }; // the one status every page shows
  stop: (job: Job) => void;
  start: (action: ActionId, label: string, params: Record<string, string | number>, demoLines: string[], now?: boolean) => string;
  clear: () => void;
};

const JobsCtx = createContext<Ctx | null>(null);
const KEY = "kh.jobs.v1";

export function JobsProvider({ children }: { children: React.ReactNode }) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const { snap, error, busy } = useSync();
  const timers = useRef<Record<string, ReturnType<typeof setInterval>>>({});
  const seen = useRef<Record<string, Job["status"]>>({});

  const mine = useRef(new Map<string, string>()); // action key -> job id here

  // Restore history. A simulated run that was mid-flight when the page closed cannot resume,
  // so it is closed as interrupted; a live run goes back on watch, or back to its place on the waiting list.
  useEffect(() => {
    try {
      const s = localStorage.getItem(KEY);
      if (!s) return;
      const list: Job[] = JSON.parse(s);
      const fixed = list.map(j =>
        (j.status === "running" || j.status === "queued") && !(j.mode === "live" && (j.remoteId || j.key))
          ? { ...j, status: "failed" as const, finished: j.finished ?? Date.now(), log: [...j.log, "interrupted: the page was closed before this run finished"] }
          : j,
      );
      for (const j of fixed) {
        if (j.mode === "live" && j.remoteId && j.status === "running") sync.watchJob(j.remoteId);
        if (j.status === "queued" && j.key) mine.current.set(j.key, j.id);
      }
      for (const j of fixed) seen.current[j.id] = j.status;
      setJobs(fixed);
    } catch {}
  }, []);
  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(jobs.slice(0, 60))); } catch {}
  }, [jobs]);

  const patch = useCallback((id: string, f: (j: Job) => Job) => setJobs(js => js.map(j => (j.id === id ? f(j) : j))), []);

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

  // A live job waits on the sync list first. The answer to its sync carries the Mac's job number.
  const track = useCallback((id: string, key: string) => { mine.current.set(key, id); }, []);
  useEffect(() => sync.onAnswer(a => {
    const id = mine.current.get(a.key);
    if (!id) return;
    if (a.ok && a.value?.id) {
      const rid = a.value.id;
      sync.watchJob(rid);
      patch(id, j => ({ ...j, remoteId: rid, status: "running", log: [...j.log, `Started on the Mac as job ${rid}. Press Sync now to see how it goes, or Follow.`] }));
    } else patch(id, j => ({ ...j, status: "failed", finished: Date.now(), log: [...j.log, `ERROR ${a.error ?? "the Mac refused it"}`] }));
  }), [patch]);

  // Every sync brings the state of the jobs that still run.
  useEffect(() => {
    const seenJobs = snap?.jobs;
    if (!seenJobs) return;
    setJobs(js => js.map(j => {
      const s = j.remoteId && j.status === "running" ? seenJobs[j.remoteId] : undefined;
      if (!j.remoteId || !s) return j;
      const st: JobStatus = s.status === "done" ? "done" : s.status === "running" ? "running" : "failed";
      if (st !== "running") sync.unwatchJob(j.remoteId);
      const log = s.tail?.length ? s.tail : s.waiting ? [`waiting: ${s.waiting}`] : j.log;
      return { ...j, log: s.status === "cancelled" ? [...log, "Stopped by you."] : log, status: st, progress: st === "running" ? Math.min(0.95, j.progress + 0.05) : 1, finished: st === "running" ? undefined : Date.now() };
    }));
  }, [snap?.jobs]);

  const start = useCallback<Ctx["start"]>((action, label, params, demoLines, now) => {
    const id = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
    // Once the Mac has answered, a button never turns into a rehearsal because one call failed.
    const mode: Job["mode"] = sync.canRun() ? "live" : "demo";
    if (action === "promote.raw" && mode === "live" && !window.confirm(`Copy ${params.path} into the live library? The next index run will extract it. Nothing is overwritten.`)) return "";
    if (sync.live() && mode === "demo") toast.warning("Live triggers are off", { description: "Set HUB_PASS on the Vercel project to run jobs on the Mac. Running a rehearsal." });
    const job: Job = { id, action, label, params, mode, status: "queued", started: Date.now(), log: [], progress: 0 };
    if (mode === "demo") { setJobs(js => [job, ...js]); runDemo(id, demoLines, params); return id; }
    const key = sync.add("job", { action, params }, label);
    track(id, key);
    setJobs(js => [{ ...job, key, log: ["On the waiting list. It goes out with the next sync."] }, ...js]);
    if (now) sync.send([key]);
    return id;
  }, [runDemo, track]);

  const stop = useCallback(async (j: Job) => {
    if (j.key && !j.remoteId) { sync.drop(j.key); patch(j.id, x => ({ ...x, status: "failed", finished: Date.now(), log: ["Taken off the waiting list. It never ran."] })); return; }
    try { await sync.push("cancel", { id: j.remoteId }, `Stop: ${j.label}`); setTimeout(() => sync.send([]), 2500); } catch (e) { toast.error(e instanceof Error ? e.message : String(e)); }
  }, [patch]);

  // Toast once per status change: started, finished, failed.
  useEffect(() => {
    for (const j of jobs) {
      const prev = seen.current[j.id];
      if (prev === j.status) continue;
      seen.current[j.id] = j.status;
      const tag = j.mode === "live" ? "on the Mac" : "rehearsal";
      if (j.status === "queued" && j.key) toast(j.label, { id: j.id, duration: 12000, description: `Waits for the ${new Date(sync.next()).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })} sync.`, action: { label: "Send now", onClick: () => sync.send([j.key!]) } });
      else if (prev === undefined || prev === "queued" && j.status === "running") toast(`${j.label}`, { id: j.id, description: `Started (${tag})` });
      else if (j.status === "done") toast.success(j.label, { id: j.id, description: `Finished (${tag})` });
      else if (j.status === "failed") toast.error(j.label, { id: j.id, description: j.log.at(-1) ?? "Failed" });
    }
  }, [jobs]);

  const clear = useCallback(() => {
    Object.values(timers.current).forEach(clearInterval);
    setJobs(js => js.filter(j => j.mode === "live" && (j.status === "queued" || j.status === "running")));
  }, []);

  // The one status line. It says when the Mac was last read, because the site no longer asks all the time.
  const live = !!snap?.health.ok;
  const at = snap?.at ? new Date(snap.at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "";
  const mode = {
    live,
    canRun: live && snap?.health.writable !== false,
    label: error ? "Last sync failed" : live ? `${snap?.health.writable === false ? "Read only, synced" : "Synced"} ${at}` : busy || !snap ? "Checking" : "Rehearsal",
  };
  const bridge = { online: live, health: snap?.health };

  return <JobsCtx.Provider value={{ jobs, bridge, mode, start, stop, clear }}>{children}</JobsCtx.Provider>;
}

export function useJobs() {
  const c = useContext(JobsCtx);
  if (!c) throw new Error("useJobs outside JobsProvider");
  return c;
}
