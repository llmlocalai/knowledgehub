// When HUB_PASS is set, the whole hub asks for HTTP Basic auth (user HUB_USER, default "owner").
// Live triggers are refused outright unless HUB_PASS is set (see the bridge proxy), so a public
// deployment without a password can only ever run demo simulations.
import { NextRequest, NextResponse } from "next/server";

export function middleware(req: NextRequest) {
  const pass = process.env.HUB_PASS;
  if (!pass) return NextResponse.next();
  const user = process.env.HUB_USER || "owner";
  const h = req.headers.get("authorization") || "";
  if (h.startsWith("Basic ")) {
    const [u, p] = atob(h.slice(6)).split(":");
    if (u === user && p === pass) return NextResponse.next();
  }
  return new NextResponse("Authentication required", { status: 401, headers: { "WWW-Authenticate": 'Basic realm="KnowledgeHub"' } });
}

export const config = { matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"] };
