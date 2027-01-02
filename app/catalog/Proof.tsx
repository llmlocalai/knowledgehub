"use client";
import { useEffect, useState } from "react";
import { Panel, Stat } from "@/components/hud/Panel";
import { useBridge } from "@/components/useBridge";
import { num } from "@/lib/format";

type Row = { path: string; label: string; verdict: string; why: string; faults: string[]; name: string; kind: string; fy: number | null; day: string | null };
export type Proof = {
  n: { papers: number; proven: number; wrong: number; unread: number; plain: number; hold: number; raw_wrong: number; raw_mislead: number; live_wrong: number; renamed: number; nolaw: number; laws: number; at: number };
  kinds: { k: string; n: number; proven: number; wrong: number; unread: number }[]; hold: Row[]; wrong: Row[]; renamed: { old: string; new: string; why: string; at: number }[];
};
const file = (p: string) => p.split("/").pop() ?? p;

// What each paper is, read from the paper itself, and whether its name tells the truth. One rule: a name that is not proven is never used as proof.
export function ProofView() {
  const live = useBridge<Proof>("identity").data, [snap, setSnap] = useState<Proof | null>(null);
  useEffect(() => { import("@/lib/identity.json").then(m => setSnap(m.default as unknown as Proof)); }, []);
  const V = live?.n ? live : snap;
  if (!V) return <Panel><p>The list is being read.</p></Panel>;
  const n = V.n, held = [...V.hold, ...V.wrong.filter(w => !V.hold.some(h => h.path === w.path))];
  return (
    <>
      <Panel label="Is each paper what its name says" code="Read from the first pages, by plain code" status={n.raw_wrong || n.hold ? "warn" : "ok"}>
        <div className="grid grid-cols-2 gap-5 sm:grid-cols-3 lg:grid-cols-6">
          <Stat label="Papers read" value={num(n.papers)} /><Stat label="Name proven" value={num(n.proven)} tone="var(--ok)" /><Stat label="Not proven yet" value={num(n.unread)} tone="var(--warn)" />
          <Stat label="Wrong name or shelf" value={num(n.wrong)} tone="var(--bad)" /><Stat label="On hold at the door" value={num(n.hold)} /><Stat label="Given their right name" value={num(n.renamed)} />
        </div>
        <p className="mt-4 max-w-[75ch]">The number, the year, the version and the day in a name must be printed in the paper. A bill or a committee report is never law: its line says so, and it names the law. A paper that is not what its name says does not enter the library.</p>
      </Panel>
      <Panel label="Wrong, and why" code={held.length ? `${num(held.length)} shown` : "None"} flush>
        {held.length === 0 ? <p className="p-4">No paper carries a wrong name.</p> : (
          <div className="overflow-x-auto"><table className="tb sm:min-w-[760px]"><thead><tr><th>Paper</th><th>What it is</th><th className="hidden sm:table-cell">Why</th></tr></thead>
            <tbody>{held.map(r => <tr key={r.path}><td className="max-w-[360px]"><div className="break-all font-semibold" title={r.path} data-en>{file(r.path)}</div></td><td data-en>{r.label}</td><td className="hidden sm:table-cell" data-en>{r.why}</td></tr>)}</tbody></table></div>
        )}
      </Panel>
      {V.renamed.length > 0 && (
        <Panel label="Right names given" code="The old name still finds the paper" flush>
          <div className="overflow-x-auto"><table className="tb sm:min-w-[760px]"><thead><tr><th>Was called</th><th>Is called now</th></tr></thead>
            <tbody>{V.renamed.map(r => <tr key={r.new}><td className="max-w-[420px] break-all" title={r.old} data-en>{file(r.old)}</td><td className="max-w-[420px] break-all font-semibold" title={r.new} data-en>{file(r.new)}</td></tr>)}</tbody></table></div>
        </Panel>
      )}
      <Panel label="By kind of paper" flush>
        <div className="overflow-x-auto"><table className="tb"><thead><tr><th>Kind</th><th>Papers</th><th>Name proven</th><th className="hidden sm:table-cell">Not proven yet</th><th className="hidden sm:table-cell">Wrong name or shelf</th></tr></thead>
          <tbody>{V.kinds.map(k => <tr key={k.k}><td className="font-semibold first-letter:uppercase">{k.k}</td><td data-en>{num(k.n)}</td><td data-en>{num(k.proven)}</td><td className="hidden sm:table-cell" data-en>{num(k.unread)}</td><td className="hidden sm:table-cell" data-en>{num(k.wrong)}</td></tr>)}</tbody></table></div>
      </Panel>
    </>
  );
}
