"use client";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { useJobs } from "@/components/JobsProvider";

const HOPS = [
  ["Your browser", "You press a button. The browser holds no secrets, only a sign-in cookie."],
  ["Vercel", "Checks the sign-in and adds the bridge token on the server."],
  ["Tailscale Funnel", "Carries the request over HTTPS to port 10000 on the Mac."],
  ["The bridge", "Checks the token and the inputs. Runs one action from a fixed list."],
];
const WORK = [
  ["Missions", "kh_flows.py, kh_lab.py", "Steps, gates and loops. Local models do the work, one large model at a time."],
  ["Collect", "collect.py", "Registered sources, one collector at a time, originals first."],
  ["Index", "kb_sync.py", "Extract, embed and index new files."],
  ["Write a script", "ask2script.py", "Spec approval, tests, then a sandboxed check."],
  ["Large files", "fetch_large.py, usaspending_collect.py", "Streamed downloads into the raw store."],
  ["Score", "agent_quiz.py", "75 questions against the serving path."],
];
const GUARDS = [
  ["No secrets in the browser", "The bridge token lives in the Vercel settings. The server adds it to each request."],
  ["Sign-in on every page", "Pages and data need the password. Without one set, no live action can start."],
  ["Fixed routes", "The site forwards only the routes on its list. Anything else is refused."],
  ["No shell", "Each action is a fixed command. Inputs are checked against patterns and the source registry."],
  ["One call an hour", "The site reads the Mac once an hour, or when you press Sync now. Actions wait and go out together. An action has a key, so it never runs twice."],
  ["Bounded work", "Three jobs at once at most. Indexing stops at 120 minutes. Promote copies and never overwrites."],
  ["No request from another site", "A page elsewhere cannot start a job with your sign-in."],
];

export default function Architecture() {
  const { bridge, mode } = useJobs();
  return (
    <div className="page">
      <PageHeader section="System / Connections" title="From one click" accent="to one job"
        description="How a button on this site becomes a job on the Mac Studio, and what stops it from becoming anything else." />
      <Panel label="Right now" status={mode.live ? "ok" : bridge.online ? "warn" : "idle"}>
        <p><b>{mode.label}.</b> {mode.canRun ? `Buttons start real jobs on ${bridge.health?.host ?? "the Mac Studio"}.` : "Buttons play an example log and start nothing."}</p>
        {!mode.live && bridge.health?.detail && <p className="mt-2 text-sm">The site reports: <code className="mono">{bridge.health.detail}</code></p>}
      </Panel>
      <Panel label="The path" flush>
        <ol className="grid md:grid-cols-2 xl:grid-cols-4">
          {HOPS.map(([t, s], i) => (
            <li key={t} className="border-line p-4 not-last:border-b md:border-r xl:border-b-0 xl:last:border-r-0">
              <div className="num text-brand">{i + 1}</div><h3 className="mt-1 text-lg">{t}</h3><p className="mt-1 text-sm">{s}</p>
            </li>
          ))}
        </ol>
      </Panel>
      <Panel label="What the bridge can start" flush>
        <div className="overflow-x-auto"><table className="tb min-w-[640px]">
          <thead><tr><th>Work</th><th>Script</th><th>What it does</th></tr></thead>
          <tbody>{WORK.map(([a, b, c]) => <tr key={a}><td className="font-semibold">{a}</td><td className="mono text-xs">{b}</td><td>{c}</td></tr>)}</tbody>
        </table></div>
      </Panel>
      <Panel label="Safeguards">
        <div className="grid gap-x-8 gap-y-5 md:grid-cols-2 xl:grid-cols-3">{GUARDS.map(([t, s]) => <div key={t}><h3 className="text-lg">{t}</h3><p className="mt-1 text-sm">{s}</p></div>)}</div>
      </Panel>
      <Panel label="Connect the Mac">
        <ol className="grid list-decimal gap-2 pl-5">
          <li>On the Mac, open <code className="mono text-sm">bridge/Start-KnowledgeHub-Bridge.command</code>. It starts Tailscale and the bridge, and prints the address.</li>
          <li>In Vercel, set <code className="mono text-sm">BRIDGE_URL</code> to that address, <code className="mono text-sm">BRIDGE_TOKEN</code> to the value in <code className="mono text-sm">bridge.env</code>, and <code className="mono text-sm">HUB_PASS</code> to a password. Then redeploy.</li>
          <li>The status at the top of every page changes to <b>Synced</b> and the time.</li>
        </ol>
      </Panel>
    </div>
  );
}
