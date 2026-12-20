function Box({ t, s, c }: { t: string; s: string; c?: string }) {
  return (
    <div className="rounded-lg border p-3 text-sm" style={{ borderColor: c ?? "var(--color-line)" }}><div className="font-medium">{t}</div><div className="text-xs text-mute mt-1">{s}</div></div>
  );
}

export default function Architecture() {
  return (
    <div className="max-w-[1100px] flex flex-col gap-5">
      <div><h1 className="text-2xl font-semibold">Architecture</h1>
        <p className="text-sm text-mute">How a click on Vercel becomes a job on the Mac Studio, and what stops it from becoming anything else.</p></div>
      <div className="grid md:grid-cols-5 gap-2 items-center">
        <Box t="Browser" s="This hub. Holds no secrets." />
        <div className="text-center text-mute">→ HTTPS (Basic auth when HUB_PASS is set)</div>
        <Box t="Vercel: Next.js" s="/api/bridge proxy adds BRIDGE_TOKEN server-side; forwards 6 routes only; refuses live POSTs without HUB_PASS." c="var(--color-brand)" />
        <div className="text-center text-mute">→ Tailscale Funnel :10000</div>
        <Box t="Mac: knowledgehub_bridge.py" s="Bearer token check. Whitelisted actions map to fixed argv lists. No shell, no free-form commands." c="var(--color-ok)" />
      </div>
      <div className="grid md:grid-cols-3 gap-2">
        <Box t="collect.py" s="84 sources, collector lock, raw-first" />
        <Box t="kb_sync.py" s="extract (pymupdf4llm), embed (nomic), index (pgvector)" />
        <Box t="ask2script.py" s="spec approval, tests, sandboxed verify" />
        <Box t="fetch_large.py / sam_collect.py" s="streamed downloads into _raw" />
        <Box t="usaspending_collect.py" s="award archives, account files" />
        <Box t="agent_quiz.py" s="75-item eval, baseline vs atoms" />
      </div>
      <div className="card p-4 text-sm flex flex-col gap-2">
        <div className="font-medium">Modes</div>
        <div><span className="text-warn">Demo</span>: BRIDGE_URL or BRIDGE_TOKEN unset, or the bridge is unreachable. Every trigger plays a simulation built from the real stage logs, over the real catalog snapshot.</div>
        <div><span className="text-ok">Live</span>: bridge healthy and HUB_PASS set. Triggers start real jobs; the console polls the job log on the Mac every 2.5 s.</div>
        <div className="font-medium mt-2">Go live (one time)</div>
        <ol className="list-decimal pl-5 text-mute space-y-1">
          <li>On the Mac: double-click <span className="mono text-text">Start-KnowledgeHub-Bridge.command</span>. It generates a token in <span className="mono text-text">bridge.env</span>, starts the bridge on 127.0.0.1:8790 and opens Tailscale Funnel on port 10000.</li>
          <li>In Vercel project settings, add env vars <span className="mono text-text">BRIDGE_URL</span>, <span className="mono text-text">BRIDGE_TOKEN</span> (from bridge.env), <span className="mono text-text">HUB_PASS</span>, then redeploy.</li>
          <li>The sidebar turns to "Live: Mac bridge".</li>
        </ol>
      </div>
    </div>
  );
}
