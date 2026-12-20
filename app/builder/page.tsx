"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ReactFlow, ReactFlowProvider, Background, Controls, MiniMap, Handle, Position, addEdge, useEdgesState, useNodesState, useReactFlow,
  type Connection, type Edge, type Node, type NodeProps,
} from "@xyflow/react";
import { Download, Play, RotateCcw, Save, Trash2, Upload } from "lucide-react";
import { BLOCKS, CATEGORY_COLOR, TEMPLATES, blockByKind, type BlockDef, type Category, type PortType } from "@/lib/blocks";
import { useJobs } from "@/components/JobsProvider";
import { STAGES } from "@/lib/pipeline";

type RunState = "idle" | "waiting" | "running" | "done" | "dispatched" | "error";
type NodeData = { kind: string; cfg: Record<string, string>; state: RunState; result?: string };
type KNode = Node<NodeData, "block">;

function BlockNode({ data, selected }: NodeProps<KNode>) {
  const def = blockByKind(data.kind);
  const color = CATEGORY_COLOR[def.category];
  const ring = data.state === "running" ? "ring-2 ring-brand" : data.state === "done" || data.state === "dispatched" ? "ring-1 ring-ok" : data.state === "error" ? "ring-2 ring-bad" : selected ? "ring-1 ring-mute" : "";
  return (
    <div className={`w-52 overflow-hidden rounded-[12px] border border-line bg-popover text-popover-foreground shadow-sm ${ring}`}>
      {def.inputs.length > 0 && <Handle type="target" position={Position.Left} style={{ background: color, width: 10, height: 10 }} />}
      <div className="flex items-center gap-1 px-2 py-1 font-mono text-[10px] font-bold uppercase tracking-wide" style={{ background: `color-mix(in srgb, ${color} 18%, transparent)`, color }}>
        {def.category}{def.live && <span className="ml-auto chip" style={{ color, borderColor: color }}>live</span>}
      </div>
      <div className="px-2 py-1.5">
        <div className="text-[13px] font-semibold text-text">{def.label}</div>
        <div className="truncate font-mono text-[10px] text-mute">{def.backing}</div>
        {data.result && <div className={`text-[11px] mt-1 ${data.state === "error" ? "text-bad" : "text-ok"}`}>{data.result}</div>}
        {data.state === "running" && <div className="text-[11px] mt-1 text-brand pulse">running ...</div>}
      </div>
      {def.outputs.length > 0 && <Handle type="source" position={Position.Right} style={{ background: color, width: 10, height: 10 }} />}
    </div>
  );
}
const nodeTypes = { block: BlockNode };

const mkNode = (id: string, kind: string, x: number, y: number, cfg?: Record<string, string>): KNode => {
  const def = blockByKind(kind);
  return { id, type: "block", position: { x, y }, data: { kind, cfg: { ...Object.fromEntries((def.config ?? []).map(c => [c.key, c.default])), ...cfg }, state: "idle" } };
};
const fromTemplate = (tid: string) => {
  const t = TEMPLATES.find(x => x.id === tid)!;
  return {
    nodes: t.nodes.map(n => mkNode(n.id, n.kind, n.x, n.y, n.cfg)),
    edges: t.edges.map(([s, d]) => ({ id: `${s}-${d}`, source: s, target: d })) as Edge[],
  };
};

// A connection is valid if a source output type is accepted by the target, or the source emits a
// control signal (a "go" pulse may start any block that has inputs).
const compatible = (a: BlockDef, b: BlockDef) =>
  b.inputs.length > 0 && (a.outputs.some(o => b.inputs.includes(o)) || a.outputs.includes("signal" as PortType));

