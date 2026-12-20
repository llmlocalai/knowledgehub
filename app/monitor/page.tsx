"use client";
import { useEffect, useState } from "react";
import { useBridge } from "@/components/useBridge";
import { useJobs } from "@/components/JobsProvider";
import { gb } from "@/lib/format";

type DL = { items: { name: string; bytes: number; expected: number | null; modified: number; active: boolean }[]; logs: Record<string, { modified: number; last: string }>; free_gb: number };

// What the downloads looked like at the last snapshot, shown in demo mode.
const DEMO: DL = {
  free_gb: 901,
  items: [
    { name: "usaspending-db-subset_20261206.zip", bytes: 2.0e9, expected: 4.6e9, modified: 0, active: true },
    { name: "usaspending-db_20261206.zip", bytes: 0, expected: 156e9, modified: 0, active: false },
    { name: "04-Reference-Data/USAspending/Award-Data-Archive/Contracts/FY2017_097_Contracts_Full_20261206.zip.part", bytes: 0.31e9, expected: null, modified: 0, active: true },
    { name: "10-Congressional-Direction/Hearings/_large/CHRG-117hhrg48808.pdf.part", bytes: 0.08e9, expected: 0.37e9, modified: 0, active: true },
  ],
  logs: {
    gap: { modified: 0, last: "[18:36:19] --- crs-all-reports pass 2" },
    statute: { modified: 0, last: "--- cars-guides 18:12:28 (waiting on collector lock)" },
    remaining: { modified: 0, last: "SKIP[too_large] 15-F-1687_FY1990_SARS.pdf -> fetch_large" },
    usaspending: { modified: 0, last: "OK    FY2016_097_Contracts_Full_20261206.zip" },
    database: { modified: 0, last: "--- usaspending-db-subset_20261206.zip 18:17:21" },
    large: { modified: 0, last: "OK   CHRG-117hhrg48808.pdf" },
  },
};
const LOGNAMES = ["gap", "statute", "remaining", "usaspending", "database", "large", "sam", "collector", "daily"];

export default function Monitor() {
  const { bridge } = useJobs();
  const live = useBridge<DL>("downloads", 10000);
  const d = live.data ?? DEMO;
  const [logName, setLogName] = useState("gap");
  const [tail, setTail] = useState<string[]>([]);
  useEffect(() => {
    if (!bridge.online) { setTail([`demo mode: connect the bridge to tail logs/${logName}`]); return; }
    let alive = true;
    const load = async () => {
      try { const r = await (await fetch(`/api/bridge/logs/${logName}`, { cache: "no-store" })).json(); if (alive) setTail(r.tail ?? [r.error]); } catch {}
    };
    load(); const t = setInterval(load, 5000); return () => { alive = false; clearInterval(t); };
  }, [logName, bridge.online]);
  return (
    <div className="max-w-[1400px] flex flex-col gap-4">
      <div><h1 className="text-2xl font-semibold">Monitor</h1>
        <p className="text-sm text-mute">Long-running downloads and collector logs on the Mac. {bridge.online ? "Live, refreshes every 10 s." : "Demo mode: last known state."} AI_DATA free: {d.free_gb} GB.</p></div>
      <div className="card p-4">
        <h2 className="font-medium mb-3">Downloads in progress</h2>
        <div className="flex flex-col gap-3">
          {d.items.length === 0 && <div className="text-sm text-mute">Nothing being written right now.</div>}
          {d.items.map(it => {
            const pct = it.expected ? Math.min(100, (it.bytes / it.expected) * 100) : null;
            return (
              <div key={it.name}>
                <div className="flex items-center gap-2 text-sm">
                  <span className={`h-2 w-2 rounded-full ${it.active ? "bg-brand pulse" : "bg-mute"}`} />
                  <span className="mono text-xs truncate flex-1">{it.name}</span>
                  <span className="text-xs text-mute">{gb(it.bytes)}{it.expected ? ` / ${gb(it.expected)}` : ""}{pct != null ? `  ${pct.toFixed(1)}%` : ""}</span>
                </div>
                <div className="h-1.5 bg-panel2 rounded mt-1"><div className="h-1.5 rounded bg-brand" style={{ width: `${pct ?? (it.active ? 15 : 0)}%`, opacity: pct == null ? 0.4 : 1 }} /></div>
              </div>
            );
          })}
        </div>
      </div>
      <div className="grid lg:grid-cols-[340px_1fr] gap-4">
        <div className="card p-3 flex flex-col gap-1">
          {LOGNAMES.map(n => (
            <button key={n} onClick={() => setLogName(n)} className={`text-left rounded px-2 py-1.5 ${logName === n ? "bg-panel2" : ""}`}>
              <div className="text-sm mono">{n}</div>
              <div className="text-xs text-mute truncate">{d.logs[n]?.last ?? "no log yet"}</div>
            </button>
          ))}
        </div>
        <div className="card mono text-xs p-3 h-[520px] overflow-auto bg-zinc-950 text-zinc-200 whitespace-pre-wrap">{tail.join("\n")}</div>
      </div>
    </div>
  );
}
