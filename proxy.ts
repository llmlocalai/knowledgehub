// When HUB_PASS is set, every page and API route needs the sign-in cookie from /login.
// Live triggers are refused outright unless HUB_PASS is set (see the bridge proxy), so a public
// deployment without a password can only ever run demo simulations.
import { type NextRequest, NextResponse } from "next/server";
import { COOKIE, validSession } from "@/lib/session";

export function proxy(req: NextRequest) {
  const pass = process.env.HUB_PASS;
  const path = req.nextUrl.pathname;
  // The sign-in page and the theme it uses are the only things open to a visitor without the password.
  const open = path === "/login" || path === "/logout" || path === "/foundry-app/theme.css" || path === "/foundry-app/i18n.js" || path.startsWith("/foundry-app/fonts/");
  if (!pass || open) return NextResponse.next();
  if (validSession(req.cookies.get(COOKIE)?.value, pass)) return NextResponse.next();
  // A page goes to the sign-in form. Data and scripts get a plain 401 that the pages recognize.
  const isPage = req.method === "GET" && !path.startsWith("/api/") && (req.headers.get("accept") ?? "").includes("text/html");
  if (!isPage) return NextResponse.json({ error: "sign in first", signin: true }, { status: 401, headers: { "Cache-Control": "no-store" } });
  const to = new URL("/login", req.url);
  if (path !== "/") to.searchParams.set("next", path + req.nextUrl.search);
  return NextResponse.redirect(to);
}

// The bridge route checks the cookie itself, so it is left out here: each request then counts as one function run, not two.
export const config = { matcher: ["/((?!api/bridge/|_next/static|_next/image|favicon.ico|icon.svg|apple-icon.png|manifest.webmanifest).*)"] };
