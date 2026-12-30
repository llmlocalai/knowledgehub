// One grouped pull and push for the whole site. The header, every page and the building read the same copy.
// It talks to the Mac when a page first opens, then once an hour, or when someone presses Sync now.
// Actions wait in a list and go out together with the next sync. Tabs share the copy and the list.
export const HOUR = 3_600_000;
const SNAP = "kh.snap.v1", LIST = "kh.outbox.v1", LOCK = "kh-sync";
const WANT = ["flows", "runs", "scores", "lab", "models", "sources", "inventory", "downloads", "signs", "trace", "ref", "facts", "setup", "lang", "guide", "desk"], LIGHT = ["flows"];

export type Action = { key: string; kind: "job" | "cancel" | "flow" | "signal" | "playbook" | "autopilot" | "coach" | "rate" | "paper" | "ref" | "fact" | "owner"; body: Record<string, unknown>; label: string; at: number };
export type Answer = { key: string; ok: boolean; error?: string; value?: { id?: string; cmd?: string; status?: string; cancelled?: boolean; paper?: unknown; ref?: unknown } };
export type JobView = { status: string; tail?: string[]; waiting?: string };
export type Health = { ok: boolean; mode?: string; writable?: boolean; login?: boolean; flows?: boolean; sync?: boolean; host?: string; detail?: string; running?: string[]; waiting?: number };
export type Snap = { at: number; health: Health; flow?: unknown; jobs?: Record<string, JobView>; [part: string]: unknown };
type State = { snap: Snap | null; list: Action[]; busy: boolean; error: string; follow: number };

const read = <T,>(k: string, d: T): T => { try { return JSON.parse(localStorage.getItem(k) ?? "") as T; } catch { return d; } };
const write = (k: string, v: unknown) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };

// Chinese: sentences that have none yet go out with each sync, and what the Mac has translated comes back.
type Tr = { zh: boolean; start(): void; set(l: string): void; t(s: string): string; waiting(): string[]; learn(d: Record<string, string>, mine?: boolean): void; drop(k: string[]): void; size(): { site: number; mac: number } };
declare global { interface Window { KH_TR?: Tr } }
let trTimer: ReturnType<typeof setTimeout> | undefined, trTries = 0;
function chinese(z?: { done?: Record<string, string>; failed?: string[]; left?: number }) {
  if (!z || !window.KH_TR) return;
  window.KH_TR.learn(z.done ?? {});
  window.KH_TR.drop(z.failed ?? []);
  clearTimeout(trTimer);
  if (z.left && trTries < 6) { trTries++; trTimer = setTimeout(() => { if (document.visibilityState === "visible") go([], true); }, 25_000); } // the Mac is translating: ask again, six times at most
}

const EMPTY: State = { snap: null, list: [], busy: false, error: "", follow: 0 };
let state = EMPTY, started = false, failedAt = 0, running: Promise<Answer[]> | null = null;
const subs = new Set<() => void>(), answers = new Set<(a: Answer, x?: Action) => void>();
const watch = { jobs: new Set<string>(), flow: null as null | { id: string; since: number } };
const set = (p: Partial<State>) => { state = { ...state, ...p }; for (const f of subs) f(); };

async function call(actions: Action[], want: string[]): Promise<Snap & { results?: Answer[] }> {
  const r = await fetch("/api/bridge/sync", {
    method: "POST", headers: { "Content-Type": "application/json" }, cache: "no-store",
    body: JSON.stringify({ actions: actions.map(({ key, kind, body }) => ({ key, kind, body })), want, jobs: [...watch.jobs].slice(-20), flow: watch.flow, zh: window.KH_TR?.zh ? window.KH_TR.waiting().slice(-200) : undefined }),
  });
  const d = await r.json().catch(() => ({ error: `the site answered ${r.status}` }));
  if (r.status === 401 && d.signin) { window.location.assign(`/login?next=${encodeURIComponent(window.location.pathname + window.location.search)}`); throw new Error("sign in first"); }
  if (!r.ok) throw new Error(d.error ?? `the site answered ${r.status}`);
  return d;
}

async function run(only: string[] | null, light: boolean, want = LIGHT): Promise<Answer[]> {
  set({ busy: true });
  const out: Answer[] = [];
  try {
    await navigator.locks.request(LOCK, async () => {
      const all = read<Action[]>(LIST, []), send = (only ? all.filter(a => only.includes(a.key)) : all).slice(0, 20);
      const d = await call(send, light ? want : WANT);
      const { results = [], zh, ...rest } = d;
      const old = read<Snap | null>(SNAP, null);
      // A part the Mac could not read keeps its last value. A light call refreshes missions and jobs only and does not move the hourly clock.
      const snap: Snap = { ...old, ...rest, at: light && old ? old.at : Date.now() };
      write(SNAP, snap);
      const gone = new Set(results.map(x => x.key));
      write(LIST, read<Action[]>(LIST, []).filter(a => !gone.has(a.key)));
      failedAt = 0;
      window.KH_TR?.learn((rest.lang as { mine?: Record<string, string> } | undefined)?.mine ?? {}, true);
      chinese(zh as never);
      set({ snap, list: read(LIST, []), error: "" });
      for (const x of results) { out.push(x); for (const f of answers) f(x, send.find(a => a.key === x.key)); }
    });
  } catch (e) {
    failedAt = Date.now();
    set({ error: e instanceof Error ? e.message : String(e), list: read(LIST, []) });
  } finally {
    set({ busy: false });
  }
  return out;
}

