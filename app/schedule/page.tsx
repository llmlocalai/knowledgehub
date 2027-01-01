"use client";
import { ChevronDown, ChevronRight } from "lucide-react";
import type { Route } from "next";
import Link from "next/link";
import { Fragment, useEffect, useState } from "react";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { useBridge } from "@/components/useBridge";
import { sync } from "@/lib/sync";
import { DOES, PART, PROGRAM, STAGE, STEP, TASK, type Two, WHEN } from "@/lib/tasks";

// Every task this Mac runs: by day, by hour, with the last run, the next run and what does not work.
// Counted on the Mac by bridge/kh_tasks.py, brought by the hourly sync or Sync now. The copy in lib/schedule.json is shown while the Mac is not connected.
type Group = { id: string; today: number; yesterday: number; week: number; hand: [number, number]; work: [number, number]; kinds: [string, number, number][]; last: number | null; next: number | null; on: boolean; result: string; state?: string; since?: number | null };
type Timed = { id: string; cal: [number, number, number][]; every?: number | null; last: number | null; ok: boolean | null; say: Two | null; good: number | null; next: number | null; missed: boolean; running: boolean; off?: boolean };
type Report = { at: number; findings: { id: string; text: string; zh: string; since: string; work?: { state: string; move: string; at: number } | null }[]; gone: { id: string; text: string; zh: string }[]; stages: { id: string; ok: boolean; text: string; zh: string }[]; days: { d: string; n: number; bad: number; files: number }[] };
type View = {
  report?: Report | null;
  at: number; making?: boolean; days: { d: string; n: number; hand: number; calls: number; learner: number }[]; hours: Record<string, Record<string, number[]>>; groups: Group[]; timed: Timed[]; always: { id: string; port: string; up: boolean | null; off?: boolean }[];
  night: { at?: number; mode?: string; end?: { at: number; ok: boolean } | null; steps: { n: number; name: string; ok: boolean; min: number }[] }; week: number; problems: { id: string; at: number | null; good?: number | null; say: Two }[];
};
const sum = (x: number[]) => x.reduce((a, b) => a + b, 0), HOURS = Array.from({ length: 24 }, (_, i) => i);
const WEEKDAY: Two[] = [["Sunday", "周日"], ["Monday", "周一"], ["Tuesday", "周二"], ["Wednesday", "周三"], ["Thursday", "周四"], ["Friday", "周五"], ["Saturday", "周六"]];

