"use client";
import { ArrowRight, Send, X } from "lucide-react";
import type { Route } from "next";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { NAV, viewPath } from "@/lib/nav";
import { sync } from "@/lib/sync";

// The guide: a panel on every page. The Mac finds the notes, its largest writer answers from them, plain code and a second model check the answer.
// When the Mac is off, the browser finds the notes itself and shows them without a written answer.
type Go = { page?: string; href?: string; [k: string]: unknown };
type Note = { id: string; kind: string; t: string; page: string; go: Go; [k: string]: unknown };
type Src = { n: number; id?: string; t: string; page?: string; go?: Go; why?: string; text?: string };
type Reply = { q: string; en?: string; about: string; answer: string; src: Src[]; top?: Note | null; gone?: string[]; doubt?: number; used?: number[]; model?: string; seconds?: number; note?: string; lead?: boolean; cut?: boolean };
type Turn = { q: string; about: string; r?: Reply; error?: string };

const ROWS: [string, string][] = [["what", "What"], ["why", "Why"], ["act", "What to do"], ["how", "Steps"], ["need", "Needed first"], ["who", "Who does it"], ["where", "Where"], ["click", "Button to press"], ["cmd", "Command"], ["script", "Script"], ["model", "Model"], ["look", "Where to look"], ["watch", "How progress looks"], ["check", "Right when"], ["prev", "Comes before"], ["next", "Comes next"], ["opens", "Makes possible"], ["uses", "Used by missions"], ["fix", "If it goes wrong"], ["note", "Good to know"], ["proof", "Measured"]];
const TRY = { stack: ["What do I need before I build a hybrid RAG?", "How do I fine-tune a model, step by step?", "What runs by itself at night?", "Where do I see if a job worked?", "What comes after the master list?"], library: ["How long do expired funds stay available for adjustments?", "What does the FMR say about unliquidated obligations?", "What is apportionment?"] };
const KEEP = "kh.guide.v1", STOP = new Set("a an the of to in on at is are be do does i my you it and or for with that this what which who when where why how can should from by as if so me about have has not no".split(" "));
const words = (s: string) => (s.toLowerCase().match(/[a-z0-9][a-z0-9_.-]*[a-z0-9]|[\u3400-\u9fff]{2}/g) ?? []).filter(w => !STOP.has(w)).map(w => w.replace(/(?<=[a-z]{3})(?:ing|ed|es|s)$/, ""));

let pack: Promise<Note[]> | undefined;
async function offline(q: string): Promise<Reply> {
  pack ??= fetch(`/foundry-app/guide-pack.json${(window as { KH_V?: string }).KH_V ?? ""}`).then(r => r.json()).then(d => d.notes);
  const notes = await pack, t = (s: string) => window.KH_TR?.t(s) ?? s, w = [...new Set(words(q))], han = [...q.matchAll(/(?=([\u3400-\u9fff]{2}))/g)].map(m => m[1]);
  const hit = notes.map(n => {
    const title = words(n.t), all = new Set(words(Object.values(n).flat().filter(x => typeof x === "string").join(" "))), cn = han.length ? `${t(n.t)} ${t(String(n.what ?? ""))}` : "";
    return { n, s: w.reduce((a, x) => a + (title.includes(x) ? 3 : all.has(x) ? 1 : 0), 0) * (n.kind === "build" ? 1.6 : 1) + han.reduce((a, x) => a + (cn.includes(x) ? 1 : 0), 0) };
  }).filter(h => h.s > 0).sort((a, b) => b.s - a.s).slice(0, 6);
  return { q, about: "stack", answer: "", note: "offline", top: hit[0]?.n ?? null, src: hit.map(({ n }, i) => ({ n: i + 1, id: n.id, t: n.t, page: n.page, go: n.go })) };
}

