"use client";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import { Fragment, useEffect, useMemo, useState } from "react";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { useBridge } from "@/components/useBridge";
import { num } from "@/lib/format";
import { ProofView } from "./Proof";

type Kind = {
  id: string; cat: string; name: string; files: number; bytes: number; years: number[]; ext: string[]; n: Record<string, number>; status: "use" | "search" | "idle" | "want"; blocked: boolean; value: number;
  why: string; use: string[]; data: string; has: string[]; say: string[]; next: string; last: string; from: string[];
};
type View = { at: number; making?: boolean; docs: number; bytes: number; n: Record<string, number>; cats: { id: string; name: string; kinds: number; files: number }[]; kinds: Kind[] };
type Doc = { path: string; name: string; kind: string; bytes: number; year: number | null; status: string; has: string; pages: number | null; what?: string; verdict?: string };

const STATE: Record<Kind["status"], [string, string]> = { use: ["In use", "var(--ok)"], search: ["Search only", "var(--acc2)"], idle: ["Not used yet", "var(--warn)"], want: ["Missing", "var(--bad)"] };
const DOC: Record<string, [string, string]> = { facts: ["Feeds a table", "var(--ok)"], search: ["Searchable", "var(--acc2)"], looked: ["Looked through", "var(--mag)"], held: ["Not used yet", "var(--warn)"] };
const VALUE = ["", "Low", "Medium", "High"];
const WIDE = "hidden sm:table-cell"; // a phone shows the name and the status, the rest stands in the opened row
const size = (b: number) => (b > 1e9 ? `${(b / 1e9).toFixed(1)} GB` : b > 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`);
const Chip = ({ on, tap, children }: { on: boolean; tap: () => void; children: React.ReactNode }) => <button type="button" aria-pressed={on} onClick={tap} className="btn">{children}</button>;
const Mark = ({ of }: { of: [string, string] }) => <span className="inline-flex items-center gap-2 whitespace-nowrap font-semibold"><i aria-hidden className="size-[9px] shrink-0 rounded-full" style={{ background: of[1] }} />{of[0]}</span>;

export default function Catalog() {
  const live = useBridge<View>("catalog").data;
  const [snap, setSnap] = useState<View | null>(null);
  useEffect(() => { import("@/lib/catalog.json").then(m => setSnap(m.default as unknown as View)); }, []);
  const V = live?.kinds?.length ? live : snap, onMac = !!live?.kinds?.length;
  const [by, setBy] = useState<"source" | "doc" | "proof">("source"), [q, setQ] = useState(""), [asked, setAsked] = useState(""), [cat, setCat] = useState(""), [st, setSt] = useState(""), [val, setVal] = useState(0), [open, setOpen] = useState(""), [kind, setKind] = useState("");
  const names = useMemo(() => Object.fromEntries((V?.kinds ?? []).map(k => [k.id, k.name])), [V]), cats = useMemo(() => Object.fromEntries((V?.cats ?? []).map(c => [c.id, c.name])), [V]);
  const rows = useMemo(() => {
    const w = q.toLowerCase().split(/\s+/).filter(Boolean);
    return (V?.kinds ?? []).filter(k => (!cat || k.cat === cat) && (!st || k.status === st) && (!val || k.value === val) && w.every(t => `${k.name} ${k.id} ${cats[k.cat]} ${k.why} ${k.use.join(" ")} ${k.data}`.toLowerCase().includes(t)));
  }, [V, q, cat, st, val, cats]);
  const count = (s: string) => (V?.kinds ?? []).filter(k => k.status === s).length;
  const papers = (id: string) => { setKind(id); setBy("doc"); setQ(""); setAsked(""); setSt(""); };
  return (
    <div className="page">
      <PageHeader section="Library / Source book" title="Every source," accent="and what it is good for"
        description={<>What the Mac holds, how far each paper came, why it matters and what to do next. Raw store and library together, without lists and side files. {onMac ? "Counted on the Mac." : "This is the last count. The Mac is not connected."}</>}
        meta={V ? [["Documents", num(V.docs)], ["Feed a table", num(V.n.facts ?? 0)], ["Searchable", num(V.n.search ?? 0)], ["Not used yet", num((V.n.held ?? 0) + (V.n.looked ?? 0))], ["Kinds of sources", V.kinds.length], ["Missing", count("want")]] : []} />
      <section className="card grid gap-3 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <Chip on={by === "source"} tap={() => { setBy("source"); setSt(""); }}>By source</Chip><Chip on={by === "doc"} tap={() => { setBy("doc"); setAsked(q); setSt(""); }}>By document</Chip><Chip on={by === "proof"} tap={() => setBy("proof")}>By proof</Chip>
          {by !== "proof" && <form className="flex min-w-[220px] flex-1 gap-2" onSubmit={e => { e.preventDefault(); setAsked(q); }}>
            <input value={q} onChange={e => setQ(e.target.value)} aria-label="Find by name" placeholder={by === "source" ? "Find a source: reprogramming, shipbuilding, audit" : "Find a document by name: virginia, 1416, 2025"} className="field min-w-0 flex-1" />
            {by === "doc" && <button type="submit" className="btn btn-primary"><Search size={14} />Find</button>}
          </form>}
        </div>
        {by !== "proof" && <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Status">
          <Chip on={!st} tap={() => setSt("")}>Every status</Chip>
          {by === "source" ? Object.entries(STATE).map(([k, s]) => <Chip key={k} on={st === k} tap={() => setSt(st === k ? "" : k)}><Mark of={s} /> <span>{count(k)}</span></Chip>) : Object.entries(DOC).map(([k, s]) => <Chip key={k} on={st === k} tap={() => setSt(st === k ? "" : k)}><Mark of={s} /></Chip>)}
          {by === "source" && <span className="flex flex-wrap gap-2 sm:ml-4" role="group" aria-label="Importance">{[3, 2, 1].map(v => <Chip key={v} on={val === v} tap={() => setVal(val === v ? 0 : v)}>{`${VALUE[v]} importance`}</Chip>)}</span>}
        </div>}
        {by !== "proof" && <label className="flex flex-wrap items-center gap-2">Category
          <select value={cat} onChange={e => { setCat(e.target.value); setKind(""); }} className="field min-w-0 max-w-full"><option value="">All categories</option>{(V?.cats ?? []).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
          {kind && by === "doc" && <Chip on tap={() => setKind("")}>{`${names[kind] ?? kind} ×`}</Chip>}
        </label>}
      </section>
      {by === "proof" ? <ProofView /> : !V ? <Panel><p>The list is being read.</p></Panel> : by === "source" ? (
        <Panel label="Sources" code={`${rows.length} shown, the most important and least used first`} flush>
          <div className="overflow-x-auto">
            <table className="tb sm:min-w-[760px]">
              <thead><tr>{["Source", "Category", "Importance", "Status", "Files", "Years"].map(h => <th key={h} className={/Source|Status/.test(h) ? "" : WIDE}>{h}</th>)}</tr></thead>
              <tbody>
                {rows.map(k => (
                  <Fragment key={k.id}>
                    <tr>
                      <td className="max-w-[340px]"><button type="button" className="text-left font-semibold underline underline-offset-4" aria-expanded={open === k.id} onClick={() => setOpen(open === k.id ? "" : k.id)}>{k.name}</button><div>{k.why}</div></td>
                      <td className={WIDE}>{cats[k.cat]}</td><td className={WIDE}>{VALUE[k.value]}</td><td><Mark of={STATE[k.status]} />{k.blocked && k.status !== "want" && <div>Site refuses</div>}</td>
                      <td className={`whitespace-nowrap ${WIDE}`}>{k.files ? num(k.files) : ""}</td><td className={`whitespace-nowrap ${WIDE}`} data-en>{k.years.length ? (k.years[0] === k.years[1] ? k.years[0] : `${k.years[0]}–${k.years[1]}`) : ""}</td>
                    </tr>
                    {open === k.id && (
                      <tr><td colSpan={6} className="!p-0">
                        <div className="grid gap-5 border-l-4 border-[var(--acc2)] p-4 md:grid-cols-2">
                          <div className="grid content-start gap-3">
                            {k.use.length > 0 && <div><h3 className="hud-label">Use cases</h3><ul className="list-disc pl-5">{k.use.map(u => <li key={u}>{u}</li>)}</ul></div>}
                            {k.data && <div><h3 className="hud-label">What can be used</h3><p>{k.data}</p></div>}
                            {k.has.length > 0 && <div><h3 className="hud-label">Found inside so far</h3><p>{k.has.map((h, i) => <Fragment key={h}>{i > 0 && ", "}<span>{h}</span></Fragment>)}</p></div>}
                          </div>
                          <div className="grid content-start gap-3">
                            {k.say.length > 0 && <div><h3 className="hud-label">Assessment</h3>{k.say.map(s => <p key={s}>{s}</p>)}</div>}
                            <div><h3 className="hud-label">Next step</h3><p>{k.next}</p></div>
                            {k.from.length > 0 && <div><h3 className="hud-label">Where it comes from</h3><p data-en>{k.from.join("; ")}</p></div>}
                            {k.files > 0 && <p><span>Size</span> <span data-en>{size(k.bytes)}{k.ext.length ? `, ${k.ext.join(", ")}` : ""}</span></p>}
                            {!/^(want|own)\//.test(k.id) && <div className="flex flex-wrap items-center gap-3"><button type="button" className="btn btn-primary" onClick={() => papers(k.id)}>Show its documents</button><code className="break-all" data-en>{k.id}</code></div>}
                          </div>
                        </div>
                      </td></tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
            {rows.length === 0 && <p className="p-4">No source matches this filter.</p>}
          </div>
        </Panel>
      ) : <Docs q={asked} cat={cat} status={st} kind={kind} names={names} online={onMac} at={V.at} />}
    </div>
  );
}

// The list is asked for by a click: Find, a chip, a page. Typing asks nobody, and a list you saw since the last count is not asked for again.
const seen = new Map<string, { n: number; rows: Doc[] }>();
function Docs({ q, cat, status, kind, names, online, at }: { q: string; cat: string; status: string; kind: string; names: Record<string, string>; online: boolean; at: number }) {
  const [page, setPage] = useState(0), [d, setD] = useState<{ n: number; rows: Doc[] } | null>(null), [err, setErr] = useState("");
  // biome-ignore lint/correctness/useExhaustiveDependencies: another filter starts at the first page
  useEffect(() => setPage(0), [q, cat, status, kind]);
  useEffect(() => {
    if (!online) return;
    const ask = String(new URLSearchParams({ q, cat, status, kind, page: String(page) })), had = seen.get(`${at} ${ask}`);
    if (had) { setD(had); setErr(""); return; }
    const c = new AbortController(), t = setTimeout(async () => {
      try {
        const r = await fetch(`/api/bridge/catalog-docs?${ask}`, { cache: "no-store", signal: c.signal }), j = await r.json();
        if (!r.ok) throw new Error(j.error ?? `HTTP ${r.status}`);
        seen.set(`${at} ${ask}`, j); setD(j); setErr("");
      } catch (e) { if (!c.signal.aborted) setErr(String(e)); }
    }, 50); // one click changes the filter and the page together: one call
    return () => { clearTimeout(t); c.abort(); };
  }, [q, cat, status, kind, page, online, at]);
  if (!online) return <Panel><p>The list of documents stays on the Mac. It shows here when the Mac is connected.</p></Panel>;
  if (err) return <Panel status="bad" label="The Mac gave no list"><p data-en>{err}</p></Panel>;
  const last = d ? Math.max(0, Math.ceil(d.n / 50) - 1) : 0;
  return (
    <Panel label="Documents" code={d ? `${num(d.n)} found` : "Reading"} flush
      actions={d && d.n > 50 ? [<button type="button" key="b" className="btn" aria-label="Page before" disabled={page === 0} onClick={() => setPage(page - 1)}><ChevronLeft size={15} /></button>, <span key="p">{`Page ${page + 1} of ${num(last + 1)}`}</span>, <button type="button" key="n" className="btn" aria-label="Next page" disabled={page >= last} onClick={() => setPage(page + 1)}><ChevronRight size={15} /></button>] : undefined}>
      <div className="overflow-x-auto">
        <table className="tb sm:min-w-[760px]">
          <thead><tr>{["Document", "Source", "Year", "Status", "Holds", "Size"].map(h => <th key={h} className={/Document|Status/.test(h) ? "" : WIDE}>{h}</th>)}</tr></thead>
          <tbody>
            {(d?.rows ?? []).map(r => (
              <tr key={r.path}>
                <td className="max-w-[420px]"><div className="break-all font-semibold" title={r.path} data-en>{r.name}</div>{r.what && <div style={r.verdict === "wrong" ? { color: "var(--bad)" } : undefined} data-en>{r.what}</div>}</td>
                <td className={WIDE}>{names[r.kind] ?? r.kind}</td><td className={WIDE} data-en>{r.year ?? ""}</td><td><Mark of={DOC[r.status] ?? DOC.held} /></td>
                <td className={WIDE}>{r.has ? r.has.split(", ").map((h, i) => <Fragment key={h}>{i > 0 && ", "}<span>{h}</span></Fragment>) : ""}</td><td className={`whitespace-nowrap ${WIDE}`} data-en>{size(r.bytes)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {d && d.n === 0 && <p className="p-4">No document matches this filter.</p>}
      </div>
    </Panel>
  );
}
