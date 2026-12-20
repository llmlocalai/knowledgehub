"use client";
import { useEffect, useState } from "react";
import { Search as SearchIcon } from "lucide-react";
import { motion } from "motion/react";
import { PageHeader } from "@/components/hud/PageHeader";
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
    if (!bridge.online || !bridge.writable) { await new Promise(r => setTimeout(r, 700)); setRes(bridge.online ? { ...SAMPLE, note: "The bridge is up but this deployment has no HUB_PASS, so the private index stays closed. Sample results shown." } : SAMPLE); setMs(Date.now() - t); setBusy(false); return; }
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
    <div className="mx-auto flex max-w-[1200px] flex-col gap-8">
      <PageHeader
        index="06"
        section="AI / Search"
        title="Ask the bank."
        accent="Get the source."
        description="The same retrieval the agents use: hybrid vector plus keyword search over pgvector, or full-text over verified claims. Every hit carries its file, chunk and authority tier."
        meta={[["Index", bridge.online && bridge.writable ? "live" : "sample"], ["Hits", hits || "·"], ["Latency", ms ? `${(ms / 1000).toFixed(2)} s` : "·"]]}
      />
      <div className="card relative overflow-hidden p-1.5">
        <div className="pointer-events-none absolute -inset-x-20 -top-24 h-48 bg-[radial-gradient(closest-side,color-mix(in_oklch,var(--brand)_28%,transparent),transparent)]" />
        <div className="relative flex items-center gap-3 rounded-[10px] border border-line bg-background/70 px-4 py-3 focus-within:border-brand/70 focus-within:shadow-[0_0_0_3px_color-mix(in_oklch,var(--brand)_18%,transparent)]">
          <span className="font-mono text-sm text-brand">&gt;_</span>
          <input value={q} onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === "Enter" && run()} aria-label="Question"
            className="min-w-0 flex-1 bg-transparent text-[17px] tracking-tight text-text outline-none placeholder:text-mute/60" placeholder="When can expired appropriations be used?" />
          <button type="button" className="btn btn-primary" disabled={busy || q.length < 3} onClick={run}>
            <SearchIcon size={13} />{busy ? "Searching" : "Search"}
          </button>
        </div>
        <div className="relative flex flex-wrap items-center gap-2 px-2.5 pb-1.5 pt-3">
          <div className="flex rounded-[12px] border border-line p-0.5">
            {(["kb", "claims"] as const).map(m => (
              <button type="button" key={m} onClick={() => setMode(m)}
                className={`rounded-[10px] px-3 py-1 font-mono text-[11px] uppercase tracking-wider transition-colors ${mode === m ? "bg-brand text-white shadow-[0_0_16px_-4px_var(--brand)]" : "text-mute hover:text-text"}`}>
                {m === "kb" ? "Passages · hybrid" : "Verified claims"}
              </button>
            ))}
          </div>
          {mode === "kb" && (
            <select value={coll} onChange={e => setColl(e.target.value)} className="field py-1 font-mono text-xs uppercase">
              <option>DOD-FM</option><option>K12</option>
            </select>
          )}
          <span className="hud-label ml-auto">{bridge.online && bridge.writable ? "live pgvector index" : "demo · sample results"}</span>
        </div>
      </div>
      {!res && !busy && (
        <div className="grid gap-3 md:grid-cols-2">
          {[
            "When can expired appropriations be used to adjust an obligation?",
            "What does USSGL 4801 represent in budgetary reporting?",
            "How is a Nunn-McCurdy unit cost breach measured?",
            "What must a CARS account statement reconcile to?",
          ].map((x, i) => (
            <motion.button type="button" key={x} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2 + i * 0.06 }}
              onClick={() => setQ(x)} className="card group flex items-center gap-4 p-4 text-left">
              <span className="font-mono text-xs text-brand">0{i + 1}</span>
              <span className="flex-1 text-sm text-text/85 group-hover:text-text">{x}</span>
              <span className="hud-label opacity-0 transition group-hover:opacity-100">use</span>
            </motion.button>
          ))}
        </div>
      )}
      {busy && <div className="h-px w-full overflow-hidden bg-line"><div className="h-full w-1/3 animate-[marquee_1.2s_linear_infinite] bg-brand" /></div>}
      {res?.error && <div className="card p-4 text-sm text-bad">{res.error}</div>}
      {res?.note && <div className="hud-label">{res.note}</div>}
      <div className="flex flex-col gap-4">
        {(res?.results ?? []).map((p, i) => (
          <motion.article key={`${p.source}-${i}`} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.06, duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
            className="card grid gap-4 p-5 md:grid-cols-[56px_1fr]">
            <div className="font-mono text-3xl font-light tabular-nums text-mute/70">{String(i + 1).padStart(2, "0")}</div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                {p.source_authority && <span className="chip border-ok/40 text-ok">{p.source_authority}</span>}
                <span className="mono min-w-0 flex-1 truncate text-xs text-text/80">{p.source}{p.chunk != null ? ` · chunk ${p.chunk}` : ""}</span>
                {p.relevance != null && (
                  <span className="flex items-center gap-2 font-mono text-[11px] text-mute">
                    <span className="h-1 w-16 overflow-hidden rounded-full bg-line"><span className="block h-full bg-brand" style={{ width: `${Math.round((p.relevance ?? 0) * 100)}%` }} /></span>
                    {p.relevance.toFixed(2)}
                  </span>
                )}
              </div>
              <p className="mt-3 whitespace-pre-wrap text-[15px] leading-relaxed text-text/90">{p.text}</p>
            </div>
          </motion.article>
        ))}
        {(res?.claims ?? []).map((c, i) => (
          <motion.article key={`${c.source}-${i}`} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.06 }}
            className="card grid gap-4 p-5 md:grid-cols-[56px_1fr]">
            <div className="font-mono text-3xl font-light tabular-nums text-mute/70">{String(i + 1).padStart(2, "0")}</div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">{c.standing && <span className="chip border-ok/40 text-ok">{c.standing}</span>}<span className="mono truncate text-xs text-text/80">{c.source}</span></div>
              <p className="mt-3 text-[15px] leading-relaxed">{c.claim}</p>
              {c.source_passage && <p className="mt-2 whitespace-pre-wrap border-l-2 border-line pl-3 text-xs text-mute">{String(c.source_passage).slice(0, 600)}</p>}
            </div>
          </motion.article>
        ))}
      </div>
    </div>
  );
}
