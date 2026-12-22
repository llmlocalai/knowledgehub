"use client";
import { Play } from "lucide-react";
import { useMemo, useState } from "react";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { domainOf, healthColor, healthName, SourceMap } from "@/components/hud/SourceMap";
import { useJobs } from "@/components/JobsProvider";
import { useBridge } from "@/components/useBridge";
import { SOURCES as SNAP, SNAPSHOT_AT, type Source } from "@/lib/data";
import { ago, num } from "@/lib/format";
import { STAGES } from "@/lib/pipeline";

export default function Sources() {
  const { start, mode } = useJobs();
  const live = useBridge<{ sources: Source[] }>("sources");
  const SOURCES = live.data?.sources ?? SNAP;
  const [q, setQ] = useState("");
  const [zone, setZone] = useState("all");
  const [domain, setDomain] = useState<string>();
  const demo = STAGES.find(s => s.id === "collect")!.demo;
  const rows = useMemo(
    () =>
      SOURCES.filter(
        s =>
          (zone === "all" || (zone === "raw" ? s.raw : !s.raw)) &&
          (!domain || domainOf(s) === domain) &&
          (q === "" || `${s.id} ${s.title} ${s.dest}`.toLowerCase().includes(q.toLowerCase())),
      ),
    [q, zone, domain, SOURCES],
  );
  const healthy = SOURCES.filter(s => s.health === "ok").length;
  const files = SOURCES.reduce((a, s) => a + (s.total_files ?? 0), 0);
  return (
    <div className="page">
      <PageHeader section="Library / Sources" title="Every public source" accent="the Mac collects"
        description={`Run any source now. It waits its turn, because one collector runs at a time. ${live.data ? "As of the last sync." : `Counts are from ${SNAPSHOT_AT.slice(0, 10)}.`}`}
        meta={[["Sources", SOURCES.length], ["Into the raw store", SOURCES.filter(s => s.raw).length], ["Healthy", healthy], ["Files held", num(files)]]} />
      <div className="grid items-start gap-6 2xl:grid-cols-[460px_minmax(0,1fr)]">
        <Panel label="By domain" code="Pick one to filter the list">
          <SourceMap sources={SOURCES} active={domain} onDomain={setDomain} />
        </Panel>
        <Panel label="All sources" code={`${rows.length} shown`} flush
          actions={["all", "raw", "live"].map(z => <button type="button" key={z} onClick={() => setZone(z)} aria-pressed={zone === z} className="btn">{z === "all" ? "All" : z === "raw" ? "Raw store" : "Live library"}</button>)}>
          <div className="border-b border-line p-3">
            <input placeholder="Filter by name: ndaa, crs, ussgl, sar" aria-label="Filter sources" value={q} onChange={e => setQ(e.target.value)} className="field w-full" />
          </div>
          <div className="max-h-[760px] overflow-auto">
            <table className="tb min-w-[820px]">
              <thead className="sticky top-0 z-10 bg-panel2"><tr>{["Source", "Goes to", "Runs", "Health", "Files", "Last run", ""].map(h => <th key={h}>{h}</th>)}</tr></thead>
              <tbody>
                {rows.map(s => (
                  <tr key={s.id}>
                    <td className="max-w-[300px]"><div className="font-semibold">{s.title}</div><div className="mono text-xs text-mute">{s.id}</div></td>
                    <td className="max-w-[240px] break-words">{s.dest.replace(/^_raw\//, "Raw: ")}</td>
                    <td>{s.cadence}</td>
                    <td className="whitespace-nowrap font-semibold" style={{ color: healthColor(s) }}>{healthName(s)}</td>
                    <td>{s.total_files != null ? num(s.total_files) : ""}</td>
                    <td suppressHydrationWarning className="whitespace-nowrap">{ago(s.last_run)}</td>
                    <td className="!text-right">{!s.manual && <button type="button" className="btn" onClick={() => start("collect.source", `Collect ${s.id}`, { source: s.id }, demo)}><Play size={13} />{mode.canRun ? "Run" : "Rehearse"}</button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {rows.length === 0 && <p className="p-4 text-sm">No source matches this filter.</p>}
          </div>
        </Panel>
      </div>
    </div>
  );
}