export default function Schedule() {
  const live = useBridge<View>("schedule").data;
  const [seen, again] = useState(0), [saved, setSaved] = useState<View | null>(null), [zh, setZh] = useState(false), [ready, setReady] = useState(false), [pick, setPick] = useState(""), [open, setOpen] = useState("");
  useEffect(() => { import("@/lib/schedule.json").then(m => setSaved(m.default as unknown as View)); setZh(!!window.KH_TR?.zh); setReady(true); const look = () => again(n => n + 1); window.addEventListener("kh:lang", look); window.addEventListener("kh:zh", look); return () => { window.removeEventListener("kh:lang", look); window.removeEventListener("kh:zh", look); }; }, []);
  const V = live?.days ? live : saved, onMac = !!live?.days, t = (v: Two) => v[zh ? 1 : 0], tr = (x: string) => (zh && x && seen >= 0 ? (window.KH_TR?.t(x) ?? x) : x), loc = zh ? "zh-CN" : "en-US";
  const num = (n: number) => n.toLocaleString("en-US"), clock = (x: number) => new Date(x * 1000).toLocaleTimeString(loc, { hour: "numeric", minute: "2-digit" }), date = (x: number) => new Date(x * 1000).toLocaleDateString(loc, { month: "short", day: "numeric" });
  const of = (d: string) => new Date(`${d}T12:00:00`), long = (d: string) => of(d).toLocaleDateString(loc, { weekday: "long", month: "long", day: "numeric" });
  const when = (x: number | null) => (x && ready ? <>{date(x)}<br />{clock(x)}</> : "");
  const hour = (h: number) => (zh ? `${h}点` : `${h % 12 || 12}${h < 12 ? "a" : "p"}`), took = (s: number) => (s < 60 ? "" : s < 5400 ? t([`${Math.round(s / 60)} min`, `${Math.round(s / 60)} 分钟`]) : t([`${(s / 3600).toFixed(1)} h`, `${(s / 3600).toFixed(1)} 小时`]));
  const name = (id: string) => t(PROGRAM[id]?.name ?? TASK[id]?.name ?? [id, id]);
  if (!V) return <div className="page"><p>{t(["The count is being read.", "正在读取统计。"])}</p></div>;
  const today = V.days[V.days.length - 1], before = V.days[V.days.length - 2], day = V.days.find(x => x.d === pick) ?? before, H = V.hours[day.d] ?? {}, all = HOURS.map(h => sum(V.groups.map(g => H[g.id]?.[h] ?? 0))), calls = H.calls ?? [];
  const yAll = HOURS.map(h => sum(V.groups.map(g => V.hours[before.d]?.[g.id]?.[h] ?? 0))), peak = Math.max(...yAll), most = Math.max(...V.days.map(x => x.n), 1), isToday = day.d === today.d, nowHour = new Date(V.at * 1000).getHours();
  const on = V.always.filter(x => !x.off), off = V.always.filter(x => x.off);
  const RP = V.report, both = (x: { text: string; zh: string }) => (zh ? x.zh || tr(x.text) : x.text), top = Math.max(1, ...(RP?.days ?? []).map(x => x.n));
  const due = (x: { cal: [number, number, number][]; every?: number | null }) => (x.every ? t([`Every ${x.every / 60} minutes`, `每 ${x.every / 60} 分钟`]) : x.cal.map(([w, h, m]) => { const a = new Date(2026, 0, 1, h, m).toLocaleTimeString(loc, { hour: "numeric", minute: "2-digit" }); return w < 0 ? t([`Daily ${a}`, `每天 ${a}`]) : `${t(WEEKDAY[w % 7])} ${a}`; }).join(", "));
  return (
    <div className="page sched" data-en>
      <PageHeader section={t(["System / Mac schedule", "系统 / Mac 日程"])} title={t(["Every task on this Mac.", "这台 Mac 的全部任务。"])} accent={t(["Hour by hour", "按小时看"])}
        description={<>{t(["A task is one piece of work that starts and ends. Health checks and calls to the models are counted apart.", "一个任务是一件有开始有结束的工作。健康检查和模型调用另外统计。"])} {live?.making ? t(["The Mac is counting two weeks of records for the first time. Press Sync now in a minute.", "Mac 正在第一次统计两周的记录，请一分钟后点“立即同步”。"]) : onMac ? t(["Counted on the Mac,", "在 Mac 上统计，"]) : t(["This is the saved copy. The Mac is not connected. It was counted on", "这是存下来的副本，Mac 没有连接。统计于"])} {!live?.making && ready ? `${date(V.at)}, ${clock(V.at)}.` : ""}{onMac && ready ? ` ${t([`The next hourly sync is at ${clock(sync.next() / 1000)}. Sync now brings it at once.`, `下一次每小时同步在 ${clock(sync.next() / 1000)}，点“立即同步”马上更新。`])}` : ""}</>}
        meta={[[t(["Today so far", "今天到现在"]), num(today.n)], [t(["Yesterday", "昨天"]), num(before.n)], [t(["An hour, yesterday", "昨天平均每小时"]), Math.round(before.n / 24)], [t(["Busiest hour, yesterday", "昨天最忙的一小时"]), `${hour(yAll.indexOf(peak))}: ${peak}`], [t(["Model calls, yesterday", "昨天的模型调用"]), num(before.calls)], [t(["Does not work", "有问题"]), <span key="p" className={V.problems.length ? "text-bad" : "text-ok"}>{V.problems.length}</span>]]} />

      {V.problems.length > 0 && <Panel label={t(["Does not work now", "现在有问题的"])} status="bad" code={t(["Found by rule at every count", "每次统计时按规则找出"])} flush>
        <ul className="sched-bad">{V.problems.map(p => <li key={p.id}><b>{name(p.id)}</b><span>{t(p.say)}{p.good && ready ? ` ${t([`It worked last on ${date(p.good)}, ${clock(p.good)}.`, `上一次成功是 ${date(p.good)} ${clock(p.good)}。`])}` : ""}</span><small>{p.at && ready ? `${t(["since", "自"])} ${date(p.at)}, ${clock(p.at)}` : ""}</small></li>)}</ul>
      </Panel>}

      <Panel label={t(["Hour by hour", "按小时"])} code={t(["Press a day to see its hours", "点一天看每个小时"])} flush>
        <div className="sched-days" role="group" aria-label={t(["Day", "日期"])}>{V.days.map(x => <button type="button" key={x.d} aria-pressed={x.d === day.d} onClick={() => setPick(x.d)} title={long(x.d)}><i aria-hidden><b style={{ height: `${Math.max(2, (100 * x.n) / most)}%` }} /></i><em>{x.n}</em><small>{ready ? of(x.d).toLocaleDateString(loc, { month: "numeric", day: "numeric" }) : x.d.slice(5)}</small></button>)}</div>
        <p className="sched-say"><b>{ready ? long(day.d) : day.d}</b> {t([`${num(day.n)} tasks${isToday ? " so far" : `, ${Math.round(day.n / 24)} an hour`}. ${day.hand ? `You or Claude started ${day.hand} of them, the Mac did the rest by itself.` : "The Mac started all of them by itself."} ${num(day.calls)} calls to the models. The learner worked ${took(day.learner) || "less than a minute"}.`, `${num(day.n)} 个任务${isToday ? "（到现在）" : `，平均每小时 ${Math.round(day.n / 24)} 个`}。${day.hand ? `其中 ${day.hand} 个由你或 Claude 启动，其余都是 Mac 自己启动的。` : "全部由 Mac 自己启动。"}调用模型 ${num(day.calls)} 次。学习程序工作了 ${took(day.learner) || "不到一分钟"}。`])}</p>
        <div className="overflow-x-auto"><table className="sched-grid">
          <thead><tr><th scope="col">{t(["Task", "任务"])}</th>{HOURS.map(h => <th scope="col" key={h} className={isToday && h === nowHour ? "now" : ""}>{hour(h)}</th>)}<th scope="col">{t(["Day", "全天"])}</th></tr></thead>
          <tbody>
            <tr className="all"><th scope="row">{t(["All tasks", "全部任务"])}</th>{all.map((v, h) => <td key={h}>{isToday && h > nowHour ? "" : v}</td>)}<td>{sum(all)}</td></tr>
            {V.groups.filter(g => sum(H[g.id] ?? []) > 0).map(g => <tr key={g.id}><th scope="row">{name(g.id)}</th>{(H[g.id] ?? []).map((v, h) => <td key={h} style={v ? { background: `color-mix(in srgb, var(--acc2) ${Math.min(100, 16 + v * 5)}%, var(--pan))`, color: v > 12 ? "var(--on)" : undefined } : undefined}>{v || ""}</td>)}<td>{sum(H[g.id] ?? [])}</td></tr>)}
            <tr className="calls"><th scope="row">{t(["Calls to the models", "模型调用"])}</th>{HOURS.map(h => <td key={h}>{calls[h] ? (calls[h] > 999 ? `${(calls[h] / 1000).toFixed(calls[h] > 9999 ? 0 : 1)}k` : calls[h]) : ""}</td>)}<td>{(day.calls / 1000).toFixed(1)}k</td></tr>
          </tbody>
        </table></div>
      </Panel>

      <Panel label={t(["What it does", "它做什么"])} code={t(["Open a task to see what it is made of", "点开一个任务看它包括什么"])} flush>
        <div className="overflow-x-auto"><table className="tb min-w-[1020px]">
          <thead><tr>{([["Task", "任务"], ["When", "什么时候"], ["Yesterday", "昨天"], ["Today", "今天"], [`Average of ${V.week} days`, `${V.week} 天平均`], ["Time of work, yesterday", "昨天工作时间"], ["Last run", "上次运行"], ["Next run", "下次运行"]] as Two[]).map((h, i) => <th key={h[0]} className={i > 1 && i < 6 ? "loops-right" : ""}>{t(h)}</th>)}</tr></thead>
          <tbody>{V.groups.map(g => {
            const k = TASK[g.id], o = open === g.id;
            return (
              <Fragment key={g.id}>
                <tr className="cursor-pointer" onClick={() => setOpen(o ? "" : g.id)}>
                  <td className="min-w-[250px]"><button type="button" className="loops-link inline-flex items-center gap-1" aria-expanded={o}>{o ? <ChevronDown size={14} /> : <ChevronRight size={14} />}{name(g.id)}</button><div>{k ? t(k.what) : ""}</div></td>
                  <td className="min-w-[170px]">{t(WHEN[g.id] ?? ["", ""])}</td><td className="loops-right font-semibold">{g.yesterday}{g.hand[0] ? <div className="font-normal">{t([`${g.hand[0]} by hand`, `${g.hand[0]} 个手动`])}</div> : null}</td><td className="loops-right font-semibold">{g.today}</td><td className="loops-right">{g.week}</td><td className="loops-right whitespace-nowrap">{took(g.work[0])}</td>
                  <td className="whitespace-nowrap">{when(g.last)}</td>
                  <td className="whitespace-nowrap">{!g.on ? <b className="text-bad">{t(["off", "已关闭"])}</b> : g.state === "stands aside" ? <b className="text-bad">{t(["waits for the models", "在等模型"])}</b> : g.next && ready ? (g.next < V.at ? t(["due now", "现在就该运行"]) : when(g.next)) : ""}</td>
                </tr>
                {o && <tr><td colSpan={8}><div className="loops-more">
                  {g.id === "night" ? <p>{t([`Its ${V.night.steps.length} steps stand below, under The last night shift.`, `它的 ${V.night.steps.length} 个步骤在下面“最近一次夜班”里。`])}</p> : g.kinds.length > 0 && <table className="sched-parts"><thead><tr><th>{t(["Made of", "包括"])}</th><th>{t(["Yesterday", "昨天"])}</th><th>{t(["Today", "今天"])}</th></tr></thead><tbody>{g.kinds.map(([p, a, b]) => <tr key={p}><td>{t(PROGRAM[p]?.name ?? PART[p] ?? [p, p])}</td><td>{a}</td><td>{b}</td></tr>)}</tbody></table>}
                  {g.result && <p><b>{t(["Last result:", "上次结果："])}</b> {tr(g.result)}</p>}
                  {["loops", "asks", "mind", "ideas", "follow", "missions", "scout", "news", "watch"].includes(g.id) && <p><Link href={"/loops" as Route} prefetch={false} className="text-link underline underline-offset-4">{t(["Every run with its result stands on the page Loops", "每次运行和结果都在“改进循环”页"])}</Link></p>}
                  {g.id === "engine" && <p><Link href={"/evolution" as Route} prefetch={false} className="text-link underline underline-offset-4">{t(["Its changes stand on the page Evolution", "它的改动在“自我进化”页"])}</Link></p>}
                </div></td></tr>}
              </Fragment>
            );
          })}</tbody>
        </table></div>
      </Panel>

      <Panel label={t(["Programs with a fixed time", "定时程序"])} code={t(["Started by macOS", "由 macOS 启动"])} flush>
        <div className="overflow-x-auto"><table className="tb min-w-[860px]">
          <thead><tr>{([["Program", "程序"], ["When", "什么时候"], ["Last run", "上次运行"], ["Result", "结果"], ["Next run", "下次运行"]] as Two[]).map(h => <th key={h[0]}>{t(h)}</th>)}</tr></thead>
          <tbody>{V.timed.map(x => <tr key={x.id}><td className="min-w-[230px]"><b>{name(x.id)}</b><div>{t(PROGRAM[x.id]?.what ?? ["", ""])}</div></td><td className="min-w-[130px]">{due(x)}</td><td className="whitespace-nowrap">{when(x.last)}</td>
            <td className="min-w-[260px]">{x.running ? <b className="text-link">{t(["Running now. ", "正在运行。"])}</b> : x.missed ? <b className="text-bad">{t(["Did not run last time. ", "上次没有运行。"])}</b> : x.ok === null ? "" : <b className={x.ok ? "text-ok" : "text-bad"}>{x.ok ? t(["Worked. ", "成功。"]) : t(["Failed. ", "失败。"])}</b>}{x.say ? t(x.say) : ""}</td><td className="whitespace-nowrap">{x.off ? t(["switched off", "已关闭"]) : when(x.next)}</td></tr>)}</tbody>
        </table></div>
      </Panel>

      {V.night.steps.length > 0 && <Panel label={t(["The last night shift", "最近一次夜班"])} code={ready && V.night.at ? `${date(V.night.at)}, ${clock(V.night.at)}${V.night.end ? ` ${t(["to", "到"])} ${clock(V.night.end.at)}` : ""}` : ""} flush>
        <ol className="sched-night">{V.night.steps.map((s, i) => <li key={`${s.name}-${i}`}><i aria-hidden style={{ background: s.ok ? "var(--ok)" : "var(--bad)" }} /><span>{t(STEP[s.name] ?? [s.name, s.name])}</span><small>{s.ok ? "" : `${t(["error", "出错"])} · `}{s.min >= 1 ? t([`${Math.round(s.min)} min`, `${Math.round(s.min)} 分钟`]) : t(["under 1 min", "不到 1 分钟"])}</small></li>)}</ol>
      </Panel>}

      {RP && <Panel label={t(["What the night found", "夜班发现了什么"])} status={RP.findings.length ? "bad" : undefined} code={ready ? t([`Report of ${date(RP.at)}, ${clock(RP.at)}. The same goes out by mail`, `${date(RP.at)} ${clock(RP.at)} 的报告，同样内容也发邮件`]) : ""} flush>
        {RP.findings.length > 0 ? <ul className="sched-bad sched-found">{RP.findings.map(f => <li key={f.id}><span>{both(f)}</span><b>{f.work ? t(DOES[f.work.state === "cleared" ? "cleared" : f.work.move] ?? DOES[f.work.state] ?? [f.work.state, f.work.state]) : t(["Not taken up yet", "还没有开始处理"])}</b><small>{f.since && ready ? `${t(["since", "自"])} ${date(Date.parse(f.since) / 1000)}` : ""}</small></li>)}</ul> : <p className="sched-say pt-4"><b>{t(["The night found nothing wrong.", "夜班没有发现问题。"])}</b></p>}
        <ul className="sched-on sched-stage">{RP.stages.map(s => <li key={s.id}><i aria-hidden style={{ background: s.ok ? "var(--ok)" : "var(--bad)" }} /><b>{t(STAGE[s.id] ?? [s.id, s.id])}{s.ok ? "" : ` · ${t(["not in order", "不正常"])}`}</b><span>{both(s)}</span></li>)}</ul>
        {RP.days.length > 1 && <div className="sched-track" role="img" aria-label={t(["Findings in each nightly report", "每份夜班报告的问题数"])}><b>{t(["Findings, night by night", "每晚发现的问题数"])}</b><ol>{RP.days.map(x => <li key={x.d} title={`${long(x.d)}: ${x.n}`}><i aria-hidden><u style={{ height: `${Math.max(3, (100 * x.n) / top)}%` }} /></i><em>{x.n}</em><small>{ready ? of(x.d).toLocaleDateString(loc, { month: "numeric", day: "numeric" }) : x.d.slice(5)}</small></li>)}</ol></div>}
        {RP.gone.length > 0 && <p className="sched-say pt-3"><b>{t(["Gone since the report before:", "与上一份报告相比已消失："])}</b> {RP.gone.map(both).join(zh ? "；" : " · ")}</p>}
      </Panel>}

      <Panel label={t(["Always on", "一直运行"])} code={t([`${on.filter(x => x.up !== false).length} of ${on.length} services run${off.length ? `, ${off.length} more are switched off` : ""}`, `${on.length} 个服务中 ${on.filter(x => x.up !== false).length} 个在运行${off.length ? `，另有 ${off.length} 个已关闭` : ""}`])} flush>
        <ul className="sched-on">{[...on, ...off].map(x => <li key={x.id} className={x.off ? "off" : ""}><i aria-hidden style={{ background: x.off ? "var(--track)" : x.up === false ? "var(--bad)" : x.up ? "var(--ok)" : "var(--ink2)" }} /><b>{name(x.id)}</b><span>{t(PROGRAM[x.id]?.what ?? ["", ""])}{x.off ? <b> · {t(["switched off", "已关闭"])}</b> : x.up === false ? <b className="text-bad"> · {t(["not running", "没有运行"])}</b> : ""}</span></li>)}</ul>
      </Panel>
    </div>
  );
}
