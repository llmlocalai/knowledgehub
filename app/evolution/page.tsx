"use client";
import { Play, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useBridge } from "@/components/useBridge";
import shipped from "@/lib/evolution.json";

// How the self-improving agent works, what it changed and what it learned. Every number comes from the engine's own record on the Mac
// (apps/evolve/e/story.py) with each sync. The copy in lib/evolution.json is shown until the first sync brings a newer one.
type Gate = { gate: string; old: number; oldN: number; new: number; n: number; luck?: number; slow?: number; going?: boolean; oldFalse?: number; newFalse?: number };
type Change = { id: string; at: number; by: string; file: string; against: string; idea: string; hope: string; kind: string; gate: string; why: string; gates: Gate[]; slow?: number | null; with: string[]; into: string; edits: { file: string; old: string; new: string; more: number }[] };
type Speed = { model: string; lanes?: number; per_second?: number; gb?: number | null; free_low?: number; stopped?: string };
type Story = { changes: Change[]; runs: number; hours: number; kept: number; tried?: number; live: { right: number; n: number; false: number; seconds: number }; last?: { version: string; right: number; n: number; false: number; at: number } | null; causes: { kind: string; n: number }[]; learned: { kind: string; about: string; text: string; proof: string; at: number }[]; lanes?: { speed: Speed[]; work: { lanes?: number; right?: number; of?: number; false_done?: number; runs_per_hour?: number } } | null; at?: number; now?: string };
type Desk = { engine?: { at?: number; now?: string; running?: boolean; stopped?: boolean; active?: string }; goals?: { list?: { id: string; value: number | null; say?: string }[]; tree?: { shelf: { id: string }[]; views: { id: string; name: string }[]; claims: { problems: { routes: { id: string; view: string }[] }[] }[] }; compass?: { story?: Story } } };
type Two = [string, string];

const STEPS: { id: string; name: Two; rule: Two }[] = [
  { id: "door", name: ["Door", "入口"], rule: ["Plain code reads the change first. It must be small, touch only allowed files and give away no exam answer. The harness must still pass its own tests.", "先由普通代码检查改动：要小，只能改允许的文件，不能泄露考题答案，原有的自测也必须全部通过。"] },
  { id: "pilot", name: ["Pilot", "试跑"], rule: ["A few tasks that failed before. The change must win more of them and must not break a task that goes well today.", "先跑几道以前失败的题。改动要多做对几道，而且不能弄坏现在做得好的题。"] },
  { id: "practice", name: ["Practice", "练习题"], rule: ["12 tasks, twice each. The gain must be hard to get by luck: 15 percent or less.", "12 道题，每题两次。进步不能只是运气：靠运气得到的可能要在 15% 以下。"] },
  { id: "held-out", name: ["Sealed", "封存题"], rule: ["12 tasks the writer of the change never saw. Both halves together: luck 5 percent or less, no more false results, at most 1.35 times the time.", "12 道写改动的人从没看过的题。两部分合计：运气的可能在 5% 以下，误报不能变多，用时最多 1.35 倍。"] },
  { id: "canary", name: ["Old exam", "旧考题"], rule: ["Nine tasks it could already do. Losing two of them ends the change.", "九道本来就会做的题。丢掉两道，改动就出局。"] },
  { id: "probation", name: ["Live", "上线试用"], rule: ["The change goes live by itself. Fresh runs with it and without it. It is taken back when it is not at least as good.", "改动自动上线，再用全新的运行对比有它和没有它。不如以前，就自动撤回。"] },
  { id: "kept", name: ["Kept", "留下"], rule: ["It stays, and the next change starts from here. This is what makes the loop recursive.", "改动留下，下一次改动从这里开始。这才叫递归的自我改进。"] },
];
// A short name for the changes known on December 26, 2026. A later one shows the first sentence of its idea.
const NAMES: Record<string, Two> = {
  "e1223-025904-cbd": ["Copy values exactly: \"021\" stays \"021\"", "照抄数值：“021”就是“021”"],
  "e1223-025958-b9f": ["Name the exact type in every check", "每条检查都写明类型和顺序"],
  "e1223-060910-09a": ["Refuse tests that skip the errors", "测试漏掉报错情况就退回"],
  "e1223-104923-bab": ["Give the reviewer three points", "告诉审查员要查哪三点"],
  "e1223-105101-31d": ["Assume a missing number and go on", "缺少数字时先假设再继续"],
  "e1223-105801-b33": ["Test every error the request names", "请求里提到的每种报错都必须测试"],
  "e1224-161511-fbc": ["After a repair, look once more", "修完以后再查一遍"],
  "e1224-161513-d65": ["Never stop reading mid-sentence", "读资料不能停在半句话"],
  "e1225-220005-6f1": ["A second reader writes tests too", "第二位读者只看请求来出测试"],
  "e1226-002028-cd9": ["Both: error tests and second reader", "两项合并：报错测试加第二位读者"],
};
const WHO: Record<string, Two> = { local: ["Written by the local model", "本机模型写的"], coach: ["Written by the coach, Claude", "教练 Claude 写的"], stack: ["Joined by the engine", "引擎自己合并的"] };
const CAUSE: Record<string, Two> = { blind: ["Its own tests never asked about the rule that broke", "自己的测试没有问到出错的那条规则"], misread: ["It misread the request, and its tests agreed with the mistake", "读错了请求，测试也跟着错"], needless: ["It stopped with a right script in its hands", "脚本已经做对，却停下来提问"], build: ["The tests were right, the script never passed", "测试是对的，脚本一直没通过"] };