export function Guide() {
  const path = usePathname(), router = useRouter();
  const [open, setOpen] = useState(false), [about, setAbout] = useState<"stack" | "library">("stack"), [q, setQ] = useState(""), [turns, setTurns] = useState<Turn[]>([]), [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null), box = useRef<HTMLInputElement>(null);
  const zh = typeof window !== "undefined" && !!window.KH_TR?.zh;
  useEffect(() => {
    try { setTurns(JSON.parse(sessionStorage.getItem(KEEP) ?? "[]")); } catch {}
    const show = (e: Event) => { setOpen(o => ((e as CustomEvent).detail?.q ? true : !o)); const d = (e as CustomEvent).detail; if (d?.q) setQ(d.q); };
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("kh:guide", show); window.addEventListener("keydown", esc);
    return () => { window.removeEventListener("kh:guide", show); window.removeEventListener("keydown", esc); };
  }, []);
  useEffect(() => { if (open) box.current?.focus(); }, [open]);
  // biome-ignore lint/correctness/useExhaustiveDependencies: a new turn is the signal to scroll
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [turns, open]);
  const ask = async (text: string) => {
    const t = text.trim();
    if (t.length < 2 || busy) return;
    const old = turns, put = (x: Partial<Turn>) => setTurns(() => { const n = [...old, { q: t, about, ...x }].slice(-12); try { sessionStorage.setItem(KEEP, JSON.stringify(n)); } catch {} return n; });
    setQ(""); setBusy(true); put({});
    try {
      const here = NAV.find(n => n.href === path)?.label ?? "";
      if (sync.canRun()) {
        const v = await sync.push("ref", { op: "guide", q: t, about, here, next: (document.getElementById("foundry-frame") as HTMLIFrameElement & { contentWindow: { khNext?: () => string } } | null)?.contentWindow?.khNext?.() ?? "", lang: zh ? "zh" : "en", past: old.filter(o => o.r?.answer && o.about === about).slice(-2).map(o => ({ q: o.q, a: o.r?.answer })) }, "Ask the guide");
        put({ r: v.ref as Reply });
      } else if (about === "library") put({ error: "The Mac is not connected. DoD finance answers come from its library, so they wait until it is back." });
      else put({ r: await offline(t) });
    } catch (e) { put(about === "stack" ? { r: await offline(t), error: String(e instanceof Error ? e.message : e) } : { error: String(e instanceof Error ? e.message : e) }); }
    setBusy(false);
  };
  const go = (g?: Go) => {
    if (!g) return;
    if (g.href) return router.push(g.href as Route);
    router.push(viewPath(g.page ?? "building") as Route, { scroll: false });
    const f = document.getElementById("foundry-frame") as HTMLIFrameElement | null;
    const send = () => f?.contentWindow?.postMessage({ kh: 1, open: g }, window.location.origin);
    send(); setTimeout(send, 700); // again, for a building that was still opening
    if (window.innerWidth < 900) setOpen(false);
  };
  if (!open) return null;
  return (
    <aside className="kh-guide" aria-label="The guide">
      <div className="kh-guide-top"><b>Ask the guide</b><button type="button" className="btn" aria-label="Close the guide" onClick={() => setOpen(false)}><X size={14} /></button></div>
      <div className="flex">{(["stack", "library"] as const).map(a => <button type="button" key={a} className="btn flex-1 justify-center not-first:border-l-0" aria-pressed={about === a} onClick={() => setAbout(a)}>{a === "stack" ? "This stack" : "DoD finance"}</button>)}</div>
      <div className="kh-guide-log" aria-live="polite">
        {turns.length === 0 && <><p>{about === "stack" ? "Ask how, where, what, why, who, what comes next or what came before. Each answer names its notes and opens the right page." : "Ask about DoD financial management. The answer comes from your library, and each sentence names its document."}</p>{TRY[about].map(x => <button type="button" key={x} className="kh-try" onClick={() => ask(x)}>{x}</button>)}</>}
        {turns.map((t, i) => (
          <section key={`${i}-${t.q}`}>
            <p className="kh-q" data-en>{t.q}</p>
            {!t.r && !t.error && <p role="status">{t.about === "stack" ? "Reading the notes, writing and checking. This takes 10 to 60 seconds." : "Searching the library, writing and checking. This takes 20 to 90 seconds."}</p>}
            {t.error && <p className="text-bad" role="alert">{t.error}</p>}
            {t.r?.answer && <div className="kh-a">{t.r.answer.split("\n").filter(Boolean).map((l, k) => <p key={k}>{l.split(/(\[\d+(?:,\s*\d+)*\])/).map((s, j) => /^\[\d/.test(s) ? <sup key={j}>{s}</sup> : <span key={j}>{s}</span>)}</p>)}</div>}
            {t.r?.note === "none" && <p>No note covers this. Ask in other words, or switch to the other subject at the top.</p>}
            {t.r?.note === "unproven" && <p>The model wrote an answer that its notes do not support, so it is not shown. These are the notes themselves.</p>}
            {t.r?.note === "off" && <p>The model did not answer. These are the notes themselves.</p>}
            {t.r?.note === "offline" && <p>The Mac is not connected, so nobody can write an answer. These are the matching notes.</p>}
            {!!t.r?.gone?.length && !!t.r.answer && <p className="text-sm text-warn">{t.r.gone.length === 1 ? "1 sentence was taken out: it said something no note holds." : `${t.r.gone.length} sentences were taken out: they said something no note holds.`}</p>}
            {(t.r?.doubt ?? 0) > 0 && !!t.r?.answer && <p className="text-sm text-warn">{t.r.doubt === 1 ? "1 sentence was taken out: the second AI did not find it in its note." : `${t.r.doubt} sentences were taken out: the second AI did not find them in their notes.`}</p>}
            {t.r?.doubt === -1 && <p className="text-sm text-warn">The second AI gave no verdict on this answer. Compare it with the note below.</p>}
            {t.r?.cut && <p className="text-sm text-warn">The first sentence was taken out, so this answer may miss the main point. Read the passages below.</p>}
            {t.r?.lead && <p className="text-sm">The first sentence is the note itself, word for word.</p>}
            {t.r?.top && <details open={!t.r.answer || i === turns.length - 1} className="kh-card"><summary>{t.r.top.t}</summary><dl>{ROWS.map(([k, n]) => { const v = t.r?.top?.[k]; return v ? <div key={k}><dt>{n}</dt><dd>{Array.isArray(v) ? <ul>{v.map((x: string) => <li key={x}>{x}</li>)}</ul> : k === "cmd" || k === "script" ? <code>{String(v)}</code> : String(v)}</dd></div> : null; })}</dl></details>}
            {!!t.r?.src.length && <ol className="kh-src">{t.r.src.filter(s => !t.r?.used?.length || t.r.used.includes(s.n)).map(s => <li key={s.n} value={s.n}>{s.go ? <button type="button" onClick={() => go(s.go)}><span>{s.t}</span> <small>{s.page}</small> <ArrowRight size={12} /></button> : <details><summary><code>{s.t}</code></summary><p data-en>{s.text}</p><small>{s.why}</small></details>}</li>)}</ol>}
            {t.r?.model && <p className="kh-by"><span>Written on your Mac.</span> <code>{t.r.model.split("/").pop()}, {t.r.seconds} s</code></p>}
          </section>
        ))}
        <div ref={end} />
      </div>
      <form onSubmit={e => { e.preventDefault(); ask(q); }}><input ref={box} className="field" value={q} onChange={e => setQ(e.target.value)} aria-label="Your question" placeholder={about === "stack" ? "How do I…, where is…, what comes next…" : "Ask about DoD finance"} maxLength={400} /><button type="submit" className="btn btn-primary" disabled={busy || q.trim().length < 2} aria-label="Ask"><Send size={14} /></button></form>
      {turns.length > 0 && <button type="button" className="kh-clear" onClick={() => { setTurns([]); try { sessionStorage.removeItem(KEEP); } catch {} }}>Clear this talk</button>}
    </aside>
  );
}
