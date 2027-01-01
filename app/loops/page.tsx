"use client";
import { ChevronDown, ChevronRight, Pause, Play } from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { Fragment, useEffect, useMemo, useState } from "react";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { useBridge } from "@/components/useBridge";
import { useSync } from "@/components/useSync";
import { sync } from "@/lib/sync";
import { TASK, type Two } from "@/lib/tasks";

// The improvement loops: goals, every task that runs by itself, each run with date, time and result, what stays open and how old the sources are.
// Counted on the Mac by bridge/kh_loop_view.py. The copy in lib/loops.json is shown while the Mac is not connected.
type Goal = { ask: string; what: string; value: number | null; want: number; step?: number | null; state: string; missing: string[]; limit: string; say?: string; next: string; points: [number, number][] };
const FAULTS = ["every-fault-has-a-number", "nightly-job-in-the-framework", "knowledge-into-the-loop"];                // the asks of 2026-12-31 and 2027-01-01: bridge/kh_faults.py counts, bridge/asks.json says what is enough
type Task = { id: string; every: number; last: number | null; seconds?: number | null; result: string; next: number | null; week: number; today: number; on: boolean };
type Run = { at: number; task: string; id?: string; kind?: string; name: string; result?: string; text: string; gap?: number[] | null; seconds?: number | null; by?: string; ways?: { way: string; text: string; ok: boolean }[]; refs?: { text: string; file?: string; page?: string | number }[]; goals?: { what: string; before: number; after: number }[]; applied?: number; why?: string };
type Open = { name: string; kind: string; at: number; times: number; gap?: number[] | null; text: string; size: number };
type Clock = { source: string; feeds: string; as_of: string; until?: string | null; published?: string | null; read?: string | null; due?: string | null; state: string; note: string; files: number };
type View = { at: number; limit: number; limits: number[]; paused: boolean; off: boolean; today: number; every: number; next: number | null; waiting?: number | null; done_by?: number | null; count: Record<string, number>; goals: Goal[]; tasks: Task[]; runs: Run[]; open: Open[]; clock: Clock[]; moves?: { dod: string; year: string; asked: number; enacted: number | null; used: number | null; moved: number }[] };

