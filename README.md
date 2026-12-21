# KnowledgeHub

The command center for the MACLLP local AI stack on the Mac Studio (`/Volumes/AI_DATA`).
One front end for every AI preparation step: collection, the raw store, promotion, extraction,
embedding, indexing, learning, evaluation, the ask-to-script harness, and lego-style agent flows.

## Stack (December 2026)

| Layer | Choice |
|---|---|
| Framework | Next.js 16.5 (App Router, Turbopack, React Compiler, typed routes, `proxy.ts` for auth) |
| UI runtime | React 19.3, TypeScript 7 |
| Components | shadcn/ui new-york-v4 (radix-ui, `cn`, class-variance-authority), vendored in `components/ui` from the shadcn-ui/ui repo |
| Layout | shadcn sidebar-07 pattern: collapsible icon sidebar (Cmd+B), breadcrumb header, sidebar state kept in a cookie |
| Styling | Tailwind CSS 4.3, tw-animate-css, shadcn oklch tokens, next-themes dark/light, Geist Sans and Mono |
| Data | TanStack Query 5 for every bridge read (polling, refetch on focus, cancel on unmount) |
| Interaction | cmdk CommandDialog (Cmd+K), Sonner toasts for job start/finish/fail, Motion 15 |
| Charts | shadcn Charts on Recharts 3 |
| 3D | React Three Fiber 9, drei 10 (glass transmission, Lightformer environment, Html labels), postprocessing bloom, three.js 0.187 |
| Observability | Vercel Analytics and Speed Insights in the root layout |
| Flow editor | React Flow (@xyflow/react) 13 |
| Lint/format | Biome 2.6 (`npm run lint`, `npm run format`) |

## Command center (3D)

`/` shows the building in `public/foundry-app/` (plain ES modules, three.js 0.170 copied into the folder, no build step). The earlier home page is at `/status`.

| File | Holds |
|---|---|
| `data.js` | Rooms, blocks, sockets, loops, missions, spare blocks and the written asks behind "Build it". Edit this to change the building |
| `pages.js` | The page behind each room |
| `scene.js`, `models.js` | The 3D scene and every model, drawn in code |
| `app.js` | The front end: ask bar, missions, rehearsal, live runs, approvals |

### Local models are the backbone

Every mission runs on the Mac's own models, called by role through the harness (`bridge/kh_model.py`): specialist, worker, checker. Claude Code is the coach. It sees a ticket when the local models are stuck and answers with one rule (`bridge/kh_coach.py`, instructions in `bridge/COACH.md`). The rule must pass the same trial as a rule the Mac wrote itself.

| Mission | What it leaves behind |
|---|---|
| Run a solution | Facts with quotes in that solution's ledger. A solution is a brief in `bridge/solutions.json` or one drafted on the Mac, never code |
| Design a new solution | A brief on the shelf, after approval |
| Write training rows | Rows in `rows.jsonl`. One document in ten is sealed for the exam |
| Train and test an adapter | An adapter with a verdict. It needs 3 more right answers than the base model |
| Learn from failures | A playbook rule with a before and after score. It needs a gain of 2 of 16 |

All of it lives in `logs/hub-lab/` on the Mac. The evening run (Improve page) is off until switched on, and it approves nothing.

Rehearse starts nothing. "Run on the Mac" appears when `/api/bridge/health` reports the flow runner. Missions run in `bridge/kh_flows.py` on the Mac, one JSON file per mission in `logs/hub-flows/`, so closing the page changes nothing and a restarted bridge can resume. Test the runner with no model and no Mac: `python3 bridge/test_flows.py`.

## Pages

| Page | What it does |
|---|---|
| Command center | Live totals (raw store, live bank, sources, atoms), the 9-stage pipeline map, a trigger for the selected stage, download jobs, run console |
| Knowledge pipeline | Each stage with what it runs, its output, its guard rule and its trigger |
| Sources | The 84-source collector registry with health, files and last run; run any source |
| Raw store | Raw files by domain and folder; promote a folder to live (starts extraction on the next kb_sync) |
| Agent builder | Drag blocks onto a canvas, connect typed ports, run the flow in waves. Templates: CVN 79 cost capture loop, grounded FM answer, new source to served knowledge, ask to tested script |
| Harness | The nine ask2script stages; write a spec from an ask, approve a run to build and verify |
| Runs | Every trigger with its full log (local storage) |
| Architecture | How a click becomes a job, and the guard at each hop |

## Modes

* **Demo** (default): no bridge configured. Triggers play simulations built from the real stage logs over the real catalog snapshot (`lib/snapshot.json`).
* **Live**: `BRIDGE_URL`, `BRIDGE_TOKEN` and `HUB_PASS` set on Vercel and the bridge reachable. Triggers start real jobs on the Mac; the console polls the job log.

## Security

* The browser never holds the bridge token. `/api/bridge/*` adds it server-side and forwards only the routes in its allowlist. It refuses a POST that comes from another site.
* Live POSTs are refused unless `HUB_PASS` is set; `HUB_PASS` turns on the sign-in page (`/login`) for the whole hub. The cookie is signed with `HUB_PASS`, so changing it signs every browser out.
* The bridge (`bridge/knowledgehub_bridge.py`) listens on 127.0.0.1, checks a bearer token in constant time, and runs only whitelisted actions as fixed argv lists (no shell). Parameters are validated: source ids against `sources.json` (manual-only refused), raw paths against `^\d\d-...` with no `..`, run ids against the harness pattern, kb_sync minutes clamped to 1-120, at most 3 jobs at once.
* Promote copies, never moves, and never overwrites.

## Go live

1. On the Mac, double-click `bridge/Start-KnowledgeHub-Bridge.command`. It copies the bridge into `/Volumes/AI_DATA/apps/knowledgehub-bridge/`, keeps the old files in a dated folder, creates `bridge.env` with a random token, starts the bridge on :8790 and opens Tailscale Funnel on :10000.
2. In Vercel, project `knowledgehub`, add env vars `BRIDGE_URL` (the Funnel URL), `BRIDGE_TOKEN` (from `bridge.env`) and `HUB_PASS`, then redeploy.

## Develop

```
npm install
npm run dev        # demo mode
npm run build
```

Refresh the catalog snapshot from the Mac by regenerating `lib/snapshot.json` (sources, raw and live inventory).

## Round 2 pages

| Page | What it shows | Bridge route |
|---|---|---|
| Monitor | Downloads in progress with progress bars (USAspending DB zips against their known sizes, every `.part` file), last line of each collector log, live tail of any log | `GET /downloads`, `GET /logs/<name>` |
| Search | The agents' own retrieval: `search_knowledge_base` (hybrid pgvector + keyword, with authority tier) or `recall_claims` (verified claims) | `POST /search` (read-only, query 3-500 chars, collection DOD-FM or K12) |
| Models | Ollama installed and loaded models, memory used against the 56 GB governor ceiling, mlx server on :8082, harness roles from `contract.json` | `GET /models` |

Sources and Raw store now read live from the bridge when it is online (`/sources` every minute, `/inventory` every 5 minutes) and fall back to the snapshot otherwise. Search runs through `bridge/kh_search.py` with the agent-server venv, so the bridge itself stays stdlib.