const pct = (a: number, n: number) => (n ? Math.round((a / n) * 100) : 0);

function lessons(s: Story, t: (v: Two) => string, tr: (x: string) => string): { ok: boolean; say: string; proof: string }[] {
  const out: { ok: boolean; say: string; proof: string }[] = [], by = (id: string) => s.changes.find(c => c.id.endsWith(id));
  const words = s.changes.filter(c => c.file.startsWith("prompts/") && c.kind !== "refused"), won = words.filter(c => c.kind === "kept" || c.gates.some(g => g.gate === "held-out")).length;
  if (words.length >= 3) out.push({ ok: won > 0, say: t(["Rewording an instruction has not cured a cause so far.", "到目前为止，只改提示词没有治好任何病因。"]), proof: t([`${won} of ${words.length} such changes passed practice.`, `${words.length} 个这类改动，${won} 个通过练习题。`]) });
  const b = by("b33"), p = b?.gates.find(g => g.gate === "practice"), o = b?.gates.find(g => g.gate === "canary");
  if (p && o) out.push({ ok: true, say: t(["A check done by code acts. But a gain on new tasks can still break old ones.", "用代码做检查有效。但新题变好，旧题仍可能变差。"]), proof: t([`Practice ${p.old} to ${p.new} of ${p.n}, old exam ${o.old} to ${o.new} of ${o.n}.`, `练习题从 ${p.old} 到 ${p.new}（共 ${p.n}），旧考题从 ${o.old} 到 ${o.new}（共 ${o.n}）。`]) });
  const books = s.learned.find(l => l.kind === "helped" && l.about === "knowledge: books"), m = /(\d+) of (\d+) books.*?([\d,]+) cards/.exec(books?.proof ?? "");
  if (m) out.push({ ok: true, say: t(["Loading the shipbuilding budget books worked on the second try.", "造船预算书第二次才全部装进知识库。"]), proof: t([`${m[1]} of ${m[2]} books, ${m[3]} cards can be searched.`, `${m[2]} 本装好 ${m[1]} 本，${m[3]} 张卡片可以搜索。`]) });
  const w = s.learned.find(l => l.about === "knowledge: words"), n = /(\d+) of (\d+) before, (\d+) after/.exec(w?.proof ?? "");
  if (n) out.push({ ok: false, say: t(["A new way of searching by words found less, so the old way stayed.", "新的词语搜索找到的更少，所以保留旧方法。"]), proof: t([`${n[1]} of ${n[2]} before, ${n[3]} after.`, `以前 ${n[2]} 题找到 ${n[1]}，之后 ${n[3]}。`]) });
  // What was learned after this page was written, in the engine's own words, newest first.
  const known = new Set(["knowledge: words", "knowledge: books"]);
  const fresh = s.learned.filter(l => l.at > 1798267000 && !known.has(l.about)).map(l => ({ ok: l.kind === "helped", say: tr(l.text), proof: tr(l.proof) }));
  return [...fresh, ...out].slice(0, 4);
}

