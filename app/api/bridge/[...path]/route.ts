// Server-side proxy to the Mac bridge. The token lives only in server env (BRIDGE_TOKEN);
// the browser never sees it. Only the routes below are forwarded.
import { type NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";
// Search runs embeddings + pgvector + rerank on the Mac and can take over a minute.
export const maxDuration = 120;

const ALLOWED = [/^health$/, /^jobs$/, /^jobs\/[a-z0-9-]{4,40}$/, /^inventory$/, /^raw-inventory$/, /^sources$/, /^logs$/, /^logs\/[a-z0-9-]{2,40}$/, /^downloads$/, /^models$/, /^search$/, /^jobs\/[a-z0-9-]{4,40}\/cancel$/, /^flows$/, /^flows\/\d{8}-\d{6}-[a-f0-9]{6}(\/signal)?$/, /^runs$/, /^runs\/\d{8}-\d{6}-[a-z0-9-]{1,80}$/, /^scores$/, /^lab$/, /^solutions\/[a-z0-9][a-z0-9-]{1,40}$/, /^playbook$/, /^autopilot$/, /^coach$/];
const POST_OK = [/^jobs$/, /^search$/, /^jobs\/[a-z0-9-]{4,40}\/cancel$/, /^flows$/, /^flows\/[0-9a-f-]+\/signal$/, /^playbook$/, /^autopilot$/, /^coach$/];

async function forward(req: NextRequest, path: string[]) {
  const sub = path.join("/");
  if (!ALLOWED.some(r => r.test(sub))) return NextResponse.json({ error: "route not allowed" }, { status: 404 });
  const base = process.env.BRIDGE_URL;
  const token = process.env.BRIDGE_TOKEN;
  if (!base || !token) {
    return NextResponse.json({ ok: false, mode: "demo", writable: false, login: !!process.env.HUB_PASS, detail: "BRIDGE_URL / BRIDGE_TOKEN not set on this deployment" }, { status: sub === "health" ? 200 : 503 });
  }
  if (req.method === "POST" && !POST_OK.some(r => r.test(sub))) return NextResponse.json({ error: "method not allowed" }, { status: 405 });
  // The browser sends the saved password with every request, so another site must not be able to post on the owner's behalf.
  const site = req.headers.get("sec-fetch-site");
  if (req.method === "POST" && site && site !== "same-origin") return NextResponse.json({ error: "cross-site request refused" }, { status: 403 });
  if (req.method === "POST" && !process.env.HUB_PASS) {
    return NextResponse.json({ error: "live triggers are disabled until HUB_PASS is set on the deployment" }, { status: 403 });
  }
  const url = `${base.replace(/\/$/, "")}/${sub}${req.nextUrl.search}`;
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), sub === "search" ? 100_000 : 12_000);
  try {
    const r = await fetch(url, {
      method: req.method,
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: req.method === "POST" ? await req.text() : undefined,
      signal: ctrl.signal,
      cache: "no-store",
    });
    const text = await r.text();
    if (sub === "health" && r.ok) {
      // Tell the browser whether live triggers are allowed on this deployment.
      try {
        return NextResponse.json({ ...JSON.parse(text), writable: !!process.env.HUB_PASS, login: !!process.env.HUB_PASS });
      } catch {}
    }
    return new NextResponse(text, { status: r.status, headers: { "Content-Type": "application/json" } });
  } catch (e) {
    const why = ctrl.signal.aborted ? "timed out" : String(e);
    return NextResponse.json({ ok: false, mode: "offline", writable: false, login: !!process.env.HUB_PASS, error: `bridge unreachable: ${why}`, detail: `bridge unreachable: ${why}` }, { status: sub === "health" ? 200 : 502 });
  } finally {
    clearTimeout(t);
  }
}

export async function GET(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return forward(req, (await ctx.params).path);
}
export async function POST(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return forward(req, (await ctx.params).path);
}
