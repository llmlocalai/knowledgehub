"use client";
import { ArrowUpRight } from "lucide-react";
import { RAW as SNAP, SNAPSHOT_AT, rawByDomain, sum, type Inv } from "@/lib/data";
import { useBridge } from "@/components/useBridge";
import { STAGES } from "@/lib/pipeline";
import { gb, num } from "@/lib/format";
import { useJobs } from "@/components/JobsProvider";

export default function Raw() {
  const { start } = useJobs();
  const live = useBridge<{ raw: Inv[]; at: string }>("inventory", 300000);
  const RAW = live.data?.raw ?? SNAP;
  const total = sum(RAW);
  const promote = STAGES.find(s => s.id === "promote")!;
  return (
    <div className="max-w-[1400px] flex flex-col gap-4">
      <div>
        <h1 className="text-2xl font-semibold">Raw store</h1>
        <p className="text-sm text-mute">{num(total.files)} original files, {gb(total.bytes)}. Filed by source with provenance; kb_sync skips this tree. Promote copies a folder into its live domain, which is what starts extraction. {live.data ? `Live count at ${live.data.at.slice(11, 16)}.` : `Snapshot of ${SNAPSHOT_AT.slice(0, 16).replace("T", " ")}.`}</p>
      </div>
      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-3">
        {rawByDomain(RAW).map(d => (
          <div key={d.path} className="card p-4">
            <div className="flex items-baseline justify-between"><div className="font-medium text-raw">{d.path}</div><div className="text-xs text-mute">{num(d.files)} files / {gb(d.bytes)}</div></div>
            <div className="mt-2 flex flex-col gap-1">
              {RAW.filter(r => r.path.startsWith(d.path + "/")).sort((a, b) => b.bytes - a.bytes).slice(0, 12).map(r => (
                <div key={r.path} className="flex items-center gap-2 text-xs">
                  <span className="mono truncate flex-1">{r.path.slice(d.path.length + 1)}</span>
                  <span className="text-mute">{num(r.files)} / {gb(r.bytes)}</span>
                  <button title="Promote to live (starts extraction on next kb_sync)" className="text-mute hover:text-accent"
                    onClick={() => start("promote.raw", `Promote ${r.path}`, { path: r.path }, promote.demo)}><ArrowUpRight size={14} /></button>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