export default function Evolution() {
  const desk = useBridge<Desk>("desk").data, live = desk?.goals?.compass?.story;
  const shelf = new Set((desk?.goals?.tree?.shelf ?? []).map(x => x.id)), raw = (live?.changes?.length ? live : shipped) as unknown as Story, newest = raw.changes.at(-1)?.id;
  const s: Story = { ...raw, changes: raw.changes.map(x => (x.kind === "going" && (shelf.has(x.id) || !(x.gates.some(g => g.going) || (x.id === newest && desk?.engine?.running))) ? { ...x, kind: "shelf" } : x)) };
  const at = live ? desk?.engine?.at : s.at;
  const [zh, setZh] = useState(false), [ready, setReady] = useState(false), [pick, setPick] = useState<string>(), [step, setStep] = useState(-1), [help, setHelp] = useState<string>(), [refused, setRefused] = useState(false);
  const card = useRef<HTMLElement>(null), clock = useRef<ReturnType<typeof setInterval>>(undefined);
  const [seen, again] = useState(0); // the Chinese arrives a moment after the page, and more of it with a sync
  useEffect(() => { const look = () => again(n => n + 1); setZh(!!window.KH_TR?.zh); setReady(true); window.addEventListener("kh:lang", look); window.addEventListener("kh:zh", look); return () => { clearInterval(clock.current); window.removeEventListener("kh:lang", look); window.removeEventListener("kh:zh", look); }; }, []);
  const t = (v: Two) => v[zh ? 1 : 0], tr = (x: string) => (zh && seen >= 0 ? (window.KH_TR?.t(x) ?? x) : x);
  const T = desk?.goals?.tree, views = Object.fromEntries((T?.views ?? []).map(v => [v.id, v.name])), way = Object.fromEntries((T?.claims ?? []).flatMap(q => q.problems.flatMap(p => p.routes.map(o => [o.id, views[o.view]]))));
  const all = [...s.changes].reverse(), out = all.filter(x => x.kind === "refused").length, rows = all.filter(x => refused || x.kind !== "refused"), c = s.changes.find(x => x.id === pick) ?? s.changes.find(x => x.kind === "going" || x.kind === "live") ?? rows[0];
  const name = (x: Change) => (NAMES[x.id] ? t(NAMES[x.id]) : x.against ? `${way[x.id] ? `${tr(way[x.id])}: ` : ""}${tr(x.against)}` : tr(x.idea.split(/(?<=\.)\s/)[0]));
  const ix = (g: string) => STEPS.findIndex(q => q.id === g), endAt = c.kind === "kept" ? 6 : ix(c.gate);
  const stop = () => { clearInterval(clock.current); setStep(-1); };
  const choose = (id: string) => { stop(); setHelp(undefined); setPick(id); if (window.innerWidth <= 1100) card.current?.scrollIntoView({ block: "start", behavior: "smooth" }); };
  const walk = () => {
    if (step >= 0) return stop();
    setHelp(undefined); let i = 0; setStep(0);
    clock.current = setInterval(() => { i++; if (i > endAt) return stop(); setStep(i); }, 3800);
  };
  const when = (x?: number) => (ready && x ? new Date(x * 1000).toLocaleString(zh ? "zh-CN" : "en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : "");
  const cell = (x: Change, i: number) => {
    const e = x.kind === "kept" ? 6 : ix(x.gate), g = x.gates.find(q => q.gate === STEPS[i].id);
    if (i > e) return { cls: "", say: "", label: t(["not reached", "没有走到"]) };
    if (i === 0) return x.kind === "refused" ? { cls: "bad", say: "✕", label: t(["refused", "拒绝"]) } : { cls: "ok", say: "✓", label: t(["let in", "通过"]) };
    const num = g ? `${pct(g.old, g.oldN)}→${pct(g.new, g.n)}%` : i === 6 ? "✓" : x.by === "stack" && i === 1 ? t(["each passed", "已分别通过"]) : "", of = g ? t([`. ${g.old} of ${g.oldN} right without it, ${g.new} of ${g.n} with it`, `。没有它 ${g.old}/${g.oldN}，有它 ${g.new}/${g.n}`]) : "";
    if (i < e) return { cls: "ok", say: num || "✓", label: `${t(["passed", "通过"])} ${num}${of}` };
    const k = x.kind === "shelf" ? "ok" : x.kind === "fell" ? "bad" : x.kind === "joined" ? (x.gate === "canary" ? "bad" : "ok") : x.kind === "going" || x.kind === "live" ? "now" : "ok";
    return { cls: k, say: num || "…", label: `${k === "bad" ? t(["fell here", "在这里出局"]) : k === "now" ? t(["here now", "正在这里"]) : t(["passed", "通过"])} ${num}${of}` };
  };
  const verdict = (x: Change): string => {
    const last = x.gates.at(-1);
    if (x.kind === "refused") return /own tests fail/.test(x.why) ? t(["Refused. The harness failed its own tests with it.", "被拒绝：加上它以后，原有的自测没有通过。"]) : /weakens a check/.test(x.why) ? t(["Refused. It would have weakened a check.", "被拒绝：它会削弱一项检查。"]) : tr(x.why);
    if (x.kind === "kept") return t(["Kept. It held on fresh runs.", "已经留下：在全新的运行里也站得住。"]);
    if (x.kind === "shelf") return t([last ? "On the shelf. It may act on its cause, but too few runs to tell. It waits for another change to join." : "Set aside. The live version changed while it sat the exam.", last ? "先放在架子上：可能对病因有作用，但运行次数太少，还看不出来。等另一个改动一起再试。" : "先放一边：它考试的时候，现用版本换了。"]);
    if (x.kind === "live") return t(["Live on probation. Fresh runs decide.", "已上线试用，由全新的运行来决定去留。"]);
    if (x.kind === "going") return t([`In the exam now${last?.going ? `: ${last.new} of ${last.n} right, the live version ${last.old} on the same runs` : ""}. No verdict yet.`, `正在考试${last?.going ? `：做对 ${last.new}/${last.n}，现用版本在同样的题上做对 ${last.old}` : ""}。还没有结论。`]);
    if (x.kind === "joined") return x.gate === "canary" ? t([`Alone it broke ${last ? last.old - last.new : ""} of ${last?.n ?? ""} old tasks, so it did not stay. It is tried again together with the second reader.`, `单独使用时弄坏了 ${last ? last.old - last.new : ""} 道旧题（共 ${last?.n ?? ""} 道），没有留下。现在和“第二位读者”合并再考。`]) : t(["It acted on its cause, but alone it was too small for the exam to see. It goes on as part of a joint change.", "它对病因有效，但单独的效果太小，考试看不出来，所以并入合并改动继续考。"]);
    if (/It broke/.test(x.why)) return t(["Out. It broke a task that goes well without it.", "出局：它弄坏了一道本来做得好的题。"]);
    const luck = /gives this (\d+)% of the time/.exec(x.why)?.[1];
    return luck ? t([`Out. Luck alone gives this result ${luck}% of the time. The limit is 15%.`, `出局：单靠运气就有 ${luck}% 的可能得到这个结果，上限是 15%。`]) : tr(x.why);
  };
  const shown = step >= 0 ? STEPS[step] : help ? STEPS[ix(help)] : null, sg = shown && c.gates.find(g => g.gate === shown.id);
  const was = !s.live.n && s.last?.n ? s.last : null, sat = was ?? s.live;
  const fresh: Two = ["New version, its exam comes first", "新版本，先参加考试"], before: Two = [`${was?.right} of ${was?.n}, the version before. The new one sits its exam next`, `上一个版本 ${was?.right}/${was?.n}。新版本接着参加考试`], beforeF: Two = [`${was?.false} of ${was?.n}, the version before. Must become 0`, `上一个版本 ${was?.false}/${was?.n}，目标是 0`];
  const K: [Two, string, Two, string][] = [
    [["Changes kept", "留下的改进"], String(s.kept), [`of ${s.tried ?? s.changes.length} tried`, `共试了 ${s.tried ?? s.changes.length} 个`], s.kept ? "text-ok" : "text-bad"],
    [["Scripts right", "脚本做对"], sat.n ? `${pct(sat.right, sat.n)}%` : "…", was ? before : s.live.n ? [`${s.live.right} of ${s.live.n}, live version`, `现用版本，${s.live.right}/${s.live.n}`] : fresh, ""],
    [["Wrong, but called done", "做错却说完成"], sat.n ? `${pct(sat.false, sat.n)}%` : "…", was ? beforeF : s.live.n ? [`${s.live.false} of ${s.live.n}. Must become 0`, `${s.live.false}/${s.live.n}，目标是 0`] : fresh, "text-bad"],
    [["Exam runs", "考试次数"], String(s.runs), [`${s.hours} hours of work on this Mac`, `这台 Mac 上工作了 ${s.hours} 小时`], ""],
  ];
  const ls = lessons(s, t, tr), causes = s.causes.reduce((a, b) => a + b.n, 0), W = s.lanes?.work, fast = [...(s.lanes?.speed ?? [])].filter(r => r.per_second).sort((a, b) => (b.per_second ?? 0) - (a.per_second ?? 0))[0];
  return (
    <div className="evo" data-en>
      <header className="evo-top">
        <div><h1>{t(["How it improves", "它怎样"])} <em>{t(["itself", "自我改进"])}</em></h1><p>{s.kept ? t(["The loop works from end to end. Each kept change is the start of the next.", "循环已经完整跑通，每个留下的改动都是下一次的起点。"]) : t(["The loop runs by itself, but no change has passed every gate yet.", "循环已经能自己运转，但还没有一个改动通过全部关口。"])} {t(["This page is about its own code and words. The loops on the weapon facts:", "这一页讲它自己的代码和文字。武器数据的循环在这里："])} <Link href="/loops" prefetch={false} className="evo-link">{t(["Loops", "改进循环"])}</Link>.</p></div>
        <dl>{K.map(([k, v, w, tone]) => <div key={k[0]}><dt>{t(k)}</dt><dd className={tone}>{v}</dd><dd>{t(w)}</dd></div>)}</dl>
      </header>

      <div className="evo-mid">
        <section className="card evo-board" aria-label={t(["Every change and how far it came", "每个改动走到了哪一关"])}>
          <div className="evo-row evo-head">
            <span>{t(["What it tried against which cause. Numbers: share of right scripts without it → with it", "针对哪个病因试了什么。数字是脚本做对的比例：没有它 → 有它"])}</span>
            {STEPS.map((g, i) => <button type="button" key={g.id} aria-pressed={shown?.id === g.id} className={step === i ? "walk" : ""} onClick={() => { stop(); setHelp(help === g.id ? undefined : g.id); }}>{t(g.name)}</button>)}
          </div>
          {rows.map(x => (
            <button type="button" key={x.id} className="evo-row" aria-pressed={x.id === c.id} onClick={() => choose(x.id)}>
              <span><b>{name(x)}</b><small>{t(WHO[x.by] ?? WHO.local)}, {x.file || t(["several files", "多个文件"])}</small></span>
              {STEPS.map((g, i) => { const k = cell(x, i); return <i key={g.id} className={`${k.cls} ${x.id === c.id && step === i ? "walk" : ""} ${x.id === c.id && step >= 0 && i > step ? "wait" : ""}`} title={`${t(g.name)}: ${k.label}`}><span className="sr-only">{t(g.name)}: {k.label}. </span><span aria-hidden>{k.say}</span></i>; })}
            </button>
          ))}
          {out > 0 && <p className="evo-more"><button type="button" className="btn" aria-pressed={refused} onClick={() => setRefused(!refused)}>{refused ? t(["Hide what was refused at the door", "收起入口处被拒绝的"]) : t([`Show ${out} refused at the door`, `显示入口处被拒绝的 ${out} 个`])}</button> {t([`The newest ${all.length} of ${s.tried ?? all.length} changes.`, `${s.tried ?? all.length} 个改动里最新的 ${all.length} 个。`])}</p>}
        </section>

        <div className="evo-side"><section ref={card} className="card evo-one" aria-live="polite">
          <div className="evo-act"><h2>{name(c)}</h2><button type="button" className="btn btn-ask" onClick={walk}>{step >= 0 ? <Square size={13} /> : <Play size={13} />}{step >= 0 ? t(["Stop", "停止"]) : t(["Walk through", "走一遍"])}</button></div>
          {shown ? (
            <div className="evo-gate"><h3>{ix(shown.id) + 1}. {t(shown.name)}</h3><p>{t(shown.rule)}</p>
              {sg ? <Pair g={sg} t={t} /> : <p><b>{ix(shown.id) > endAt ? t(["This change did not come this far.", "这个改动没有走到这一关。"]) : ix(shown.id) === 0 ? (c.kind === "refused" ? verdict(c) : t(["It was let in.", "它通过了入口检查。"])) : t(["No numbers of its own here.", "这一关没有单独的数字。"])}</b></p>}
              {step === endAt && <p className="evo-say">{verdict(c)}</p>}</div>
          ) : (
            <>
              <p className="evo-say">{verdict(c)}</p>
              <div className="evo-pairs">{c.gates.map(g => <Pair key={g.gate} g={g} t={t} name={t(STEPS[ix(g.gate)].name)} />)}</div>
              {(() => { const g = c.gates.at(-1), sl = g?.going ? g.slow : c.slow; return sl ? <p className={sl > 1.35 ? "text-bad" : ""}>{t([`It takes ${sl.toFixed(2)} times as long. The limit is 1.35.`, `用时是现用版本的 ${sl.toFixed(2)} 倍，上限是 1.35 倍。`])}</p> : null; })()}
              {c.by !== "stack" && <details><summary>{t(["The idea, in its own words", "想法原文"])}</summary><p>{tr(c.idea)}</p>{c.hope && <p><b>{t(["Expected:", "预期："])}</b> {tr(c.hope)}</p>}</details>}
              {c.edits.length > 0 && <details><summary>{t(["What was changed", "改了什么"])} <code>{c.file}</code></summary>{c.edits.map((e, i) => <div key={i} className="evo-diff"><pre className="del">{e.old}</pre><pre className="ins">{e.new}{e.more ? `\n… ${e.more} ${t(["more characters", "个字符未显示"])}` : ""}</pre></div>)}</details>}
              {!c.edits.length && c.by !== "stack" && <p>{t(["Changed file:", "改动的文件："])} <code>{c.file}</code></p>}
              {c.with.length > 0 && <p>{t(["Made of:", "由这些合成："])} {c.with.map((id, i) => { const y = s.changes.find(q => q.id === id); return y ? <span key={id}>{i ? t([" and ", "，"]) : ""}<button type="button" className="evo-link" onClick={() => choose(id)}>{name(y)}</button></span> : null; })}</p>}
            </>
          )}
        </section>
        <section className="card evo-fail"><h2>{t(["Why the live version still fails", "现用版本为什么还会失败"])}</h2><ul className="evo-why">{s.causes.map(q => <li key={q.kind}><span>{CAUSE[q.kind] ? t(CAUSE[q.kind]) : q.kind}</span><i><b style={{ width: `${pct(q.n, causes)}%` }} /></i><em>{q.n}</em></li>)}</ul><p>{t([`${causes} failed practice runs, each cause found by experiment.`, `${causes} 次失败的练习，每个原因都由实验查出。`])}</p>
          {(W?.of || fast) && <p><b>{t(["Lane test:", "多通道测试："])}</b> {fast ? t([`${fast.per_second} tokens a second with ${fast.lanes} at once (${fast.model}).`, `同时 ${fast.lanes} 个请求，每秒 ${fast.per_second} 个词元（${fast.model}）。`]) : ""} {W?.of ? t([`Qwen4 got ${W.right} of ${W.of} right, ${W.runs_per_hour} runs an hour.`, `Qwen4 做对 ${W.right}/${W.of}，每小时 ${W.runs_per_hour} 次。`]) : ""}</p>}</section></div>
      </div>

      <div className="evo-low">
        <section className="card"><h2>{t(["What it learned", "它学到了什么"])}</h2><ul className="evo-learn">{ls.map(l => <li key={l.say} className={l.ok ? "ok" : "bad"}><b>{l.say}</b><span>{l.proof}</span></li>)}</ul></section>
      </div>
      <p className="evo-foot">{live ? t(["From the engine's record on the Mac,", "来自 Mac 上引擎的记录，"]) : t(["Saved copy of the engine's record. The next sync brings the current one.", "引擎记录的已存副本，下次同步会更新。"])} {when(at)}{desk?.engine?.running ? ` · ${t(["Working now", "正在工作"])}` : ""}</p>
    </div>
  );
}

function Pair({ g, t, name }: { g: Gate; t: (v: Two) => string; name?: string }) {
  return (
    <div className="evo-pair">{name && <b>{name}</b>}
      <span>{t(["Without", "没有它"])}</span><i><b style={{ width: `${pct(g.old, g.oldN)}%` }} /></i><em>{g.old}/{g.oldN}</em>
      <span>{t(["With", "有它"])}</span><i><b className={g.new > g.old ? "up" : g.new < g.old ? "down" : ""} style={{ width: `${pct(g.new, g.n)}%` }} /></i><em>{g.new}/{g.n}</em>
      {g.luck !== undefined && <small>{t([`Chance that this is luck: ${(g.luck * 100).toFixed(1)}%`, `纯属运气的可能：${(g.luck * 100).toFixed(1)}%`])}</small>}
      {g.newFalse !== undefined && <small>{t([`Wrong but called done: ${g.oldFalse} without, ${g.newFalse} with`, `做错却说完成：没有它 ${g.oldFalse} 次，有它 ${g.newFalse} 次`])}</small>}
    </div>
  );
}
