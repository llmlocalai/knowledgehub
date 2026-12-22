"use client";
import { Play } from "lucide-react";
import JobConsole from "@/components/JobConsole";
import { useJobs } from "@/components/JobsProvider";
import { useBridge } from "@/components/useBridge";
import { gb } from "@/lib/format";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { RadialGauge } from "@/components/hud/RadialGauge";

type M = { name: string; size?: number; vram?: number; family?: string; params?: string; quant?: string; expires?: string };
type Models = { ollama: { installed?: M[]; loaded?: M[]; installed_error?: string; loaded_error?: string }; mlx?: { data?: { id: string }[] } | null; mlx_error?: string; contract_roles?: Record<string, string> };

const RAM = 96e9, CEILING = 56e9;
// What was on the disk on December 21, shown while the Mac is not connected. Nothing is shown as loaded, because that is not known.
const DEMO: Models = {
  ollama: { installed: ["qwen3.8:27b", "qwen3.8:27b-q8_0", "qwen3.8:27b-mxfp8", "qwen3.6:35b-a3b", "qwen3.6:35b-a3b-nvfp4", "qwen4:35b-a3b-nvfp4", "inkling-2-mini:26b-a5b-nvfp4", "qwen3-embedding:0.6b", "nomic-embed-text:latest"].map(name => ({ name })), loaded: [] },
  mlx: { data: [{ id: "mlx-community/Qwen3.5-9B-4bit" }] },
  contract_roles: { worker: "qwen3.8:27b", checker: "inkling-2-mini:26b-a5b-nvfp4", decision: "mlx-community/Qwen3.5-9B-4bit", specialist: "mlx-community/Qwen3.5-9B-4bit" },
};

export default function Models() {
  const live = useBridge<Models>("models");
  const { jobs, start, mode } = useJobs();
  const starting = jobs.find(j => j.action === "models.start" && Date.now() - j.started < 600_000);
  const d = live.data ?? DEMO;
  const off = !!d.ollama.installed_error || (!!live.data && !d.mlx?.data);
  const loaded = d.ollama.loaded ?? [];
  const used = loaded.reduce((a, m) => a + (m.vram ?? m.size ?? 0), 0);
  const installed = d.ollama.installed ?? [];
  return (
    <div className="page">
      <PageHeader section="System / Models" title="The models that" accent="do the work"
        description={`Every model runs on the Mac Studio. Ollama may hold ${gb(CEILING)} of its ${gb(RAM)}. ${live.data ? "As of the last sync." : "The Mac is not connected. This is what was on the disk on December 21."}`}
        meta={[["Installed", off ? "not known" : installed.length], ["Loaded", live.data ? loaded.length : "not known"], ["Memory in use", live.data ? gb(used) : "not known"]]} />
      {off && (
        <div className="card grid gap-3 border-l-[9px] !border-l-[var(--bad)] p-4" role="alert">
          <p><b>The models are off.</b> The Mac answers, but {d.ollama.installed_error ? "Ollama" : "the specialist model server"} does not, so missions stop at their first model step. You can start them from here, with the Mac locked or unlocked.</p>
          <div><button type="button" className="btn btn-primary" disabled={!mode.canRun || starting?.status === "running"} onClick={() => start("models.start", "Start the models", {}, [], true)}><Play size={13} />{starting?.status === "running" ? "Starting" : "Start the models"}</button></div>
        </div>
      )}
      {starting && <Panel label="Starting the models" flush><JobConsole job={starting} height={220} /></Panel>}
      <div className="grid items-start gap-6 lg:grid-cols-[360px_minmax(0,1fr)]">
        <Panel label="Memory" status={off || used > CEILING ? "bad" : "ok"} bodyClassName="flex flex-col items-center gap-4">
          <RadialGauge size={210} value={used / RAM} marker={CEILING / RAM} label={gb(used)} sub={`of ${gb(RAM)}. The red mark is the ${gb(CEILING)} limit.`} />
          <ul className="grid w-full gap-1.5 text-sm">
            {loaded.map(m => <li key={m.name} className="flex gap-3"><span className="mono min-w-0 flex-1 break-words text-xs">{m.name}</span><span>{gb(m.vram ?? m.size ?? 0)}</span></li>)}
            {loaded.length === 0 && <li>{live.data ? "No model is loaded." : "Not known while the Mac is not connected."}</li>}
          </ul>
        </Panel>
        <div className="grid gap-6">
          <Panel label="Who does what" flush>
            <div className="overflow-x-auto"><table className="tb min-w-[480px]">
              <thead><tr><th>Role in the harness</th><th>Model</th></tr></thead>
              <tbody>{Object.entries(d.contract_roles ?? {}).map(([r, m]) => <tr key={r}><td className="font-semibold first-letter:uppercase">{r}</td><td className="mono text-xs">{m}</td></tr>)}</tbody>
            </table></div>
          </Panel>
          <Panel label="On the disk" flush>
            <div className="overflow-x-auto"><table className="tb min-w-[620px]">
              <thead><tr><th>Model</th><th>Served by</th><th>Parameters</th><th>Format</th><th>Size</th><th>State</th></tr></thead>
              <tbody>
                {installed.map(m => {
                  const on = loaded.some(l => l.name === m.name);
                  return <tr key={m.name}><td className="mono text-xs">{m.name}</td><td>Ollama</td><td>{m.params ?? ""}</td><td>{m.quant ?? ""}</td><td className="whitespace-nowrap">{m.size ? gb(m.size) : ""}</td><td><span className={`chip ${on ? "text-ok" : "text-mute"}`}>{on ? "loaded" : "on disk"}</span></td></tr>;
                })}
                {d.mlx?.data?.map(x => <tr key={x.id}><td className="mono text-xs">{x.id}</td><td>MLX, port 8082</td><td /><td /><td /><td><span className={`chip ${live.data ? "text-ok" : "text-mute"}`}>{live.data ? "answering" : "on disk"}</span></td></tr>)}
              </tbody>
            </table></div>
            {(d.ollama.installed_error || !d.mlx?.data) && <p className="p-4 text-sm text-bad">{d.ollama.installed_error ? `Ollama: ${d.ollama.installed_error}. ` : ""}{!d.mlx?.data ? `MLX: ${d.mlx_error ?? "not answering"}.` : ""}</p>}
          </Panel>
        </div>
      </div>
    </div>
  );
}
