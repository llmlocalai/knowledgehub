// Server-side proxy to the Mac bridge. The token lives only in server env (BRIDGE_TOKEN);
// the browser never sees it. Only the routes below are forwarded.
import { type NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const ALLOWED = [/^health$/, /^jobs$/, /^jobs\/[a-z0-9-]{4,40}$/, /^inventory$/, /^sources$/, /^logs$/, /^logs\/[a-z0-9-]{2,40}$/, /^downloads$/, /^models$/, /^search$/];
const POST_OK = [/^jobs$/, /^search$/];

async function forward(req: NextRequest, path: string[]) {
  const sub = path.join("/");
  if (!ALLOWED.some(r => r.test(sub))) return NextResponse.json({ error: "route not allowed" }, { status: 404 });
  const base = process.env.BRIDGE_URL;
  const token = process.env.BRIDGE_TOKEN;
  if (!base || !token) {
    return NextResponse.json({ ok: false, mode: "demo", detail: "BRIDGE_URL / BRIDGE_TOKEN not set: demo mode" }, { status: sub === "health" ? 200 : 503 });
  }
  if (req.method === "POST" && !POST_OK.some(r => r.test(sub))) return NextResponse.json({ error: "method not allowed" }, { status: 405 });
  if (req.method === "POST" && !process.env.HUB_PASS) {
    return NextResponse.json({ error: "live triggers are disabled until HUB_PASS is set on the deployment" }, { status: 403 });
  }
  const url = `${base.replace(/\/$/, "")}/${sub}${req.nextUrl.search}`;
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), 10000);
  try {
    const r = await fetch(url, {
      method: req.method,
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: req.method === "POST" ? await req.text() : undefined,
      signal: ctrl.signal,
      cache: "no-store",
    });
    const text = await r.text();
    return new NextResponse(text, { status: r.status, headers: { "Content-Type": "application/json" } });
  } catch (e) {
    return NextResponse.json({ ok: false, mode: "offline", detail: `bridge unreachable: ${String(e)}` }, { status: sub === "health" ? 200 : 502 });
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