function Builder() {
  const init = useMemo(() => fromTemplate("cvn79"), []);
  const [nodes, setNodes, onNodesChange] = useNodesState<KNode>(init.nodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>(init.edges);
  const [selId, setSelId] = useState<string | null>(null);
  const [tpl, setTpl] = useState("cvn79");
  const [trace, setTrace] = useState<string[]>([]);
  const [running, setRunning] = useState(false);
  const wrap = useRef<HTMLDivElement>(null);
  const { screenToFlowPosition, fitView } = useReactFlow();
  const { start, bridge } = useJobs();
  const sel = nodes.find(n => n.id === selId);
  const panelOpen = !!sel;
  // biome-ignore lint/correctness/useExhaustiveDependencies: refit when the config panel opens or closes
  useEffect(() => { const t = setTimeout(() => fitView({ padding: 0.06, duration: 200 }), 60); return () => clearTimeout(t); }, [panelOpen, fitView]);
  const log = (s: string) => setTrace(t => [...t, `${new Date().toLocaleTimeString()}  ${s}`]);

  const isValidConnection = useCallback((c: Connection | Edge) => {
    const a = nodes.find(n => n.id === c.source), b = nodes.find(n => n.id === c.target);
    if (!a || !b || a.id === b.id) return false;
    return compatible(blockByKind(a.data.kind), blockByKind(b.data.kind));
  }, [nodes]);
  const onConnect = useCallback((c: Connection) => setEdges(es => addEdge({ ...c, id: `${c.source}-${c.target}` }, es)), [setEdges]);

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    const kind = e.dataTransfer.getData("application/kh-block");
    if (!kind) return;
    const pos = screenToFlowPosition({ x: e.clientX, y: e.clientY });
    const id = `${kind.split(".")[1]}-${Math.random().toString(36).slice(2, 6)}`;
    setNodes(ns => [...ns, mkNode(id, kind, pos.x, pos.y)]);
    setSelId(id);
  }, [screenToFlowPosition, setNodes]);

  const setNodeData = (id: string, f: (d: NodeData) => NodeData) => setNodes(ns => ns.map(n => (n.id === id ? { ...n, data: f(n.data) } : n)));

  const reset = () => { setNodes(ns => ns.map(n => ({ ...n, data: { ...n.data, state: "idle", result: undefined } }))); setEdges(es => es.map(e => ({ ...e, animated: false, style: undefined }))); };

  const run = async () => {
    reset(); setTrace([]); setRunning(true);
    // validate
    const incoming = (id: string) => edges.filter(e => e.target === id).map(e => e.source);
    const problems = nodes.filter(n => blockByKind(n.data.kind).inputs.length > 0 && incoming(n.id).length === 0).map(n => blockByKind(n.data.kind).label);
    if (problems.length) { log(`blocked: no input wired to ${problems.join(", ")}`); setRunning(false); return; }
    log(`run start: ${nodes.length} blocks, ${edges.length} links, mode ${bridge.online && bridge.writable ? "live" : "demo"}`);
    const done = new Set<string>(); const pending = new Set(nodes.map(n => n.id));
    let wave = 0;
    while (pending.size) {
      const ready = [...pending].filter(id => incoming(id).every(s => done.has(s)));
      if (!ready.length) { log("stopped: a cycle or unreachable block"); break; }
      wave++;
      log(`wave ${wave}: ${ready.map(id => blockByKind(nodes.find(n => n.id === id)!.data.kind).label).join(" | ")}`);
      setEdges(es => es.map(e => (ready.includes(e.target) ? { ...e, animated: true, style: { stroke: "var(--brand)" } } : e)));
      await Promise.all(ready.map(async id => {
        const n = nodes.find(x => x.id === id)!; const def = blockByKind(n.data.kind);
        setNodeData(id, d => ({ ...d, state: "running" }));
        if (def.live && bridge.online && bridge.writable) {
          const p = def.live.param ? { [def.live.param]: n.data.cfg[def.live.param] } : {};
          const stage = STAGES.find(s => s.action === def.live!.action);
          const jid = start(def.live.action, `Builder: ${def.label}`, p, stage?.demo ?? []);
          await new Promise(r => setTimeout(r, 800));
          setNodeData(id, d => ({ ...d, state: "dispatched", result: `live job ${jid.slice(-4)} started (see Runs)` }));
          log(`  ${def.label}: dispatched live job ${def.live.action}`);
        } else {
          await new Promise(r => setTimeout(r, def.ms * (0.7 + Math.random() * 0.6)));
          const res = def.result(n.data.cfg);
          setNodeData(id, d => ({ ...d, state: "done", result: res }));
          log(`  ${def.label}: ${res}`);
        }
        done.add(id); pending.delete(id);
      }));
      setEdges(es => es.map(e => (ready.includes(e.target) ? { ...e, animated: false, style: { stroke: "var(--ok)" } } : e)));
    }
    log("run complete");
    setRunning(false);
  };

  const save = () => { localStorage.setItem("kh.flow", JSON.stringify({ nodes, edges })); log("saved to this browser"); };
  const load = () => { const s = localStorage.getItem("kh.flow"); if (s) { const f = JSON.parse(s); setNodes(f.nodes); setEdges(f.edges); log("loaded saved flow"); } };
  const exportJson = () => {
    const spec = { nodes: nodes.map(n => ({ id: n.id, kind: n.data.kind, cfg: n.data.cfg, x: Math.round(n.position.x), y: Math.round(n.position.y) })), edges: edges.map(e => [e.source, e.target]) };
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(spec, null, 2)], { type: "application/json" })); a.download = "agent-flow.json"; a.click();
  };
  const byCat = (Object.keys(CATEGORY_COLOR) as Category[]).map(c => [c, BLOCKS.filter(b => b.category === c)] as const);

  return (
    <div className="flex flex-col gap-3 h-[calc(100vh-10rem)]">
      <div className="flex flex-wrap items-center gap-2">
        <div className="mr-3"><div className="hud-label"><span className="text-brand">[ 08 ]</span> AI / Agent builder</div><h1 className="text-2xl font-semibold tracking-[-0.03em]">Snap agents <span className="text-accent-grad">together</span></h1></div>
        <select className="field py-1.5" value={tpl}
          onChange={e => { setTpl(e.target.value); const f = fromTemplate(e.target.value); setNodes(f.nodes); setEdges(f.edges); setTrace([]); setSelId(null); setTimeout(() => fitView({ padding: 0.06 }), 50); }}>
          {TEMPLATES.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select>
        <button className="btn btn-primary" disabled={running} onClick={run}><Play size={14} />Run flow{bridge.online && bridge.writable ? "" : " (demo)"}</button>
        <button className="btn" onClick={reset}><RotateCcw size={14} />Reset</button>
        <button className="btn" onClick={() => { setNodes([]); setEdges([]); setSelId(null); }}><Trash2 size={14} />Clear</button>
        <button className="btn" onClick={save}><Save size={14} />Save</button>
        <button className="btn" onClick={load}><Upload size={14} />Load</button>
        <button className="btn" onClick={exportJson}><Download size={14} />Export</button>
        <span className="text-xs text-mute ml-2">{TEMPLATES.find(t => t.id === tpl)?.desc}</span>
      </div>
      <div className="flex gap-3 flex-1 min-h-0">
        <div className="w-48 shrink-0 card p-3 overflow-auto">
          <div className="text-xs text-mute mb-2">Drag a block onto the canvas. Links only connect when the data types fit.</div>
          {byCat.map(([cat, bs]) => (
            <div key={cat} className="mb-3">
              <div className="text-[10px] uppercase tracking-wide mb-1" style={{ color: CATEGORY_COLOR[cat] }}>{cat}</div>
              {bs.map(b => (
                <div key={b.kind} draggable onDragStart={e => { e.dataTransfer.setData("application/kh-block", b.kind); e.dataTransfer.effectAllowed = "move"; }}
                  className="text-xs rounded-md border border-line px-2 py-1.5 mb-1 cursor-grab hover:border-mute bg-panel2" title={b.desc}>
                  {b.label}{b.live && <span className="text-ok"> *</span>}
                </div>
              ))}
            </div>
          ))}
          <div className="text-[10px] text-mute">* runs a real job on the Mac when the bridge is live</div>
        </div>
        <div className="flex-1 min-w-0 flex flex-col gap-3">
          <div ref={wrap} className="flex-1 card overflow-hidden" onDragOver={e => { e.preventDefault(); e.dataTransfer.dropEffect = "move"; }} onDrop={onDrop}>
            <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} onNodesChange={onNodesChange} onEdgesChange={onEdgesChange}
              onConnect={onConnect} isValidConnection={isValidConnection} onNodeClick={(_, n) => setSelId(n.id)} onPaneClick={() => setSelId(null)}
              fitView fitViewOptions={{ padding: 0.06 }} minZoom={0.3} 
              defaultEdgeOptions={{ style: { stroke: "var(--accent-2)", strokeWidth: 1.5 } }}>
              <Background gap={20} color="var(--border)" />
              <Controls />
              <MiniMap pannable zoomable style={{ width: 140, height: 90 }} nodeColor={n => CATEGORY_COLOR[blockByKind((n.data as NodeData).kind).category]} maskColor="color-mix(in srgb, var(--background) 75%, transparent)" />
            </ReactFlow>
          </div>
          <div className="card mono text-xs p-3 h-36 overflow-auto console">
            {trace.length === 0 ? <span className="text-mute">Run trace appears here. Blocks run in waves: every block whose inputs are finished runs in parallel.</span> : trace.map((t, i) => <div key={i}>{t}</div>)}
          </div>
        </div>
        {sel && <div className="w-72 shrink-0 card p-3 overflow-auto">
          {(() => {
            const def = blockByKind(sel.data.kind);
            return (
              <div className="flex flex-col gap-3 text-sm">
                <div><div className="text-[10px] uppercase" style={{ color: CATEGORY_COLOR[def.category] }}>{def.category}</div><div className="font-medium">{def.label}</div><div className="text-xs text-mute mt-1">{def.desc}</div></div>
                <div className="text-xs"><span className="text-mute">backed by </span><span className="mono">{def.backing}</span></div>
                <div className="text-xs"><span className="text-mute">in </span>{def.inputs.join(", ") || "none"} <span className="text-mute"> out </span>{def.outputs.join(", ") || "none"}</div>
                {def.live && <div className="text-xs text-ok">Live action: {def.live.action}</div>}
                {(def.config ?? []).map(c => (
                  <label key={c.key} className="text-xs text-mute flex flex-col gap-1">{c.label}
                    <textarea rows={c.key === "ask" || c.key === "text" || c.key === "task" ? 3 : 1} className="bg-panel2 border border-line rounded-md px-2 py-1 text-text text-xs"
                      value={sel.data.cfg[c.key] ?? ""} onChange={e => setNodeData(sel.id, d => ({ ...d, cfg: { ...d.cfg, [c.key]: e.target.value } }))} />
                  </label>
                ))}
                {sel.data.result && <div className="text-xs"><span className="text-mute">last result </span>{sel.data.result}</div>}
                <button className="btn w-fit" onClick={() => { setNodes(ns => ns.filter(n => n.id !== sel.id)); setEdges(es => es.filter(e => e.source !== sel.id && e.target !== sel.id)); setSelId(null); }}><Trash2 size={12} />Remove block</button>
              </div>
            );
          })()}
        </div>}
      </div>
    </div>
  );
}

export default function Page() {
  return <ReactFlowProvider><Builder /></ReactFlowProvider>;
}
