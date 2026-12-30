// The knowledge pipeline as it runs on the Mac Studio (/Volumes/AI_DATA).
// Every live action here maps one-to-one to a whitelisted action in bridge/knowledgehub_bridge.py.

export type ActionId =
  | "collect.source"
  | "collect.daily"
  | "fetch.large"
  | "sam.collect"
  | "usaspending.backfill"
  | "raw.inventory"
  | "raw.audit"
  | "promote.raw"
  | "kb.sync"
  | "eval.quiz"
  | "harness.ask"
  | "harness.approve"
  | "models.start";

export type Stage = {
  id: string;
  n: number;
  name: string;
  short: string;
  what: string;
  runsOn: string;          // the real script on the Mac
  action?: ActionId;       // what the trigger button runs (undefined = observe only)
  actionLabel?: string;
  params?: { key: string; label: string; kind: "text" | "number" | "source"; default?: string | number }[];
  output: string;
  guard?: string;          // the safety rule this stage obeys
  demo: string[];          // simulated log lines for demo mode ({p} = a parameter)
};

// A rehearsal says what it is. It never shows results that did not happen.
const rehearsal = () => ["Rehearsal. Nothing runs on the Mac.", "A real run shows its own lines here, as the Mac writes them."];

export const STAGES: Stage[] = [
  {
    id: "collect", n: 1, name: "Collect", short: "Fetch sources",
    what: "Downloads documents from the registered sources (govinfo, Treasury, Comptroller, WHS FOIA, CRS, USAspending, SAM.gov). Each file is checked: it arrived whole, it is the type it claims to be, and it is new.",
    runsOn: "_collector/collect.py --only <source> --force",
    action: "collect.source", actionLabel: "Run source",
    params: [{ key: "source", label: "Source", kind: "source", default: "cars-guides" }],
    output: "Files in _raw/<domain>/ or a live domain folder; manifest.jsonl, state.json",
    guard: "One collector at a time (flock). URLs already held are skipped. Files over 300 MB go to fetch_large.py.",
    demo: rehearsal(),
  },
  {
    id: "raw", n: 2, name: "Raw store", short: "Immutable originals",
    what: "Original files as published, filed by source with a provenance catalog (URL, SHA-256, date). kb_sync skips _raw/, so nothing here is extracted until it is promoted on purpose.",
    runsOn: "knowledge-bank/DOD-FM-Knowledge-Bank/_raw/",
    action: "raw.inventory", actionLabel: "Re-count",
    output: "Inventory by domain (files, bytes)",
    guard: "Never edited, renamed or deleted in place.",
    demo: rehearsal(),
  },
  {
    id: "promote", n: 3, name: "Promote", short: "Raw to live",
    what: "Copies a chosen raw folder into its numbered live domain folder. This is the deliberate step that starts extraction: the next kb_sync sees the new files.",
    runsOn: "bridge: copy _raw/<NN-domain>/<path> -> <NN-domain>/<path>",
    action: "promote.raw", actionLabel: "Promote",
    params: [{ key: "path", label: "Raw path", kind: "text", default: "01-Regulations/Treasury-CARS" }],
    output: "Copies in the live tree (originals stay in _raw)",
    guard: "Source must be under _raw/. Copy only, never move. Refuses to overwrite.",
    demo: rehearsal(),
  },
  {
    id: "extract", n: 4, name: "Extract", short: "Layout-aware text",
    what: "pymupdf4llm turns each PDF into Markdown with headings, reading order and tables. Sniffs bytes, not extensions, so HTML error pages saved as .pdf are caught.",
    runsOn: "apps/agent-server/kb_extract.py (called by kb_sync)",
    output: "Structure-aware chunks with section paths",
    demo: [],
  },
  {
    id: "embed", n: 5, name: "Embed", short: "qwen3-embedding 0.6B",
    what: "Batched embeddings through Ollama /api/embed, L2-normalised, stored as halfvec. DoD FM and K12 search use the qwen3 vectors.",
    runsOn: "apps/agent-server/kb_embed.py (called by kb_sync)",
    output: "Vectors in Postgres + pgvector",
    demo: [],
  },
  {
    id: "index", n: 6, name: "Index", short: "pgvector + FTS",
    what: "kb_sync ingests new or changed files per bank (kb_dodfm, kb_k12), retires chunks of files that left the tree, and bounds a run with --max-minutes. Extract, embed and index all run inside this one trigger.",
    runsOn: "apps/agent-server/kb_sync.py --max-minutes <n>",
    action: "kb.sync", actionLabel: "Run kb_sync",
    params: [{ key: "minutes", label: "Max minutes", kind: "number", default: 10 }],
    output: "Hybrid index: vector + keyword, served by search_knowledge_base",
    guard: "Per-bank job lock; leaving the tree retires chunks rather than deleting them.",
    demo: rehearsal(),
  },
  {
    id: "learn", n: 7, name: "Learn", short: "Atoms and claims",
    what: "The nightly learner reads documents in study order (type, tier, size) and writes atoms, passages and verified claims. Knowledge reaches answers through tools, not weights.",
    runsOn: "apps/agent-server/nightly/* (daily-cycle.sh steps 5-8)",
    output: "Notes with their sources, in Postgres (brain.*)",
    demo: [],
  },
  {
    id: "evaluate", n: 8, name: "Evaluate", short: "Quiz and evals",
    what: "Agent quiz runs a 75-item set in baseline-vs-atoms arms; chat eval and the sealed FM exam score the serving path.",
    runsOn: "apps/agent-server/nightly/agent_quiz.py --write",
    action: "eval.quiz", actionLabel: "Run quiz",
    output: "Scores in the eval dashboard",
    demo: rehearsal(),
  },
  {
    id: "serve", n: 9, name: "Serve", short: "Tools and agents",
    what: "brainbank MCP tools (recall_claims, search_knowledge_base, query_spending, budget_execution) feed the chat front end, the code-agent harness and the agent fleet.",
    runsOn: "apps/agent-server (gateway :8787), mcp-servers/brainbank",
    output: "Grounded answers with citations",
    demo: [],
  },
];

export const SPECIAL_ACTIONS: { action: ActionId; label: string; what: string; demo: string[] }[] = [
  { action: "collect.daily", label: "Daily feeds now", what: "collect.py --cadence daily (CRS, SAR, TFM, CARS ...)", demo: rehearsal() },
  { action: "fetch.large", label: "Fetch oversized files", what: "fetch_large.py streams files over the 300 MB cap", demo: rehearsal() },
  { action: "sam.collect", label: "SAM.gov extracts", what: "sam_collect.py: entity extract, exclusions, contract opportunities", demo: rehearsal() },
  { action: "usaspending.backfill", label: "USAspending backfill", what: "usaspending_collect.py awards FY2008-2020 into _raw", demo: rehearsal() },
];
