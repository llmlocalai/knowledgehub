"use client";
import { useEffect, useState } from "react";
import { Search as SearchIcon } from "lucide-react";
import { useJobs } from "@/components/JobsProvider";

type Passage = { text: string; source: string; chunk?: number; relevance?: number | null; source_authority?: string };
type Claim = { claim: string; source: string; standing?: string; domain?: string; source_passage?: string };
type Result = { results?: Passage[]; claims?: Claim[]; error?: string; note?: string };

const SAMPLE: Result = {
  note: "Sample results (demo mode). Connect the bridge to query the live pgvector index.",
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
  const { bridge } = useJobs();
  const [q, setQ] = useState("When can expired appropriations be used to adjust an obligation?");
  const [mode, setMode] = useState<"kb" | "claims">("kb");
  const [coll, setColl] = useState("DOD-FM");
  const [res, setRes] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [ms, setMs] = useState<number>();
  const run = async () => {
    setBusy(true); setRes(null); const t = Date.now();
    if (!bridge.online) { await new Promise(r => setTimeout(r, 700)); setRes(SAMPLE); setMs(Date.now() - t); setBusy(false); return; }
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
  return (
    <div className="max-w-[1100px] flex flex-col gap-4">
      <div><h1 className="text-2xl font-semibold">Search the knowledge base</h1>
        <p className="text-sm text-mute">The same tools the agents call: hybrid vector + keyword search over pgvector (search_knowledge_base), or Postgres full-text over verified claims (recall_claims). Every hit carries its source.</p></div>
      <div className="card p-4 flex flex-col gap-3">
        <div className="flex gap-2">
          <input value={q} onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === "Enter" && run()} className="flex-1 bg-panel2 border border-line rounded-md px-3 py-2 text-sm" />
          <button className="btn btn-primary" disabled={busy || q.length < 3} onClick={run}><SearchIcon size={14} />{busy ? "Searching" : "Search"}</button>
        </div>
        <div className="flex gap-2 text-xs items-center">
          {(["kb", "claims"] as const).map(m => <button key={m} onClick={() => setMode(m)} className={`btn ${mode === m ? "border-brand" : ""}`}>{m === "kb" ? "Passages (hybrid)" : "Verified claims"}</button>)}
          {mode === "kb" && <select value={coll} onChange={e => setColl(e.target.value)} className="bg-panel2 border border-line rounded-md px-2 py-1.5"><option>DOD-FM</option><option>K12</option></select>}
          <span className="text-mute ml-auto">{bridge.online ? "live index" : "demo: sample results"}{ms ? ` / ${(ms / 1000).toFixed(1)} s` : ""}</span>
        </div>
      </div>
      {res?.error && <div className="card p-3 text-sm text-bad">{res.error}</div>}
      {res?.note && <div className="text-xs text-mute">{res.note}</div>}
      <div className="flex flex-col gap-3">
        {(res?.results ?? []).map((p, i) => (
          <div key={i} className="card p-4">
            <div className="flex items-center gap-2 text-xs"><span className="chip">{i + 1}</span><span className="mono truncate flex-1">{p.source}{p.chunk != null ? ` #${p.chunk}` : ""}</span>
              {p.source_authority && <span className="chip text-ok border-ok">{p.source_authority}</span>}{p.relevance != null && <span className="text-mute">cos {p.relevance}</span>}</div>
            <p className="text-sm mt-2 whitespace-pre-wrap leading-relaxed">{p.text}</p>
          </div>
        ))}
        {(res?.claims ?? []).map((c, i) => (
          <div key={i} className="card p-4">
            <div className="flex items-center gap-2 text-xs"><span className="chip">{i + 1}</span><span className="mono truncate flex-1">{c.source}</span>{c.standing && <span className="chip">{c.standing}</span>}</div>
            <p className="text-sm mt-2">{c.claim}</p>
            {c.source_passage && <p className="text-xs text-mute mt-2 whitespace-pre-wrap">{String(c.source_passage).slice(0, 600)}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}
