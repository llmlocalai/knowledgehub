"use client";
import { Play, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { domainOf, SourceOrbit } from "@/components/hud/SourceOrbit";
import { useJobs } from "@/components/JobsProvider";
import { useBridge } from "@/components/useBridge";
import { SOURCES as SNAP, SNAPSHOT_AT, type Source } from "@/lib/data";
import { ago, num } from "@/lib/format";
import { STAGES } from "@/lib/pipeline";

const HC: Record<string, string> = { ok: "var(--ok)", degraded: "var(--warn)", barren: "var(--warn)", quiet: "var(--muted-foreground)", failing: "var(--bad)" };

export default function Sources() {
  const { start } = useJobs();
  const live = useBridge<{ sources: Source[] }>("sources", 60000);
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
    <div className="mx-auto flex max-w-[1400px] flex-col gap-8">
      <PageHeader
        index="03"
        section="Knowledge / Sources"
        title="Every public source,"
        accent="on one orbit"
        description={<>The collector registry in <span className="mono text-text">_collector/sources.json</span>. Run any source now; it waits its turn on the collector lock. {live.data ? "Live from the Mac." : `Snapshot ${SNAPSHOT_AT.slice(0, 16).replace("T", " ")}.`}</>}
        meta={[["Sources", SOURCES.length], ["Raw-first", SOURCES.filter(s => s.raw).length], ["Healthy", healthy], ["Files held", num(files)]]}
      />
      <div className="grid gap-6 xl:grid-cols-[560px_1fr]">
        <Panel label="Collector orbit" code="84 NODES" status="live">
          <SourceOrbit sources={SOURCES} active={domain} onDomain={setDomain} />
        </Panel>
        <Panel label="Registry" code={`${rows.length} SHOWN`} flush
          actions={
            <>
              {domain && <button type="button" onClick={() => setDomain(undefined)} className="chip text-brand">domain {domain.slice(0, 2)} ×</button>}
              {["all", "raw", "live"].map(z => (
                <button type="button" key={z} onClick={() => setZone(z)} className={`chip ${zone === z ? "border-brand text-brand" : ""}`}>{z}</button>
              ))}
            </>
          }>
          <div className="border-b border-line/70 p-3">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-mute" />
              <input placeholder="filter: ndaa, crs, ussgl, sar ..." value={q} onChange={e => setQ(e.target.value)} className="field w-full pl-9" />
            </div>
          </div>
          <div className="max-h-[620px] overflow-auto">
            <table className="w-full text-sm">
              <thead className="sticky top-0 z-10 bg-card/95 backdrop-blur">
                <tr className="border-b border-line/70 text-left">
                  {["Source", "Lands in", "Cadence", "Health", "Files", "Last run", ""].map(h => <th key={h} className="hud-label px-3 py-2.5 font-normal">{h}</th>)}
                </tr>
              </thead>
              <tbody>
                {rows.map(s => {
                  const h = s.manual ? "manual" : s.health ?? "not run";
                  return (
                    <tr key={s.id} className="group border-b border-line/40 transition-colors hover:bg-brand/[0.04]">
                      <td className="max-w-[260px] px-3 py-2.5"><div className="mono truncate text-xs text-text">{s.id}</div><div className="truncate text-xs text-mute">{s.title}</div></td>
                      <td className="max-w-[230px] px-3 py-2.5 text-xs"><span className={`block truncate ${s.raw ? "text-raw" : "text-text/80"}`} title={s.dest}>{s.dest.replace(/^_raw\//, "raw / ")}</span></td>
                      <td className="px-3 py-2.5 font-mono text-[11px] uppercase text-mute">{s.cadence}</td>
                      <td className="px-3 py-2.5">
                        <span className="inline-flex items-center gap-1.5 font-mono text-[11px] uppercase" style={{ color: s.manual ? "var(--raw)" : HC[s.health ?? ""] ?? "var(--muted-foreground)" }}>
                          <span className="size-1.5 rounded-full bg-current" />{h}
                        </span>
                      </td>
                      <td className="px-3 py-2.5 font-mono text-xs tabular-nums">{s.total_files != null ? num(s.total_files) : "·"}</td>
                      <td className="px-3 py-2.5 font-mono text-[11px] text-mute">{ago(s.last_run)}</td>
                      <td className="px-3 py-2.5 text-right">
                        {!s.manual && (
                          <button type="button" className="btn opacity-70 group-hover:opacity-100" onClick={() => start("collect.source", `Collect ${s.id}`, { source: s.id }, demo)}>
                            <Play size={11} />Run
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>
    </div>
  );
}
