"use client";
import { useBridge } from "@/components/useBridge";
import { gb } from "@/lib/format";

type M = { name: string; size?: number; vram?: number; family?: string; params?: string; quant?: string; expires?: string };
type Models = { ollama: { installed?: M[]; loaded?: M[]; installed_error?: string; loaded_error?: string }; mlx?: { data?: { id: string }[] } | null; mlx_error?: string; contract_roles?: Record<string, string> };

const RAM = 96e9, CEILING = 56e9;
const DEMO: Models = {
  ollama: {
    installed: [
      { name: "qwen3.8:27b", family: "qwen3", params: "27B", quant: "Q4_K_M", size: 17.5e9 },
      { name: "inkling-2-mini:26b-a5b-nvfp4", family: "inkling", params: "26B (5B active)", quant: "NVFP4", size: 15.2e9 },
      { name: "nomic-embed-text:latest", family: "nomic-bert", params: "137M", quant: "F16", size: 0.27e9 },
    ],
    loaded: [
      { name: "qwen3.8:27b", vram: 21.8e9, size: 21.8e9 },
      { name: "nomic-embed-text:latest", vram: 0.6e9, size: 0.6e9 },
    ],
  },
  mlx: { data: [{ id: "mlx-community/Qwen3.5-9B-4bit" }] },
  contract_roles: { worker: "qwen3.8:27b", checker: "inkling-2-mini:26b-a5b-nvfp4", decision: "mlx-community/Qwen3.5-9B-4bit", specialist: "mlx-community/Qwen3.5-9B-4bit" },
};

export default function Models() {
  const live = useBridge<Models>("models", 10000);
  const d = live.data ?? DEMO;
  const loaded = d.ollama.loaded ?? [];
  const used = loaded.reduce((a, m) => a + (m.vram ?? m.size ?? 0), 0);
  return (
    <div className="max-w-[1200px] flex flex-col gap-4">
      <div><h1 className="text-2xl font-semibold">Models</h1>
        <p className="text-sm text-mute">What is installed and what is in memory on the 96 GB Mac Studio. The memory governor holds Ollama under a {gb(CEILING)} ceiling. {live.data ? "Live." : "Demo mode: last known lineup."}</p></div>
      <div className="card p-4">
        <div className="flex justify-between text-sm"><span>Ollama memory in use</span><span className="text-mute">{gb(used)} of {gb(CEILING)} ceiling / {gb(RAM)} RAM</span></div>
        <div className="h-3 bg-panel2 rounded mt-2 relative overflow-hidden">
          <div className="h-3 bg-accent" style={{ width: `${(used / RAM) * 100}%` }} />
          <div className="absolute top-0 h-3 border-l-2 border-warn" style={{ left: `${(CEILING / RAM) * 100}%` }} />
        </div>
        <div className="flex flex-wrap gap-2 mt-3">{loaded.map(m => <span key={m.name} className="chip text-text">{m.name} {gb(m.vram ?? m.size ?? 0)}</span>)}</div>
      </div>
      <div className="grid md:grid-cols-2 gap-4">
        <div className="card p-4">
          <h2 className="font-medium mb-2">Harness roles</h2>
          {Object.entries(d.contract_roles ?? {}).map(([r, m]) => <div key={r} className="flex text-sm py-1 border-b border-line/50"><span className="w-28 text-mute">{r}</span><span className="mono text-xs">{m}</span></div>)}
          <h2 className="font-medium mt-4 mb-2">mlx server :8082</h2>
          {d.mlx?.data?.map(x => <div key={x.id} className="mono text-xs">{x.id}</div>) ?? <div className="text-xs text-bad">{d.mlx_error ?? "not answering"}</div>}
        </div>
        <div className="card p-4">
          <h2 className="font-medium mb-2">Installed in Ollama</h2>
          {d.ollama.installed_error && <div className="text-xs text-bad">{d.ollama.installed_error}</div>}
          {(d.ollama.installed ?? []).map(m => (
            <div key={m.name} className="flex items-center gap-2 text-sm py-1 border-b border-line/50">
              <span className={`h-2 w-2 rounded-full ${loaded.some(l => l.name === m.name) ? "bg-ok" : "bg-mute"}`} />
              <span className="mono text-xs flex-1">{m.name}</span><span className="text-xs text-mute">{m.params} {m.quant} {m.size ? gb(m.size) : ""}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
