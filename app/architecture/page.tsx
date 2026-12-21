"use client";
import { motion } from "motion/react";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";

const NODES = [
  { id: "browser", x: 110, y: 150, t: "Browser", s: "This hub. Holds no secrets.", c: "var(--muted-foreground)" },
  { id: "vercel", x: 340, y: 150, t: "Vercel · Next.js 16", s: "proxy adds BRIDGE_TOKEN server-side", c: "var(--brand)" },
  { id: "funnel", x: 570, y: 150, t: "Tailscale Funnel", s: "HTTPS :10000 → 127.0.0.1:8790", c: "var(--raw)" },
  { id: "bridge", x: 795, y: 150, t: "knowledgehub_bridge.py", s: "bearer token · whitelisted argv", c: "var(--ok)" },
];
const JOBS = [
  ["collect.py", "84 sources · collector lock · raw-first"],
  ["kb_sync.py", "extract · embed (nomic) · index (pgvector)"],
  ["ask2script.py", "spec approval · tests · sandboxed verify"],
  ["fetch_large.py", "streamed downloads into _raw"],
  ["usaspending_collect.py", "award archives · account files"],
  ["agent_quiz.py", "75-item eval · baseline vs atoms"],
];
const GUARDS = [
  ["No secrets in the browser", "BRIDGE_TOKEN lives only in Vercel env; the proxy adds it server-side."],
  ["No live action without a password", "POSTs are refused unless HUB_PASS is set; Basic auth guards every page."],
  ["Ten routes, nothing else", "The proxy forwards health, jobs, inventory, sources, logs, downloads, models and search."],
  ["No shell", "Each action maps to a fixed argv list. Inputs are validated against regexes and the source registry."],
  ["Bounded work", "At most 3 jobs at once; kb_sync capped at 120 minutes; promote copies, never overwrites."],
  ["Timing-safe auth", "Token compared with hmac.compare_digest; at least 24 characters."],
];

export default function Architecture() {
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-8">
      <PageHeader
        index="12"
        section="Operations / Architecture"
        title="From one click"
        accent="to one job"
        description="How a press on Vercel becomes a whitelisted job on the Mac Studio, and every gate that stops it from becoming anything else."
        meta={[["Hops", 4], ["Routes", 10], ["Actions", 11]]}
      />
      <Panel label="Signal path" code="LIVE MODE" status="live" bodyClassName="p-0">
        <div className="overflow-x-auto">
          <svg viewBox="0 0 900 470" className="min-w-[820px]">
            {NODES.slice(0, -1).map((n, i) => {
              const m = NODES[i + 1];
              return (
                <g key={n.id}>
                  <line x1={n.x + 96} y1={n.y} x2={m.x - 96} y2={m.y} stroke="var(--border)" strokeWidth={1} />
                  <line x1={n.x + 96} y1={n.y} x2={m.x - 96} y2={m.y} stroke={m.c} strokeWidth={1.5} className="kh-flow" style={{ filter: `drop-shadow(0 0 4px ${m.c})` }} />
                  <circle r={3} fill={m.c}>
                    <animateMotion dur={`${1.6 + i * 0.2}s`} repeatCount="indefinite" path={`M ${n.x + 96} ${n.y} L ${m.x - 96} ${m.y}`} />
                  </circle>
                </g>
              );
            })}
            {JOBS.map(([t], i) => {
              const x = 90 + i * 144;
              return (
                <g key={t}>
                  <path d={`M 795 180 C 795 280, ${x} 270, ${x} 350`} fill="none" stroke="var(--ok)" strokeOpacity={0.25} />
                  <path d={`M 795 180 C 795 280, ${x} 270, ${x} 350`} fill="none" stroke="var(--ok)" strokeWidth={1.2} className="kh-flow" strokeOpacity={0.8} />
                </g>
              );
            })}
            {NODES.map(n => (
              <g key={n.id}>
                <rect x={n.x - 96} y={n.y - 30} width={192} height={60} rx={4} fill="var(--background)" stroke={n.c} strokeOpacity={0.8} />
                <text x={n.x} y={n.y - 4} textAnchor="middle" className="fill-[var(--foreground)] text-[12px] font-semibold">{n.t}</text>
                <text x={n.x} y={n.y + 13} textAnchor="middle" className="fill-[var(--muted-foreground)] font-mono text-[8.5px]">{n.s}</text>
              </g>
            ))}
            {JOBS.map(([t, s], i) => {
              const x = 90 + i * 144, y = 380;
              return (
                <g key={t}>
                  <rect x={x - 66} y={y - 28} width={132} height={64} rx={4} fill="var(--background)" stroke="var(--border)" />
                  <text x={x} y={y - 4} textAnchor="middle" className="fill-[var(--foreground)] font-mono text-[9.5px]">{t}</text>
                  <foreignObject x={x - 62} y={y + 4} width={124} height={30}>
                    <div className="text-center text-[8.5px] leading-tight text-mute">{s}</div>
                  </foreignObject>
                </g>
              );
            })}
            <text x={110} y={70} textAnchor="middle" className="hud-label fill-[var(--muted-foreground)]">CLIENT</text>
            <text x={340} y={70} textAnchor="middle" className="hud-label fill-[var(--muted-foreground)]">EDGE</text>
            <text x={570} y={70} textAnchor="middle" className="hud-label fill-[var(--muted-foreground)]">TUNNEL</text>
            <text x={795} y={70} textAnchor="middle" className="hud-label fill-[var(--muted-foreground)]">MAC STUDIO</text>
          </svg>
        </div>
      </Panel>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {GUARDS.map(([t, s], i) => (
          <motion.div key={t} initial={{ opacity: 0, y: 12 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.05, duration: 0.5 }} className="card p-5">
            <div className="hud-label text-brand">guard {String(i + 1).padStart(2, "0")}</div>
            <div className="mt-2 text-base font-semibold tracking-tight">{t}</div>
            <p className="mt-1.5 text-sm leading-relaxed text-mute">{s}</p>
          </motion.div>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel label="Modes">
          <div className="flex flex-col gap-3 text-sm">
            <div className="flex gap-3"><span className="chip h-fit border-warn/50 text-warn">demo</span><p className="text-mute">BRIDGE_URL or BRIDGE_TOKEN unset, or the bridge unreachable. Every trigger plays a simulation built from the real stage logs, over the real catalog snapshot.</p></div>
            <div className="flex gap-3"><span className="chip h-fit border-ok/50 text-ok">live</span><p className="text-mute">Bridge healthy and HUB_PASS set. Triggers start real jobs; the console polls the job log on the Mac every 2.5 s.</p></div>
          </div>
        </Panel>
        <Panel label="Go live" code="ONE TIME">
          <ol className="flex flex-col gap-3 text-sm">
            {[
              <>On the Mac, open <span className="mono text-text">Start-KnowledgeHub-Bridge.command</span>. It writes a token to <span className="mono text-text">bridge.env</span>, starts the bridge on 127.0.0.1:8790 and opens Tailscale Funnel on :10000.</>,
              <>In Vercel project settings, add <span className="mono text-text">BRIDGE_URL</span>, <span className="mono text-text">BRIDGE_TOKEN</span> and <span className="mono text-text">HUB_PASS</span>, then redeploy.</>,
              <>The header link light turns green: <span className="mono text-text">LINK UP</span>.</>,
            ].map((x, i) => (
              <li key={i} className="flex gap-3"><span className="font-mono text-xs text-brand">0{i + 1}</span><span className="text-mute">{x}</span></li>
            ))}
          </ol>
        </Panel>
      </div>
    </div>
  );
}
