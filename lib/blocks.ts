// Lego blocks for the agentic builder. Each block declares typed ports so the canvas can
// refuse a connection that makes no sense (a table cannot feed a "question" input).
import type { ActionId } from "./pipeline";

export type PortType = "signal" | "question" | "docs" | "passages" | "text" | "table" | "verdict" | "script";
export type Category = "Trigger" | "Data" | "Knowledge" | "Model" | "Tool" | "Control" | "Output";

export type BlockDef = {
  kind: string;
  label: string;
  category: Category;
  desc: string;
  inputs: PortType[];
  outputs: PortType[];
  backing: string;                 // what it is on the Mac
  live?: { action: ActionId; param?: string }; // runs a real bridge job when the bridge is online
  config?: { key: string; label: string; default: string }[];
  ms: number;                      // simulated duration
  result: (cfg: Record<string, string>) => string; // simulated output summary
};

export const CATEGORY_COLOR: Record<Category, string> = {
  // Theme tokens, so the canvas follows light and dark mode.
  Trigger: "var(--brand)", Data: "var(--raw)", Knowledge: "var(--ok)", Model: "var(--warn)",
  Tool: "var(--chart-2)", Control: "var(--bad)", Output: "var(--accent-2)",
};

export const BLOCKS: BlockDef[] = [
  // Triggers
  { kind: "trigger.manual", label: "Manual trigger", category: "Trigger", desc: "Start the flow by hand.", inputs: [], outputs: ["signal"], backing: "Hub button", ms: 300, result: () => "started" },
  { kind: "trigger.question", label: "Question", category: "Trigger", desc: "A plain-language question or ask.", inputs: [], outputs: ["question"], backing: "Hub input", config: [{ key: "text", label: "Question", default: "What does FMR Vol 3 Ch 8 require before obligating expired funds?" }], ms: 200, result: c => `"${c.text?.slice(0, 60)}"` },
  { kind: "trigger.schedule", label: "Schedule", category: "Trigger", desc: "Cron-style start (03:15 daily cycle).", inputs: [], outputs: ["signal"], backing: "launchd com.llmpowerhouse.collect-daily", config: [{ key: "cron", label: "Cron", default: "15 3 * * *" }], ms: 200, result: c => `next fire ${c.cron}` },

  // Data
  { kind: "data.collect", label: "Collect source", category: "Data", desc: "Fetch one registered source into the raw store.", inputs: ["signal"], outputs: ["docs"], backing: "_collector/collect.py --only <id>", live: { action: "collect.source", param: "source" }, config: [{ key: "source", label: "Source id", default: "sar-msar-whs-all-years" }], ms: 2600, result: c => `${c.source}: 37 new files in _raw` },
  { kind: "data.jbooks", label: "J-book reader", category: "Data", desc: "Pull J-book exhibits (P-40, R-2, OP-5) for a program from the raw library.", inputs: ["signal", "question"], outputs: ["docs"], backing: "_raw/11-Budget-Justification (8,663 files)", config: [{ key: "program", label: "Program", default: "CVN 79 / SCN BLI 2001" }], ms: 1800, result: c => `${c.program}: 31 exhibits FY2008-FY2027` },
  { kind: "data.sar", label: "SAR / MSAR reader", category: "Data", desc: "Selected Acquisition Reports for a program, all years.", inputs: ["signal", "question"], outputs: ["docs"], backing: "_raw/10-Congressional-Direction/.../Selected-Acquisition-Reports", config: [{ key: "program", label: "Program", default: "CVN 78 class" }], ms: 1400, result: c => `${c.program}: 14 SAR/MSAR reports` },
  { kind: "data.usaspending", label: "USAspending query", category: "Data", desc: "Contract actions and account balances (Files A/B/C).", inputs: ["signal", "text"], outputs: ["table"], backing: "query_spending / budget_execution tools; award archives FY2008-2027", config: [{ key: "filter", label: "Filter", default: "awarding sub-agency = NAVSEA, PSC 1905" }], ms: 2200, result: c => `${c.filter}: 1,284 transactions, $13.9B obligated` },
  { kind: "data.sam", label: "SAM entity lookup", category: "Data", desc: "Entity registration and exclusions.", inputs: ["table", "text"], outputs: ["table"], backing: "_raw/04-Reference-Data/SAM-gov (918,788 entity records)", ms: 1000, result: () => "matched 12 UEIs, 0 exclusions" },

  // Knowledge
  { kind: "kb.recall", label: "Recall claims", category: "Knowledge", desc: "Postgres full-text over verified atoms. Fast, loads no model.", inputs: ["question"], outputs: ["passages"], backing: "brainbank recall_claims", ms: 600, result: () => "8 claims, top authority: FMR Vol 3" },
  { kind: "kb.search", label: "Search knowledge base", category: "Knowledge", desc: "Hybrid vector + keyword search with citations.", inputs: ["question", "text"], outputs: ["passages"], backing: "brainbank search_knowledge_base (pgvector)", config: [{ key: "bank", label: "Bank", default: "DOD-FM" }], ms: 1100, result: c => `${c.bank}: 10 passages, 6 documents` },
  { kind: "kb.promote", label: "Promote + index", category: "Knowledge", desc: "Promote raw files and run kb_sync (extract, embed, index).", inputs: ["docs"], outputs: ["signal"], backing: "bridge promote.raw + kb_sync.py", live: { action: "kb.sync", param: "minutes" }, config: [{ key: "minutes", label: "kb_sync minutes", default: "10" }], ms: 3200, result: () => "37 files, 48,113 chunks indexed" },

  // Models
  { kind: "llm.worker", label: "Worker model", category: "Model", desc: "Code and extraction worker.", inputs: ["question", "docs", "passages", "table", "text"], outputs: ["text", "table"], backing: "qwen3.8:27b (Ollama)", config: [{ key: "task", label: "Task", default: "Extract line items: FY, appropriation, BA, BLI, amount" }], ms: 3000, result: c => `${c.task?.slice(0, 40)}... -> 212 rows` },
  { kind: "llm.specialist", label: "DoD FM specialist", category: "Model", desc: "Base 9B with knowledge-bank search, stand-in for the tuned FM adapter.", inputs: ["question", "passages", "text"], outputs: ["text"], backing: "mlx Qwen3.5-9B :8082", ms: 2000, result: () => "answer with 4 citations" },
  { kind: "llm.checker", label: "Checker", category: "Model", desc: "Second model family checks the claim against the evidence.", inputs: ["text", "table"], outputs: ["verdict"], backing: "inkling-2-mini:26b-a5b", ms: 1500, result: () => "PASS 11 / FLAG 1" },

  // Tools
  { kind: "tool.ask2script", label: "Ask to script", category: "Tool", desc: "Harness: ask in, tested script with evidence out. Stops at spec approval.", inputs: ["question", "text"], outputs: ["script"], backing: "apps/harness/ask2script.py", live: { action: "harness.ask", param: "ask" }, config: [{ key: "ask", label: "Ask", default: "Write reconcile_cvn79.py that matches J-book P-40 lines to USAspending obligations by FY and BLI." }], ms: 4000, result: () => "spec written, waiting for approval" },
  { kind: "tool.reconcile", label: "Reconciler", category: "Tool", desc: "Cross-check two tables and report breaks.", inputs: ["table", "text"], outputs: ["table", "verdict"], backing: "generated script (ask2script) in workspace/", ms: 2400, result: () => "matched 187 / 212, 25 breaks over $1M" },

  // Control
  { kind: "ctl.loop", label: "Loop until stable", category: "Control", desc: "Re-run upstream until breaks stop shrinking or N rounds.", inputs: ["verdict", "table"], outputs: ["signal"], backing: "fleet controller", config: [{ key: "rounds", label: "Max rounds", default: "5" }], ms: 800, result: c => `round 3/${c.rounds}: breaks 25 -> 9 -> 4 (stable)` },
  { kind: "ctl.approve", label: "Human approval", category: "Control", desc: "Stops the flow until the owner approves.", inputs: ["text", "table", "script", "verdict"], outputs: ["signal", "text"], backing: "Hub approval inbox", ms: 600, result: () => "approved by owner" },
  { kind: "ctl.reflex", label: "Reflex gate (Jev)", category: "Control", desc: "Cheap System 1 check that blocks risky commands and unverified 'done'.", inputs: ["text", "script", "verdict"], outputs: ["verdict"], backing: "harness hooks, reflex_mode=shadow", ms: 400, result: () => "no risky command, evidence present" },

  // Output
  { kind: "out.facts", label: "Fact table", category: "Output", desc: "Write the layer-1 summary fact table.", inputs: ["table", "verdict", "signal"], outputs: [], backing: "Postgres warehouse", ms: 700, result: () => "upserted 212 rows (layer 1)" },
  { kind: "out.report", label: "Report", category: "Output", desc: "Markdown report with citations and evidence.", inputs: ["text", "table", "verdict", "script", "passages", "signal"], outputs: [], backing: "workspace/<run>/report.md", ms: 600, result: () => "report.md (14 citations)" },
];

