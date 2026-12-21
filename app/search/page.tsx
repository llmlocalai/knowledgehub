"use client";
import { useEffect, useState } from "react";
import { Search as SearchIcon } from "lucide-react";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { useJobs } from "@/components/JobsProvider";

type Passage = { text: string; source: string; chunk?: number; relevance?: number | null; source_authority?: string };
type Claim = { claim: string; source: string; standing?: string; domain?: string; source_passage?: string };
type Result = { results?: Passage[]; claims?: Claim[]; error?: string; note?: string };

const SAMPLE: Result = {
  note: "These are samples, not search results.",
  results: [
    { source: "01-Regulations/FMR-DoD-7000.14-R/FMR-Vol03_Budget-Execution-Availability-Use-of-Budgetary-Resources.pdf", chunk: 412, relevance: 0.81, source_authority: "tier 1: DoD FMR",
      text: "[Volume 3, Chapter 10 > Expired accounts] Expired appropriations remain available for 5 fiscal years to record, adjust and liquidate obligations properly chargeable to the account ... New obligations may not be incurred ..." },
    { source: "09-Statute-and-Enactment/US-Code/USCODE-title31-subtitleII-chap15.pdf", chunk: 88, relevance: 0.77, source_authority: "tier 1: statute",
      text: "[31 U.S.C. 1553] After the end of the period of availability for obligation of a fixed appropriation account and before the closing of that account ... the account balance remains available for recording, adjusting, and liquidating obligations ..." },
    { source: "08-CRS-Congressional-Research-Service/Defense-Budget/CRS-R45237_Expired-and-Canceled-Funds.pdf", chunk: 6, relevance: 0.69, source_authority: "tier 3: CRS",
      text: "Agencies may use expired funds to make adjustments to existing obligations, such as within-scope contract changes, but not to fund new requirements ..." },
  ],
};

export default function Search() {
  const { bridge, mode: status } = useJobs();
  const live = status.canRun;
  const [q, setQ] = useState("When can expired appropriations be used to adjust an obligation?");
  const [mode, setMode] = useState<"kb" | "claims">("kb");
  const [coll, setColl] = useState("DOD-FM");
  const [res, setRes] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [ms, setMs] = useState<number>();
  const run = async () => {
    setBusy(true); setRes(null); const t = Date.now();
    if (!live) { await new Promise(r => setTimeout(r, 700)); setRes(bridge.online ? { ...SAMPLE, note: "The Mac is connected, but this site has no password set, so the index stays closed. These are samples." } : SAMPLE); setMs(Date.now() - t); setBusy(false); return; }
    try {
      const r = await fetch("/api/bridge/search", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ query: q, mode, collection: coll }) });
      setRes(await r.json());
    } catch (e) { setRes({ error: String(e) }); }
    setMs(Date.now() - t); setBusy(false);
  };
  // Arriving from the command palette with ?q=... runs that query once.
  const [fromUrl, setFromUrl] = useState<string>();
  useEffect(() => { const u = new URLSearchParams(window.location.search).get("q"); if (u) { setQ(u); setFromUrl(u); } }, []);
  // biome-ignore lint/correctness/useExhaustiveDependencies: run once when the ?q= value lands in the box
  useEffect(() => { if (fromUrl && q === fromUrl) { setFromUrl(undefined); run(); } }, [fromUrl, q]);
  const hits = (res?.results?.length ?? 0) + (res?.claims?.length ?? 0);
  return (
    <div className="page">
      <PageHeader section="Library / Search" title="Ask the library," accent="get the source"
        description="The same search the agents use. Every result shows the file it came from and how far to trust it." />
      <form className="card grid gap-3 p-4" onSubmit={e => { e.preventDefault(); if (q.length > 2) run(); }}>
        <div className="flex border-[1.5px] border-[var(--rule)] bg-ink">
          <input value={q} onChange={e => setQ(e.target.value)} aria-label="Question" className="h-11 min-w-0 flex-1 bg-transparent px-3.5 text-base outline-none" placeholder="When can expired appropriations be used?" />
          <button type="submit" className="btn btn-primary border-0" disabled={busy || q.length < 3}><SearchIcon size={13} />{busy ? "Searching" : "Search"}</button>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <div className="flex">
            {(["kb", "claims"] as const).map(m => <button type="button" key={m} aria-pressed={mode === m} onClick={() => setMode(m)} className="btn not-first:border-l-0">{m === "kb" ? "Passages" : "Verified claims"}</button>)}
          </div>
          {mode === "kb" && <label className="flex items-center gap-2">Library<select value={coll} onChange={e => setColl(e.target.value)} className="field"><option>DOD-FM</option><option>K12</option></select></label>}
          <span className="ml-auto">{live ? "Searching the index on the Mac" : "The Mac is not connected. Results are samples."}</span>
        </div>
      </form>
      {!res && !busy && (
        <Panel label="Try one of these" flush>
          {[
            "When can expired appropriations be used to adjust an obligation?",
            "What does USSGL 4801 represent in budgetary reporting?",
            "How is a Nunn-McCurdy unit cost breach measured?",
            "What must a CARS account statement reconcile to?",
          ].map(x => <button type="button" key={x} onClick={() => setQ(x)} className="block w-full border-b border-line px-4 py-3 text-left last:border-0 hover:bg-ink">{x}</button>)}
        </Panel>
      )}
      {busy && <div className="bar overflow-hidden"><i className="w-1/3 animate-[slide_1.2s_linear_infinite]" /></div>}
      {res?.error && <p className="card p-4 text-bad" role="alert">{res.error}</p>}
      {res && !res.error && <p className="text-sm" role="status">{hits} {hits === 1 ? "result" : "results"}{live && ms ? ` in ${(ms / 1000).toFixed(1)} s` : ""}. {res.note}</p>}
      {(res?.results ?? []).map((p, i) => (
        <article key={`${p.source}-${i}`} className="card grid gap-x-5 gap-y-2 p-4 md:grid-cols-[40px_minmax(0,1fr)]">
          <div className="num text-brand">{i + 1}</div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
              {p.source_authority && <span className="chip text-ok">{p.source_authority}</span>}
              {p.relevance != null && <span className="text-sm">Match {p.relevance.toFixed(2)}</span>}
            </div>
            <p className="mt-2 max-w-[90ch] whitespace-pre-wrap">{p.text}</p>
            <div className="mono mt-2 break-all text-xs text-mute">{p.source}{p.chunk != null ? `, passage ${p.chunk}` : ""}</div>
          </div>
        </article>
      ))}
      {(res?.claims ?? []).map((c, i) => (
        <article key={`${c.source}-${i}`} className="card grid gap-x-5 gap-y-2 p-4 md:grid-cols-[40px_minmax(0,1fr)]">
          <div className="num text-brand">{i + 1}</div>
          <div className="min-w-0">
            {c.standing && <span className="chip text-ok">{c.standing}</span>}
            <p className="mt-2 max-w-[90ch]">{c.claim}</p>
            {c.source_passage && <p className="mt-2 whitespace-pre-wrap border-l-2 border-line pl-3 text-sm text-mute">{String(c.source_passage).slice(0, 600)}</p>}
            <div className="mono mt-2 break-all text-xs text-mute">{c.source}</div>
          </div>
        </article>
      ))}
    </div>
  );
}
