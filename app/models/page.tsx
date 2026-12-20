"use client";
import { useBridge } from "@/components/useBridge";
import { gb } from "@/lib/format";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { RadialGauge } from "@/components/hud/RadialGauge";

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
  const installed = d.ollama.installed ?? [];
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-8">
      <PageHeader
        index="07"
        section="AI / Models"
        title="Local weights,"
        accent="zero cloud"
        description={<>What is installed and what is resident on the 96 GB Mac Studio. The memory governor holds Ollama under a {gb(CEILING)} ceiling. {live.data ? "Live." : "Demo mode: last known lineup."}</>}
        meta={[["Installed", installed.length], ["Resident", loaded.length], ["In use", gb(used)]]}
      />
      <div className="grid gap-4 lg:grid-cols-[380px_1fr]">
        <Panel label="Unified memory" code="96 GB" status={used > CEILING ? "bad" : "ok"} bodyClassName="flex flex-col items-center gap-5 py-8">
          <RadialGauge size={220} value={used / RAM} marker={CEILING / RAM} label={gb(used)} sub={`of ${gb(RAM)} · ceiling ${gb(CEILING)}`} />
          <div className="flex w-full flex-col gap-1.5">
            {loaded.map(m => (
              <div key={m.name} className="flex items-center gap-2 text-xs">
                <span className="size-1.5 rounded-full bg-brand shadow-[0_0_8px_var(--brand)]" />
                <span className="mono flex-1 truncate">{m.name}</span>
                <span className="font-mono tabular-nums text-mute">{gb(m.vram ?? m.size ?? 0)}</span>
              </div>
            ))}
            {loaded.length === 0 && <div className="hud-label text-center">nothing resident</div>}
          </div>
        </Panel>
        <div className="flex flex-col gap-4">
          <Panel label="Harness roles" code="contract.json">
            <div className="grid gap-3 sm:grid-cols-2">
              {Object.entries(d.contract_roles ?? {}).map(([r, m]) => (
                <div key={r} className="rounded-[12px] border border-line/70 bg-background/40 p-3">
                  <div className="hud-label">{r}</div>
                  <div className="mono mt-1.5 truncate text-sm text-text">{m}</div>
                </div>
              ))}
            </div>
          </Panel>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {installed.map((m, i) => {
              const res = loaded.some(l => l.name === m.name);
              return (
                <Panel key={m.name} delay={i * 0.04} label={m.family ?? "model"} status={res ? "live" : "idle"} code={res ? "RESIDENT" : "ON DISK"}>
                  <div className="mono truncate text-sm text-text">{m.name}</div>
                  <div className="mt-3 grid grid-cols-3 gap-2 border-t border-line/60 pt-3">
                    <div><div className="hud-label">Params</div><div className="mt-1 font-mono text-xs">{m.params ?? "·"}</div></div>
                    <div><div className="hud-label">Quant</div><div className="mt-1 font-mono text-xs">{m.quant ?? "·"}</div></div>
                    <div><div className="hud-label">Size</div><div className="mt-1 font-mono text-xs">{m.size ? gb(m.size) : "·"}</div></div>
                  </div>
                </Panel>
              );
            })}
            <Panel label="mlx server" code=":8082" status={d.mlx?.data?.length ? "live" : "bad"}>
              {d.mlx?.data?.map(x => <div key={x.id} className="mono truncate text-sm">{x.id}</div>) ?? <div className="text-xs text-bad">{d.mlx_error ?? "not answering"}</div>}
              {d.ollama.installed_error && <div className="mt-2 text-xs text-bad">ollama: {d.ollama.installed_error}</div>}
            </Panel>
          </div>
        </div>
      </div>
    </div>
  );
}
