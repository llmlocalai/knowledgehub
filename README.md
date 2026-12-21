# MACLLP command center (KnowledgeHub)

The command center for the MACLLP local AI stack on the Mac Studio (`/Volumes/AI_DATA`).
One front end for every AI preparation step: collection, the raw store, promotion, extraction,
embedding, indexing, learning, evaluation, the ask-to-script harness, and lego-style agent flows.

## Stack (December 2026)

| Layer | Choice |
|---|---|
| Framework | Next.js 16.5 (App Router, Turbopack, React Compiler, typed routes, `proxy.ts` for auth) |
| UI runtime | React 19.3, TypeScript 7 |
| Design | One theme file, `public/foundry-app/theme.css`: colors for light and dark, three fonts, eight text sizes. The command center, every page and the sign-in page read it |
| Components | A few shadcn/ui parts in `components/ui` (menu, command box, dialog, chart, toast), restyled by the theme |
| Styling | Tailwind CSS 4.3, next-themes for light and dark |
| Data | TanStack Query 5 for every bridge read |
| Charts | Recharts 3 |
| 3D | three.js 0.170 in `public/foundry-app/three` |
| Lint | Biome 2.6 (`npm run lint`), `npm run check:design` |

## One design

* Change a color, font or text size in `theme.css` and it changes everywhere. `npm run check:design` fails when a page brings its own.
* The header, the menu and the status words are in `components/site-header.tsx` and `lib/nav.ts`. The status is one of: Live on the Mac, Live read only, Bridge needs the update, Rehearsal.
* The command center runs in one frame (`components/CommandFrame.tsx`) that stays loaded while you visit other pages. Each of its views has an address: `/`, `/map`, `/solutions`, `/tuning`, `/improve`, `/missions`, `/guide`.

## Command center (3D)

`/` shows the building in `public/foundry-app/` (plain ES modules, three.js 0.170 copied into the folder, no build step).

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

| Menu | Page | What it does | Bridge route |
|---|---|---|---|
| Library | Search | The agents' own search, over passages or verified claims | `POST /search` |
| Library | Sources | The collector registry with health, files and last run. Run any source | `GET /sources` |
| Library | Raw store | Original files by domain and folder. Promote a folder to the live library | `GET /inventory`, `GET /raw-inventory` |
| Library | J-books | Budget justification books checked against their catalog | `GET /raw-inventory` |
| Library | Pipeline | The nine stages, what each runs, its safety rule and its button | `POST /jobs` |
| System | Downloads | Transfers in progress, four download jobs, collector logs | `GET /downloads`, `GET /logs/<name>` |
| System | Models | Loaded and installed models, memory against the 56 GB limit, harness roles. Starts the model services when they are off, with the Mac locked or unlocked (`bridge/kh_services.py`) | `GET /models`, `POST /jobs` |
| System | Job log | Jobs started from this browser, kept on the device | |
| System | Connections | How a click becomes a job, and the safeguards | `GET /health` |

Pipeline status, Agent builder and Harness were removed on December 21, 2026. The building, Solutions and Missions do their work. Old addresses redirect.

## Modes

* **Rehearsal** (default): the Mac is not connected. Buttons play an example log, marked as a rehearsal, over the saved catalog (`lib/snapshot.json`).
* **Live on the Mac**: `BRIDGE_URL`, `BRIDGE_TOKEN` and `HUB_PASS` are set on Vercel and the bridge answers. Buttons start real jobs.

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
npm run dev        # rehearsal
npm run build
```

Refresh the catalog snapshot from the Mac by regenerating `lib/snapshot.json` (sources, raw and live inventory).

Search runs through `bridge/kh_search.py` with the agent-server environment, so the bridge itself uses only the Python standard library.