const RESULT: Record<string, { name: Two; tone: string }> = {
  kept: { name: ["Kept", "留下"], tone: "var(--ok)" }, better: { name: ["Better", "变好"], tone: "var(--ok)" }, explained: { name: ["Explained", "已解释"], tone: "var(--acc2)" }, refused: { name: ["Refused", "拒绝"], tone: "var(--bad)" },
  "nothing found": { name: ["Nothing found", "没有找到"], tone: "var(--warn)" }, "no gain": { name: ["No gain", "没有收益"], tone: "var(--warn)" }, "taken back": { name: ["Taken back", "已撤回"], tone: "var(--bad)" }, stopped: { name: ["Stopped", "中断"], tone: "var(--bad)" },
  acted: { name: ["Acted", "已处理"], tone: "var(--mag)" }, done: { name: ["Done", "完成"], tone: "var(--ink)" }, running: { name: ["Running", "进行中"], tone: "var(--acc2)" },
};
// A short name for each goal. The full sentence, as code measures it, stands in the opened row.
const GOAL: [string, Two][] = [
  ["the graph of things is built again within 30 hours", ["The graph is built every day", "知识图谱在 30 小时内重建过"]],
  ["the last ten rounds ran without a failed step", ["Rounds without a failed step", "最近十轮没有步骤失败"]],
  ["no ticket of the engine waits longer than two days", ["The engine does not wait for an answer", "改进引擎的求助单没有超过两天"]],
  ["the engine sat an exam within two days", ["The engine works", "改进引擎两天内考过试"]],
  ["only code makes a new version of the code agent", ["Only code makes a new version", "只有代码改动才算新版本"]],
  ["collected papers that are in the index", ["Collected papers in the index", "已收集的文件进入检索库的比例"]],
  ["notes of the last seven days that may be used", ["Notes of the learner that may be used", "最近七天的笔记中可以使用的比例"]],
  ["USSGL, SFIS and reprogramming papers that the search can find", ["USSGL, SFIS and reprogramming papers in the search", "USSGL、SFIS 和资金调整文件能被检索到的比例"]],
  ["the right text among the first ten, 100 sealed questions", ["Exam of the search", "检索考试：正确段落排在前十的比例"]],
  ["the right text among the first ten, the same questions with the unclear ones written again", ["Exam of the search, clear questions only", "检索考试：只含表述清楚的问题"]],
  ["own missions that moved their goal by three points", ["Own missions that moved a goal", "自选任务中让目标上升三个百分点的比例"]],
  ["loops whose result was kept", ["Loops with a result that was kept", "结果被留下的循环比例"]],
  ["the half of the exam it never saw is as good as the other, luck counted", ["No real gap on the sealed half", "没见过的一半考题与另一半没有真实差距"]],
  ["no ticket of the bridge is open for more than three days", ["No old ticket", "没有超过三天未处理的工单"]],
  ["libraries, models and skills he asked for that are here", ["What he asked to install is here", "他要求安装的库、模型和技能都已装上"]],
  ["the newest code has a second copy", ["A second copy of the code", "最新代码有第二份副本"]],
  ["faults of the last audit that the framework had already seen by itself", ["Faults it saw before a person did", "上次审计的问题中系统自己早已发现的比例"]],
  ["nightly job: findings of its report", ["Nightly job: findings that are worked on", "夜班：报告里的问题已有人处理"]],
  ["nightly job: stages", ["Nightly job: stages in order", "夜班：正常的阶段"]],
  ["nightly job: notes", ["Nightly job: notes checked once, not twice", "夜班：笔记只检查一次，没有重复"]],
  ["nightly job: sources", ["Nightly job: sources that bring something", "夜班：能带回内容的来源"]],
  ["knowledge in use", ["Missions with a result that the learner's notes led to", "成果用到了学习笔记所指原文的任务比例"]],
  ["knowledge checked", ["Notes checked where missions need them", "任务用到的段落上，已核对出处的笔记比例"]],
  ["acting by itself", ["Findings of the night settled without a person", "夜班问题中无需人手、自行解决的比例"]],
  ["two papers that disagree about a budget line", ["Two papers disagree about a budget line: the reason is named", "两份文件对同一预算行说法不同：已说明原因"]],
  ["a month that moved in the SF 133", ["A month that moved in the SF 133: what happened", "SF 133 中某月异常变动：已说明发生了什么"]],
  ["a rule of the SF 133 that a report breaks", ["A report breaks a rule of the SF 133: the reason is named", "报告违反 SF 133 规则：已说明原因"]],
  ["SF 133 against File A", ["SF 133 against File A, every account and month", "SF 133 与 File A 逐账户逐月比对：差距已有原因"]],
  ["holes in an account and other practices", ["Holes in an account and other practices: answered", "账户中的缺口和其他做法：已有答案"]],
  ["every question that is not answered names its next test", ["Every open question names its next test", "每个未回答的问题都写明下一步检验"]],
  ["all weapon programs: DoD's own list", ["Weapon systems whose FY2027 money is within 5 percent of DoD's figure", "2027 财年金额与国防部数字相差 5% 以内的武器系统"]],
  ["DoD's own list: rows", ["Rows of DoD's pages that are equal in three years, or proved to be DoD's own difference", "国防部页面上三年都相等、或已证明是国防部书中自身差异的行"]],
  ["all lines: dollars", ["Dollars that stand on a named program", "归到具名项目的金额"]],
  ["SFIS and line of accounting", ["Accounting elements found, of the 17 that public sources hold", "公开来源能给出的 17 个会计要素中已找到的"]],
  ["confidence in obligated", ["Obligated dollars whose confidence is not Low", "已承付金额中可信度不是“低”的部分"]],
  ["PPBE, planning", ["Programs with a plan for FY2028 to FY2031", "有 2028 至 2031 财年计划的项目"]],
  ["PPBE, budget and execution", ["Programs with request, enacted, obligated and spent", "有申请、批准、承付和支出数字的项目"]],
  ["cost: dollars of weapon programs with a dated", ["Dollars with an official cost figure and its date", "有官方成本数字和日期的金额"]],
  ["cost: dollars of weapon programs with a total for", ["Dollars with an official total for the whole program", "有整个项目官方总成本的金额"]],
  ["cost: dollars of weapon programs with operating", ["Dollars with an operating and support cost", "有使用与保障成本的金额"]],
  ["does the method hold: figures", ["Test: figures right in a book it had not seen", "检验：没见过的一本书里算对的数字"]],
  ["does the method hold, harder", ["Harder test: learned from older books only", "更难的检验：只用更早的书来学习"]],
  ["cost: programs with a 2026 report", ["Programs whose contracts show price and ceiling", "合同列出价格和上限的项目"]],
  ["CVN 79", ["CVN 79: readers' questions answered with proof", "CVN 79：有证据回答的读者问题"]],
  ["F-35", ["F-35: readers' questions answered with proof", "F-35：有证据回答的读者问题"]],
  ["loops: the day's", ["The day's loops were run", "当天的循环已经跑完"]],
  ["loops: every finding", ["Findings kept with proof and reference", "留下的发现都有证据和出处"]],
  ["loops: open gaps", ["Known gaps that were tried", "已经试过的差距"]],
  ["time: sources", ["Sources with their dates", "写明日期的来源"]],
  ["time: the newest", ["Sources held in their newest edition", "手上是最新版本的来源"]],
];
const WAY: Record<string, string> = { "DoD's book against itself": "国防部的书与自身对照", "lists printed in the exhibit": "附表中按飞机列出的清单", "each kind of money apart": "把每种资金分开", "each kind of money apart, all accounts": "把每种资金分开，查所有账户", "one step": "只走一步", "the rule of the ships": "舰船的规则", "one group of the money alone": "只看一组资金", "another date": "另一个日期的数字", "GAO's pictures": "GAO 报告里的图片", "a sentence in an official paper": "官方文件里的一句话", "all years in DoD's budget books": "国防部预算书里的所有年份", "the reason why there is none": "为什么没有数字", "look on the disk": "在磁盘上找", "ask the publisher": "向发布方索取", "exam on four older books, then on two others": "先用四本旧书考，再用另外两本考", "the local model proposes, code tests": "本机模型提出，代码检验" };
const STATE: Record<string, Two> = { "Newest one held": ["Newest one held", "手上是最新的"], "A newer one should be out": ["A newer one should be out", "应该有更新的了"], "Not held": ["Not held", "还没有"] };
const YEARS: Two[] = [["FY2025", "2025 财年"], ["FY2026 regular", "2026 常规"], ["FY2026 mandatory", "2026 强制性"], ["FY2027 regular", "2027 常规"], ["FY2027 mandatory", "2027 强制性"]];
const pc = (v: number | null) => (v === null ? "" : `${Math.floor(v * 1000 + 1e-6) / 10}%`); // cut, not rounded: 99.96 is not 100
const amount = (v: number) => v.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export default function Loops() {
  const live = useBridge<View>("loops").data, read = useSync().snap?.at;
  const [seen, again] = useState(0), [saved, setSaved] = useState<View | null>(null), [zh, setZh] = useState(false), [ready, setReady] = useState(false);
  useEffect(() => { import("@/lib/loops.json").then(m => setSaved(m.default as unknown as View)); setZh(!!window.KH_TR?.zh); setReady(true); const look = () => again(n => n + 1); window.addEventListener("kh:lang", look); window.addEventListener("kh:zh", look); return () => { window.removeEventListener("kh:lang", look); window.removeEventListener("kh:zh", look); }; }, []);
  const V = live?.goals ? live : saved, onMac = !!live?.goals;
  const [task, setTask] = useState(""), [res, setRes] = useState(""), [open, setOpen] = useState(""), [goal, setGoal] = useState(""), [n, setN] = useState(25), [busy, setBusy] = useState(false), [said, setSaid] = useState("");
  const t = (v: Two) => v[zh ? 1 : 0], tr = (x: string) => (zh && x && seen >= 0 ? (window.KH_TR?.t(x) ?? x) : x), loc = zh ? "zh-CN" : "en-US";
  const name = (x: string) => (zh ? x.replace("procurement all services", "采购，所有军种").replace("research all services", "研发，所有军种").replace(/procurement (\d+)/, "采购，部门代码 $1").replace(/research (\d+)/, "研发，部门代码 $1").replace(": total cost", "：总成本") : x);
  const day = (x: number) => new Date(x * 1000).toLocaleDateString(loc, { month: "short", day: "numeric", year: "numeric" }), clock = (x: number) => new Date(x * 1000).toLocaleTimeString(loc, { hour: "numeric", minute: "2-digit" });
  const short = (x: number) => new Date(x * 1000).toLocaleDateString(loc, { month: "short", day: "numeric" });
  const long = (x: number) => new Date(x * 1000).toLocaleDateString(loc, { weekday: "long", month: "long", day: "numeric", year: "numeric" });
  const last = (s?: number | null) => (s == null ? "" : s < 90 ? t([`${s < 10 ? s.toFixed(1) : Math.round(s)} s`, `${s < 10 ? s.toFixed(1) : Math.round(s)} 秒`]) : s < 5400 ? t([`${Math.round(s / 60)} min`, `${Math.round(s / 60)} 分钟`]) : t([`${Math.round(s / 360) / 10} h`, `${Math.round(s / 360) / 10} 小时`]));
  const often = (x: Task) => (x.id === "loops" && V ? t([`${V.limit} a day, every ${last(x.every)}`, `每天 ${V.limit} 次，每 ${last(x.every)}一次`]) : x.id === "watch" ? t(["always on", "一直运行"]) : x.id === "missions" ? t(["about 4 a day", "每天约 4 次"]) : !x.every ? t(["when the Mac is free", "Mac 空闲时"]) : x.every >= 86400 ? t(["once a day", "每天一次"]) : t([`every ${last(x.every)}`, `每 ${last(x.every)}一次`]));
  const runs = useMemo(() => (V?.runs ?? []).filter(r => (!task || r.task === task) && (!res || r.result === res)), [V, task, res]);
  const kinds = useMemo(() => [...new Set((V?.runs ?? []).filter(r => !task || r.task === task).map(r => r.result ?? ""))].filter(Boolean), [V, task]);
  const goalName = (g: string) => { const x = GOAL.find(([k]) => g.startsWith(k)); return x ? t(x[1]) : tr(g); };
  const act = async (body: Record<string, unknown>, label: string, ok: Two) => {
    setBusy(true); setSaid("");
    try { await sync.push("owner", { op: "loops", ...body }, label); setSaid(t(ok)); } catch (e) { setSaid(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };
  if (!V) return <div className="page"><p>{t(["The loops are being read.", "正在读取循环记录。"])}</p></div>;
  const met = V.goals.filter(g => g.value !== null && g.value >= g.want).length, can = ready && sync.canRun(), systems = V.goals.find(g => g.what.startsWith("all weapon programs"));
  const shown = runs.slice(0, n); let before = "";
  return (
    <div className="page loops" data-en>
      <PageHeader section={t(["Self-improvement / Loops", "自我改进 / 循环"])} title={t(["Goal: 100 percent.", "目标：100%。"])} accent={t(["Loop by loop", "一轮一轮接近"])}
        description={<>{t(["Each loop measures, takes the largest gap, tries, tests and keeps only what is proved. Every run stands here with date, time, result and reference.", "每一轮先测量，挑最大的差距，尝试，检验，只留下有证据的。每次运行都写明日期、时间、结果和出处。"])} {t(["How the agent changes its own code:", "智能体怎样改动自己的代码："])} <Link href="/evolution" prefetch={false} className="text-link underline underline-offset-4">{t(["Evolution", "自我进化"])}</Link>. {onMac ? t(["Counted on the Mac,", "在 Mac 上统计，"]) : t(["This is the saved copy. The Mac is not connected. It was counted on", "这是存下来的副本，Mac 没有连接。统计于"])} {ready ? `${day(V.at)}, ${clock(V.at)}` : ""}.{onMac && ready && read ? ` ${t([`The next hourly sync is at ${clock(sync.next() / 1000)}. Sync now brings it at once.`, `下一次每小时同步在 ${clock(sync.next() / 1000)}，点“立即同步”马上更新。`])}` : ""}</>}
        meta={[[t(["Goals reached", "已达到的目标"]), `${met} / ${V.goals.length}`], [t(["Weapon systems", "武器系统"]), pc(systems?.value ?? null)], [t(["Loops so far", "累计循环"]), V.count.all], [t(["Kept or explained", "留下或已解释"]), V.count.kept + V.count.explained], [t(["Refused or no find", "拒绝或没有找到"]), V.count.refused + V.count.nothing + V.count.back], [t(["Gaps waiting", "等着试的差距"]), V.waiting ?? 0]]} />

      <section className="card loops-set" aria-label={t(["How many loops a day", "每天多少轮"])}>
        <b>{t(["Loops a day", "每天循环次数"])}</b>
        <span role="group">{V.limits.map(x => <button type="button" key={x} className="btn" aria-pressed={V.limit === x} disabled={!can || busy} onClick={() => act({ limit: x }, `Loops: ${x} a day`, [`From now on ${x} loops a day.`, `从现在起每天 ${x} 轮。`])}>{x}</button>)}</span>
        <button type="button" className="btn btn-ask" disabled={!can || busy} onClick={() => act({ now: true }, "Loops: one now", ["One loop starts now. A small one takes a minute, one with a rebuild up to twenty. Press Sync now to see its result.", "现在开始一轮。小的约一分钟，要重建数据表的最多二十分钟。点“立即同步”查看结果。"])}><Play size={13} />{t(["Run one now", "现在跑一轮"])}</button>
        <button type="button" className="btn" disabled={!can || busy} onClick={() => act({ paused: !V.paused }, V.paused ? "Loops: go on" : "Loops: pause", V.paused ? ["The loops go on.", "循环继续。"] : ["The loops are paused.", "循环已暂停。"])}>{V.paused ? <Play size={13} /> : <Pause size={13} />}{V.paused ? t(["Go on", "继续"]) : t(["Pause", "暂停"])}</button>
        <p>{V.off ? t(["The conductor is switched off, so nothing runs.", "总开关已关闭，什么都不运行。"]) : V.paused ? t(["Paused.", "已暂停。"]) : <>{t([`${V.today} today.`, `今天 ${V.today} 轮。`])} {V.next && ready ? t([`Next: ${day(V.next)}, ${clock(V.next)}.`, `下一轮：${day(V.next)} ${clock(V.next)}。`]) : ""} {V.done_by && ready ? t([`At this pace every known gap has been tried by ${day(V.done_by)}.`, `按这个速度，已知的差距到 ${day(V.done_by)} 都会试过一遍。`]) : ""}</>}</p>
        {(said || !can) && <p role="status"><b>{said || t(["The Mac is not connected, so the settings cannot be changed now.", "Mac 没有连接，现在不能更改设置。"])}</b></p>}
      </section>

      <Panel label={t(["Goals", "目标"])} code={t(["Measured by code after every loop that changed something", "每一轮有改动后都用代码测量"])} flush>
        {[false, true].map(f => { const G = V.goals.filter(g => FAULTS.includes(g.ask) === f); return G.length ? <Fragment key={String(f)}>
        {f && <p className="border-b border-line p-3 text-sm"><b>{t(["Each fault that an audit found has a number of its own.", "每次审计发现的问题都有自己的数字。"])}</b> {t(["It is counted every day, so a fault that comes back is seen that day. “Faults it saw before a person did” is the real score of self-improvement.", "每天统计，问题再出现当天就能看到。“系统自己早已发现的比例”是自我改进的真正分数。"])}</p>}
        <ul className="loops-goals">
          {G.map(g => {
            const v = g.value ?? 0, ok = g.value !== null && g.value >= g.want, k = g.ask + g.what, up = g.points.length > 1 ? v - g.points[0][1] : 0;
            return (
              <li key={k}>
                <button type="button" aria-expanded={goal === k} onClick={() => setGoal(goal === k ? "" : k)}>
                  {goal === k ? <ChevronDown size={15} /> : <ChevronRight size={15} />}<span>{goalName(g.what)}</span>
                  <i aria-hidden><b style={{ width: `${Math.min(100, v * 100)}%`, background: ok ? "var(--ok)" : "var(--acc2)" }} /></i>
                  <em>{g.value === null ? t(["not measured", "未测量"]) : pc(g.value)}</em><small>{ok ? t(["reached", "已达到"]) : Math.abs(up) >= .001 ? t([`${up > 0 ? "+" : ""}${(up * 100).toFixed(1)} points since ${ready ? short(g.points[0][0]) : ""}`, `自 ${ready ? short(g.points[0][0]) : ""} 起 ${up > 0 ? "+" : ""}${(up * 100).toFixed(1)} 点`]) : t(["open", "未达到"])}</small>
                </button>
                {goal === k && <div className="loops-more"><p>{t(["What code measures:", "代码测量的内容："])} {tr(g.what)}.{f ? t([` Enough: ${pc(g.want)}.`, ` 达标线：${pc(g.want)}。`]) : ""}</p>{g.say && <p><b>{t(["Counted:", "统计："])}</b> {tr(g.say)}</p>}{g.missing.length > 0 && <p><b>{t(["Missing first:", "首先缺少："])}</b> {g.missing.map(m => name(m)).join("; ")}</p>}{g.limit && <p>{tr(g.limit)}</p>}{g.next && <p><b>{t(["Next way:", "下一个办法："])}</b> {tr(g.next)}</p>}
                  {g.points.length > 1 && <p><b>{t(["History:", "历史："])}</b> {g.points.slice(-8).map(([a, b]) => `${ready ? `${day(a)} ${clock(a)}` : ""}: ${pc(b)}`).join(" · ")}</p>}</div>}
              </li>
            );
          })}
        </ul></Fragment> : null; })}
      </Panel>

      <Panel label={t(["Tasks that improve it by themselves", "自己运行的改进任务"])} code={t(["How often, last run, result, next run, end", "频率、上次运行、结果、下次运行、结束"])} actions={<Link href={"/schedule" as Route} prefetch={false} className="btn">{t(["Everything the Mac runs, hour by hour", "Mac 运行的全部任务，按小时"])}</Link>} flush>
        <div className="overflow-x-auto"><table className="tb min-w-[980px]">
          <thead><tr>{([["Task", "任务"], ["How often", "频率"], ["Last run", "上次运行"], ["It took", "用时"], ["Result", "结果"], ["Next run", "下次运行"], ["7 days", "7 天内"], ["Ends", "结束"]] as Two[]).map(h => <th key={h[0]}>{t(h)}</th>)}</tr></thead>
          <tbody>{V.tasks.map(x => {
            const k = TASK[x.id] ?? { name: [x.id, x.id] as Two, what: ["", ""] as Two, end: ["", ""] as Two };
            return (
              <tr key={x.id}>
                <td className="min-w-[230px]"><button type="button" className="loops-link" onClick={() => { setTask(x.id); setRes(""); setN(25); document.getElementById("runs")?.scrollIntoView({ behavior: "smooth" }); }}>{t(k.name)}</button><div>{t(k.what)}</div></td>
                <td className="whitespace-nowrap">{often(x)}</td><td className="whitespace-nowrap">{x.last && ready ? <>{day(x.last)}<br />{clock(x.last)}</> : t(["not yet", "还没有"])}</td><td className="whitespace-nowrap">{last(x.seconds)}</td>
                <td className="min-w-[260px]">{tr(x.result.slice(0, 190))}{x.result.length > 190 ? "…" : ""}</td>
                <td className="whitespace-nowrap">{!x.on ? <b className="text-bad">{t(["off", "已关闭"])}</b> : x.next && ready ? (x.next < V.at ? t(["due now", "现在就该运行"]) : <>{day(x.next)}<br />{clock(x.next)}</>) : t(["when free", "空闲时"])}</td><td className="num-cell">{x.week}</td>
                <td className="min-w-[130px]">{t(k.end)}</td>
              </tr>
            );
          })}</tbody>
        </table></div>
      </Panel>

      <div id="runs" className="scroll-mt-24"><Panel label={t(["Every run", "每次运行"])} code={t([`${runs.length} shown, newest first. Open one to see what was tried.`, `共 ${runs.length} 次，最新的在前。点开可看试过什么。`])} flush>
        <div className="flex flex-wrap gap-2 border-b border-line p-3" role="group">
          <button type="button" className="btn" aria-pressed={!task} onClick={() => { setTask(""); setRes(""); setN(25); }}>{t(["All tasks", "所有任务"])}</button>
          {V.tasks.filter(x => V.runs.some(r => r.task === x.id)).map(x => <button type="button" key={x.id} className="btn" aria-pressed={task === x.id} onClick={() => { setTask(task === x.id ? "" : x.id); setRes(""); setN(25); }}>{t(TASK[x.id]?.name ?? [x.id, x.id])}</button>)}
        </div>
        <div className="flex flex-wrap gap-2 border-b border-line p-3" role="group">
          <button type="button" className="btn" aria-pressed={!res} onClick={() => { setRes(""); setN(25); }}>{t(["Every result", "所有结果"])}</button>
          {kinds.map(k => <button type="button" key={k} className="btn" aria-pressed={res === k} onClick={() => { setRes(res === k ? "" : k); setN(25); }}><Mark k={k} t={t} /> {V.runs.filter(r => (!task || r.task === task) && r.result === k).length}</button>)}
        </div>
        <div className="overflow-x-auto"><table className="tb sm:min-w-[860px]">
          <thead><tr>{([["Time", "时间"], ["Task", "任务"], ["What", "内容"], ["Result", "结果"], ["It took", "用时"]] as Two[]).map((h, i) => <th key={h[0]} className={i === 1 || i === 4 ? "hidden sm:table-cell" : ""}>{t(h)}</th>)}</tr></thead>
          <tbody>{shown.map((r, i) => {
            const k = `${r.task}-${r.id ?? r.at}-${i}`, d = ready ? long(r.at) : "", head = d !== before; before = d; const all = head ? runs.filter(q => long(q.at) === d) : [];
            return (
              <Fragment key={k}>
                {head && d && <tr className="loops-day"><td colSpan={5}><b>{d}</b> {t([`${all.length} runs, ${all.filter(q => q.result === "kept" || q.result === "better").length} kept or better`, `${all.length} 次运行，${all.filter(q => q.result === "kept" || q.result === "better").length} 次留下或变好`])}</td></tr>}
                <tr className="cursor-pointer" onClick={() => setOpen(open === k ? "" : k)}>
                  <td className="whitespace-nowrap">{ready ? clock(r.at) : ""}{r.id && <div><code>{r.id}</code></div>}</td><td className="hidden whitespace-nowrap sm:table-cell">{t(TASK[r.task]?.name ?? [r.task, r.task])}</td>
                  <td><button type="button" className="loops-link" aria-expanded={open === k}>{r.task === "loops" ? name(r.name) : tr(r.name)}</button><div>{tr(r.text.slice(0, open === k ? 600 : 210))}{open !== k && r.text.length > 210 ? "…" : ""}</div></td>
                  <td className="whitespace-nowrap"><Mark k={r.result ?? ""} t={t} /></td><td className="hidden whitespace-nowrap sm:table-cell">{last(r.seconds)}</td>
                </tr>
                {open === k && (r.ways?.length || r.refs?.length || r.gap?.length === 5) ? <tr><td colSpan={5}><div className="loops-more">
                  {r.gap?.length === 5 && <Gap g={r.gap} t={t} />}
                  {!!r.ways?.length && <><h3>{t(["What was tried", "试过的办法"])}</h3><ol>{r.ways.map((w, j) => <li key={j}><b style={{ color: w.ok ? "var(--ok)" : "var(--ink)" }}>{zh ? (WAY[w.way] ?? w.way) : w.way}{w.ok ? t([" (this one)", "（用这个）"]) : ""}:</b> {tr(w.text)}</li>)}</ol></>}
                  {!!r.refs?.length && <><h3>{t(["Where it stands", "出处"])}</h3><ul>{r.refs.map((q, j) => <li key={j}>{q.text}{q.file ? <> <code>{q.file}</code></> : null}</li>)}</ul></>}
                  {!!r.goals?.length && <><h3>{t(["Goals after it was applied", "应用以后的目标"])}</h3><ul>{r.goals.map((q, j) => <li key={j}>{goalName(q.what)}: {pc(q.before)} → <b>{pc(q.after)}</b></li>)}</ul><p>{t(["Together with the other loops of the same build.", "与同一次生成中的其他循环合计。"])}</p></>}
                  {r.why && <p><b>{tr(r.why)}</b></p>}{r.by && <p>{t(["Run by:", "运行者："])} {tr(r.by)}</p>}
                </div></td></tr> : null}
              </Fragment>
            );
          })}</tbody>
        </table></div>
        {runs.length > n && <div className="p-3"><button type="button" className="btn" onClick={() => setN(n + 50)}>{t([`Show 50 more of ${runs.length - n}`, `再显示 50 次，还有 ${runs.length - n} 次`])}</button></div>}
      </Panel></div>

      <Panel label={t(["Still open", "仍未解决"])} code={t([`${V.open.length} gaps were tried and stay open. They are tried again when a number, a paper or a way changes.`, `${V.open.length} 个差距试过后仍未解决。数字、文件或办法有变化时会再试。`])} flush>
        <div className="overflow-x-auto"><table className="tb sm:min-w-[820px]">
          <thead><tr>{([["Gap", "差距"], ["Open amount, $ million", "未解释金额，百万美元"], ["Why it stays open", "为什么还没解决"], ["Tried", "试过"]] as Two[]).map(h => <th key={h[0]}>{t(h)}</th>)}</tr></thead>
          <tbody>{V.open.map(x => <tr key={x.name + x.kind}><td className="min-w-[150px] font-semibold">{name(x.name)}</td><td className="min-w-[190px]">{x.gap?.length === 5 ? <Gap g={x.gap} t={t} small /> : ""}</td><td>{tr(x.text)}</td><td className="whitespace-nowrap">{x.times}×{ready ? <div>{day(x.at)}</div> : null}</td></tr>)}</tbody>
        </table></div>
      </Panel>

      <Panel label={t(["How old the sources are", "来源的日期"])} code={t(["A number without its date is not a fact", "没有日期的数字不是事实"])} flush>
        <div className="overflow-x-auto"><table className="tb min-w-[980px]">
          <thead><tr>{([["Source", "来源"], ["It speaks of", "说的是哪一段时间"], ["Covers until", "数据截止"], ["Published", "发布"], ["Read here", "读入"], ["Next one due", "下一版预计"], ["State", "状态"], ["Mind this", "注意"]] as Two[]).map(h => <th key={h[0]}>{t(h)}</th>)}</tr></thead>
          <tbody>{V.clock.map(c => <tr key={c.source}><td className="min-w-[170px]"><b>{tr(c.source)}</b><div>{c.files > 1 ? t([`${c.files} files`, `${c.files} 个文件`]) : ""}</div></td><td className="min-w-[150px]">{tr(c.as_of)}</td><td className="whitespace-nowrap">{c.until ?? ""}</td><td className="whitespace-nowrap">{c.published ?? ""}</td><td className="whitespace-nowrap">{c.read ?? ""}</td><td className="whitespace-nowrap">{c.due ?? ""}</td>
            <td className="min-w-[130px] font-semibold" style={{ color: c.state === "Newest one held" ? "var(--ok)" : "var(--bad)" }}>{t(STATE[c.state] ?? [c.state, c.state])}</td><td className="min-w-[260px]">{tr(c.note)}</td></tr>)}</tbody>
        </table></div>
      </Panel>

      {!!V.moves?.length && <Panel label={t(["The same year in three books", "同一年在三本书里"])} code={t(["$ million, as DoD's pages print it. A year is asked for, then enacted, then used. A page can also change what it counts.", "百万美元，按国防部页面所印。同一年先是申请，然后批准，最后是实际使用。页面统计的范围也可能改变。"])} flush>
        <div className="overflow-x-auto"><table className="tb sm:min-w-[640px]">
          <thead><tr>{([["System", "系统"], ["Year", "年份"], ["Asked for", "申请"], ["Enacted", "批准"], ["Used", "使用"], ["Change", "变化"]] as Two[]).map((h, i) => <th key={h[0]} className={i > 1 ? "loops-right" : ""}>{t(h)}</th>)}</tr></thead>
          <tbody>{V.moves.map(m => <tr key={m.dod + m.year}><td className="font-semibold">{m.dod}</td><td className="whitespace-nowrap">{m.year}</td><td className="loops-right">{amount(m.asked)}</td><td className="loops-right">{m.enacted == null ? "" : amount(m.enacted)}</td><td className="loops-right">{m.used == null ? t(["not yet", "还没有"]) : amount(m.used)}</td><td className="loops-right"><b>{m.moved > 0 ? "+" : ""}{m.moved.toFixed(1)}%</b></td></tr>)}</tbody>
        </table></div>
      </Panel>}
    </div>
  );
}

function Mark({ k, t }: { k: string; t: (v: Two) => string }) {
  const r = RESULT[k];
  return <span className="inline-flex items-center gap-2 font-semibold"><i aria-hidden className="size-[9px] shrink-0 rounded-full" style={{ background: r?.tone ?? "var(--ink)" }} />{r ? t(r.name) : k}</span>;
}

// What stays open in each kind of money, in millions of dollars. Zero is left out.
function Gap({ g, t, small }: { g: number[]; t: (v: Two) => string; small?: boolean }) {
  const x = g.map((v, i) => [v, i] as const).filter(([v]) => Math.abs(v) >= .05);
  return <div className={small ? "" : "mb-2"}>{!small && <h3>{t(["Open before this loop, $ million", "这一轮之前未解释的金额，百万美元"])}</h3>}{x.length ? x.map(([v, i]) => <div key={i} className="flex justify-between gap-4 whitespace-nowrap" style={{ maxWidth: 260 }}><span>{t(YEARS[i])}</span><b>{amount(v)}</b></div>) : <span>{t(["Every kind of money agrees. Only the printed total differs.", "每种资金都相等，只有印出的合计不同。"])}</span>}</div>;
}