// One at a time in this tab. A second caller waits, then runs its own.
const go = (only: string[] | null = null, light = false, want?: string[]) => {
  const p = (running ?? Promise.resolve([])).then(() => run(only, light, want));
  running = p;
  return p;
};

// The next automatic sync: an hour after the last one, or an hour after the oldest waiting action, whichever is first.
const next = () => Math.max(Math.min(state.snap?.at ?? 0, ...state.list.map(a => a.at)), failedAt) + HOUR;
const live = () => !!state.snap?.health.ok;
const due = () => {
  return Date.now() >= next() && (document.visibilityState === "visible" || state.list.length > 0);
};

let followTimer: ReturnType<typeof setInterval> | undefined;
const busyOnMac = () => {
  const flows = (state.snap?.flows ?? []) as { status: string }[];
  return flows.some(f => f.status === "running") || (state.snap?.health.running?.length ?? 0) > 0;
};

export const sync = {
  get: () => state,
  empty: () => EMPTY,
  live,
  busyOnMac,
  canRun: () => live() && state.snap?.health.writable !== false,
  next,
  sub(f: () => void) { subs.add(f); return () => { subs.delete(f); }; },
  onAnswer(f: (a: Answer, x?: Action) => void) { answers.add(f); return () => { answers.delete(f); }; },
  start() {
    if (started) return;
    started = true;
    set({ snap: read(SNAP, null), list: read(LIST, []) });
    const check = () => { if (!state.busy && due()) go(); };
    check();
    setInterval(check, 30_000); // looks at the clock only; it calls the Mac when an hour has passed
    document.addEventListener("visibilitychange", check);
    window.addEventListener("storage", e => { if (e.key === SNAP || e.key === LIST) set({ snap: read(SNAP, null), list: read(LIST, []) }); });
  },
  now: () => { trTries = 0; return go(); },
  // Put an action on the waiting list. It goes out with the next sync.
  add(kind: Action["kind"], body: Action["body"], label: string) {
    const key = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
    write(LIST, [...read<Action[]>(LIST, []), { key, kind, body, label, at: Date.now() }]);
    set({ list: read(LIST, []) });
    return key;
  },
  drop(key: string) { write(LIST, read<Action[]>(LIST, []).filter(a => a.key !== key)); set({ list: read(LIST, []) }); },
  // Send one action at once and pull in the same call.
  async push(kind: Action["kind"], body: Action["body"], label = "") {
    const key = this.add(kind, body, label);
    const a = (await go([key], kind === "ref" || kind === "owner", kind === "owner" ? ["flows", "desk"] : LIGHT)).find(x => x.key === key);
    // The answer was lost, so the action may have reached the Mac. It stays on the list: its key keeps it from running twice.
    if (!a) throw new Error(`The Mac did not answer (${state.error || "no reply"}). This stays on the waiting list and goes out with the next sync.`);
    if (!a.ok) throw new Error(a.error ?? "the Mac refused it");
    return a.value ?? {};
  },
  // Send some waiting actions now and leave the rest.
  send: (keys: string[]) => go(keys),
  watchJob: (id: string) => { watch.jobs.add(id); },
  unwatchJob: (id: string) => { watch.jobs.delete(id); },
  watchFlow: (f: typeof watch.flow) => { watch.flow = f; },
  // Keep one part that came with an answer, so a reload still shows it.
  keep(part: string, v: unknown) { if (!state.snap) return; const snap = { ...state.snap, [part]: v }; write(SNAP, snap); set({ snap }); },
  // Look every 15 seconds for ten minutes at most, only while the page is in view and something runs.
  follow(on: boolean) {
    clearInterval(followTimer);
    set({ follow: on ? Date.now() + 600_000 : 0 });
    if (!on) return;
    const look = async () => {
      if (Date.now() > state.follow) return sync.follow(false);
      if (document.visibilityState !== "visible" || state.busy) return;
      await go([], true);
      if (!state.error && !busyOnMac()) { sync.follow(false); go([]); }
    };
    look();
    followTimer = setInterval(look, 15_000);
  },
};

declare global { interface Window { khSync?: typeof sync } }
if (typeof window !== "undefined") window.khSync = sync; // the building in the frame reads the same one
