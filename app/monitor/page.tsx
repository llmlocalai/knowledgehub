"use client";
import { Play } from "lucide-react";
import { useEffect, useState } from "react";
import { useBridge } from "@/components/useBridge";
import { useJobs } from "@/components/JobsProvider";
import { useSync } from "@/components/useSync";
import { gb } from "@/lib/format";
import { SPECIAL_ACTIONS } from "@/lib/pipeline";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { RadialGauge } from "@/components/hud/RadialGauge";

type DL = { items: { name: string; bytes: number; expected: number | null; modified: number; active: boolean }[]; logs: Record<string, { modified: number; last: string; active?: boolean }>; free_gb: number };

// The transfers as they stood on December 19, shown while the Mac is not connected.
const DEMO: DL = {
  free_gb: 901,
  items: [
    { name: "usaspending-db-subset_20261206.zip", bytes: 13.5e9, expected: 89.8e9, modified: 0, active: true },
    { name: "usaspending-db_20261206.zip", bytes: 0, expected: 189.6e9, modified: 0, active: false },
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

export default function Monitor() {
  const { bridge, mode, start } = useJobs();
  const { snap } = useSync();
  const live = useBridge<DL>("downloads");
  const real = !!live.data; // otherwise the December 19 figures, and the page says so
  const d = live.data ?? DEMO;
  const [logName, setLogName] = useState("collector");
  const [tail, setTail] = useState<string[]>([]);
  // biome-ignore lint/correctness/useExhaustiveDependencies: a new sync is the signal to read the log again
  useEffect(() => {
    if (!bridge.online) { setTail([`The Mac is not connected, so logs/${logName} cannot be read.`]); return; }
    let alive = true;
    const load = async () => {
      try { const r = await (await fetch(`/api/bridge/logs/${logName}`, { cache: "no-store" })).json(); if (alive) setTail(r.tail ?? [r.error]); } catch {}
    };
    load(); // once when you pick a log, and again after each sync
    return () => { alive = false; };
  }, [logName, bridge.online, snap?.at]);
  const sized = d.items.filter(it => it.expected);
  const other = d.items.filter(it => !it.expected);
  const names = Object.keys(d.logs), running = names.filter(n => real && d.logs[n].active);
  const active = d.items.filter(it => it.active).length + running.length;
  return (
    <div className="page">
      <PageHeader section="System / Downloads" title="What the Mac is" accent="downloading"
        description={real ? "Long transfers and download logs, as of the last sync." : `${bridge.online ? "Waiting for the Mac to answer." : "The Mac is not connected."} These are the transfers as they stood on December 19.`}
        meta={[["Active", real ? active : "not known"], ["Files part way", d.items.length], ["Free on AI_DATA", `${d.free_gb} GB`]]} />
      <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-4">
        {[...sized, ...other].map(it => (
          <Panel key={it.name} label={!real ? "On December 19" : it.active ? "Downloading" : "Waiting"} status={real && it.active ? "live" : "idle"} bodyClassName="flex flex-col items-center gap-3">
            <RadialGauge value={it.expected ? it.bytes / it.expected : null} label={it.expected ? `${((it.bytes / it.expected) * 100).toFixed(1)}%` : gb(it.bytes)} sub={it.expected ? `${gb(it.bytes)} of ${gb(it.expected)}` : "size not known"} />
            <div className="mono w-full break-all text-center text-xs" title={it.name}>{it.name.split("/").pop()}</div>
          </Panel>
        ))}
        {running.map(n => (
          <Panel key={n} label="Running" status="live"><b className="block break-words">{n}</b><p className="mt-1 break-words text-sm">{d.logs[n].last}</p></Panel>
        ))}
        {d.items.length + running.length === 0 && <p>No download is running.</p>}
      </div>
      <Panel label="Start a download" flush>
        <div className="overflow-x-auto"><table className="tb min-w-[560px]"><tbody>
          {SPECIAL_ACTIONS.map(a => (
            <tr key={a.action}><td className="font-semibold">{a.label}</td><td>{a.what}</td>
              <td className="!text-right"><button type="button" className="btn" onClick={() => start(a.action, a.label, {}, a.demo)}><Play size={13} />{mode.canRun ? "Start" : "Rehearse"}</button></td></tr>
          ))}
        </tbody></table></div>
      </Panel>
      <div className="grid items-start gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
        <Panel label="Logs" flush>
          {names.map(n => (
            <button type="button" key={n} onClick={() => setLogName(n)} aria-pressed={logName === n} className={`block w-full border-b border-line px-4 py-2.5 text-left last:border-0 ${logName === n ? "sel" : "hover:bg-ink"}`}>
              <span className="block text-sm font-semibold">{n}{running.includes(n) ? ", running" : ""}</span>
              <span className="block truncate text-xs text-mute">{d.logs[n]?.last ?? "No log yet"}</span>
            </button>
          ))}
        </Panel>
        <Panel label={`logs/${logName}`} status={bridge.online ? "live" : "idle"} flush>
          <div className="console max-h-[560px] min-h-[200px] overflow-auto whitespace-pre-wrap break-words p-4">
            {tail.map((l, i) => <div key={i} className={/FAIL|ERROR|403/.test(l) ? "text-bad" : /OK|DONE|\+ /.test(l) ? "text-ok" : undefined}>{l}</div>)}
          </div>
        </Panel>
      </div>
    </div>
  );
}
