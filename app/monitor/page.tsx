"use client";
import { useEffect, useState } from "react";
import { useBridge } from "@/components/useBridge";
import { useJobs } from "@/components/JobsProvider";
import { gb } from "@/lib/format";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { RadialGauge } from "@/components/hud/RadialGauge";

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
const LOGNAMES = ["gap", "sar", "statute", "remaining", "usaspending", "database", "large", "sam", "collector", "daily"];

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
  const sized = d.items.filter(it => it.expected);
  const other = d.items.filter(it => !it.expected);
  const active = d.items.filter(it => it.active).length;
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-8">
      <PageHeader
        index="05"
        section="Knowledge / Monitor"
        title="Downloads in"
        accent="flight"
        description={<>Long-running transfers and collector logs on the Mac. {bridge.online ? "Live, refreshing every 10 seconds." : "Demo mode: last known state."}</>}
        meta={[["Active", active], ["Transfers", d.items.length], ["Free on AI_DATA", `${d.free_gb} GB`]]}
      />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {sized.map((it, i) => {
          const pct = it.expected ? it.bytes / it.expected : 0;
          return (
            <Panel key={it.name} delay={i * 0.05} label={it.active ? "In flight" : "Queued"} status={it.active ? "live" : "idle"} bodyClassName="flex flex-col items-center gap-3 py-6">
              <RadialGauge size={168} value={pct} label={`${(pct * 100).toFixed(1)}%`} sub={`${gb(it.bytes)} / ${gb(it.expected ?? 0)}`} color={it.active ? "var(--brand)" : "var(--muted-foreground)"} />
              <div className="mono w-full truncate text-center text-xs text-text/85" title={it.name}>{it.name}</div>
            </Panel>
          );
        })}
        {other.map((it, i) => (
          <Panel key={it.name} delay={(sized.length + i) * 0.05} label="Streaming" status={it.active ? "live" : "idle"} bodyClassName="flex flex-col items-center gap-3 py-6">
            <RadialGauge size={168} value={null} label={gb(it.bytes)} sub="size unknown" color="var(--raw)" />
            <div className="mono w-full truncate text-center text-xs text-text/85" title={it.name}>{it.name.split("/").pop()}</div>
          </Panel>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-[340px_1fr]">
        <Panel label="Channels" code={`${LOGNAMES.length} LOGS`} flush>
          <div className="flex flex-col p-1.5">
            {LOGNAMES.map(n => (
              <button type="button" key={n} onClick={() => setLogName(n)}
                className={`rounded-[10px] px-3 py-2 text-left transition-colors ${logName === n ? "bg-brand/10 shadow-[inset_2px_0_0_var(--brand)]" : "hover:bg-muted/40"}`}>
                <div className="flex items-center gap-2">
                  <span className={`size-1.5 rounded-full ${d.logs[n] ? "bg-ok" : "bg-mute/50"}`} />
                  <span className="font-mono text-xs uppercase tracking-wider text-text">{n}</span>
                </div>
                <div className="mt-0.5 truncate pl-3.5 text-[11px] text-mute">{d.logs[n]?.last ?? "no log yet"}</div>
              </button>
            ))}
          </div>
        </Panel>
        <Panel label={`logs/${logName}`} code="TAIL -F" status={bridge.online ? "live" : "idle"} flush>
          <div className="h-[520px] overflow-auto whitespace-pre-wrap bg-zinc-950/80 p-4 font-mono text-[12px] leading-5 text-zinc-300">
            {tail.map((l, i) => (
              <div key={i} className={/FAIL|ERROR|403/.test(l) ? "text-red-400" : /OK|DONE|\+ /.test(l) ? "text-emerald-300/90" : undefined}>{l}</div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}
