"use client";
import { useMemo, useState } from "react";
import { Play } from "lucide-react";
import { SOURCES as SNAP, SNAPSHOT_AT, type Source } from "@/lib/data";
import { useBridge } from "@/components/useBridge";
import { STAGES } from "@/lib/pipeline";
import { ago, num } from "@/lib/format";
import { useJobs } from "@/components/JobsProvider";

const HC: Record<string, string> = { ok: "text-ok", degraded: "text-warn", quiet: "text-mute", failing: "text-bad" };

export default function Sources() {
  const { start } = useJobs();
  const live = useBridge<{ sources: Source[] }>("sources", 60000);
  const SOURCES = live.data?.sources ?? SNAP;
  const [q, setQ] = useState(""); const [zone, setZone] = useState("all");
  const demo = STAGES.find(s => s.id === "collect")!.demo;
  const rows = useMemo(() => SOURCES.filter(s =>
    (zone === "all" || (zone === "raw" ? s.raw : !s.raw)) &&
    (q === "" || `${s.id} ${s.title} ${s.dest}`.toLowerCase().includes(q.toLowerCase()))), [q, zone, SOURCES]);
  return (
    <div className="max-w-[1400px] flex flex-col gap-4">
      <div>
        <h1 className="text-2xl font-semibold">Sources</h1>
        <p className="text-sm text-mute">The collector registry (_collector/sources.json): {SOURCES.length} sources, {SOURCES.filter(s => s.raw).length} landing in the raw store. Run any one now; it waits its turn on the collector lock. {live.data ? "Live from the Mac." : `Snapshot of ${SNAPSHOT_AT.slice(0, 16).replace("T", " ")}.`}</p>
      </div>
      <div className="flex gap-2">
        <input placeholder="filter: ndaa, crs, ussgl, sar ..." value={q} onChange={e => setQ(e.target.value)} className="bg-panel2 border border-line rounded-md px-3 py-1.5 text-sm w-80" />
        {["all", "raw", "live"].map(z => <button key={z} onClick={() => setZone(z)} className={`btn ${zone === z ? "border-accent" : ""}`}>{z}</button>)}
      </div>
      <div className="card overflow-auto">
        <table className="w-full text-sm">
          <thead className="text-xs text-mute text-left"><tr className="border-b border-line">
            {["Source", "Lands in", "Method", "Cadence", "Health", "Files", "Last run", ""].map(h => <th key={h} className="px-3 py-2 font-normal">{h}</th>)}</tr></thead>
          <tbody>
            {rows.map(s => (
              <tr key={s.id} className="border-b border-line/60 hover:bg-panel2/50">
                <td className="px-3 py-2"><div className="mono text-xs">{s.id}</div><div className="text-xs text-mute max-w-md truncate">{s.title}</div></td>
                <td className="px-3 py-2 text-xs"><span className={s.raw ? "text-raw" : ""}>{s.dest}</span></td>
                <td className="px-3 py-2 text-xs mono">{s.method}</td>
                <td className="px-3 py-2 text-xs">{s.cadence}</td>
                <td className={`px-3 py-2 text-xs ${HC[s.health ?? ""] ?? "text-mute"}`}>{s.manual ? "manual" : s.health ?? "not run"}</td>
                <td className="px-3 py-2 text-xs">{s.total_files != null ? num(s.total_files) : ""}</td>
                <td className="px-3 py-2 text-xs text-mute">{ago(s.last_run)}</td>
                <td className="px-3 py-2">{!s.manual && <button className="btn" onClick={() => start("collect.source", `Collect ${s.id}`, { source: s.id }, demo)}><Play size={12} />Run</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