export const blockByKind = (k: string) => BLOCKS.find(b => b.kind === k)!;

export type TemplateNode = { id: string; kind: string; x: number; y: number; cfg?: Record<string, string> };
export type Template = { id: string; name: string; desc: string; nodes: TemplateNode[]; edges: [string, string][] };

export const TEMPLATES: Template[] = [
  {
    id: "cvn79", name: "CVN 79 cost capture loop",
    desc: "Public data infers the data elements, layer-2 transactions fill the gaps, the loop cross-checks until breaks stop shrinking.",
    nodes: [
      { id: "t", kind: "trigger.manual", x: 0, y: 160 },
      { id: "jb", kind: "data.jbooks", x: 220, y: 40 },
      { id: "sar", kind: "data.sar", x: 220, y: 200 },
      { id: "kb", kind: "kb.search", x: 220, y: 360, cfg: { bank: "DOD-FM" } },
      { id: "w", kind: "llm.worker", x: 470, y: 160 },
      { id: "us", kind: "data.usaspending", x: 470, y: 340 },
      { id: "rc", kind: "tool.reconcile", x: 720, y: 240 },
      { id: "ck", kind: "llm.checker", x: 950, y: 160 },
      { id: "lp", kind: "ctl.loop", x: 950, y: 340 },
      { id: "ap", kind: "ctl.approve", x: 1180, y: 160 },
      { id: "ft", kind: "out.facts", x: 1400, y: 100 },
      { id: "rp", kind: "out.report", x: 1400, y: 240 },
    ],
    edges: [["t", "jb"], ["t", "sar"], ["t", "kb"], ["jb", "w"], ["sar", "w"], ["kb", "w"], ["w", "us"], ["w", "rc"], ["us", "rc"], ["rc", "ck"], ["rc", "lp"], ["ck", "ap"], ["ap", "ft"], ["ap", "rp"]],
  },
  {
    id: "fmq", name: "Grounded FM answer",
    desc: "Recall verified claims first, then hybrid search, answer with the specialist, check before showing.",
    nodes: [
      { id: "q", kind: "trigger.question", x: 0, y: 120 },
      { id: "rc", kind: "kb.recall", x: 240, y: 40 },
      { id: "ks", kind: "kb.search", x: 240, y: 200 },
      { id: "sp", kind: "llm.specialist", x: 500, y: 120 },
      { id: "ck", kind: "llm.checker", x: 740, y: 120 },
      { id: "rp", kind: "out.report", x: 960, y: 120 },
    ],
    edges: [["q", "rc"], ["q", "ks"], ["rc", "sp"], ["ks", "sp"], ["sp", "ck"], ["ck", "rp"]],
  },
  {
    id: "onboard", name: "New source to served knowledge",
    desc: "Collect into raw, promote, extract/embed/index, then score.",
    nodes: [
      { id: "t", kind: "trigger.manual", x: 0, y: 100 },
      { id: "c", kind: "data.collect", x: 230, y: 100, cfg: { source: "cars-guides" } },
      { id: "p", kind: "kb.promote", x: 480, y: 100 },
      { id: "q", kind: "trigger.question", x: 480, y: 260, cfg: { text: "How does CARS classify transactions by TAS and BETC?" } },
      { id: "ks", kind: "kb.search", x: 730, y: 180 },
      { id: "rp", kind: "out.report", x: 960, y: 180 },
    ],
    edges: [["t", "c"], ["c", "p"], ["q", "ks"], ["p", "rp"], ["ks", "rp"]],
  },
  {
    id: "a2s", name: "Ask to tested script",
    desc: "The harness: plain-language ask, spec approval, build, verify with a second model, deliver.",
    nodes: [
      { id: "q", kind: "trigger.question", x: 0, y: 100, cfg: { text: "Write unit_cost_breach.py that classifies Nunn-McCurdy breaches." } },
      { id: "a", kind: "tool.ask2script", x: 250, y: 100 },
      { id: "ap", kind: "ctl.approve", x: 500, y: 100 },
      { id: "rf", kind: "ctl.reflex", x: 730, y: 100 },
      { id: "rp", kind: "out.report", x: 960, y: 100 },
    ],
    edges: [["q", "a"], ["a", "ap"], ["ap", "rf"], ["rf", "rp"]],
  },
];
