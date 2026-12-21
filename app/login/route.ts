// The sign-in page. Plain HTML and one form, so it works in any browser and with password managers.
import type { NextRequest } from "next/server";
import { COOKIE, LONG, makeSession, SHORT, safeNext, samePassword, validSession } from "@/lib/session";

export const dynamic = "force-dynamic";

// Wrong tries per address. Kept in memory, so each server instance counts its own.
const WINDOW = 10 * 60_000;
const LIMIT = 8;
const tries = new Map<string, { n: number; since: number }>();
const who = (req: NextRequest) => req.headers.get("x-real-ip") ?? req.headers.get("x-forwarded-for")?.split(",")[0].trim() ?? "local";
const esc = (s: string) => s.replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const go = (to: string, cookie?: string) => new Response(null, { status: 303, headers: { Location: to, "Cache-Control": "no-store", ...(cookie ? { "Set-Cookie": cookie } : {}) } });

export function GET(req: NextRequest) {
  const pass = process.env.HUB_PASS;
  const q = req.nextUrl.searchParams;
  const next = safeNext(q.get("next"));
  if (!pass || validSession(req.cookies.get(COOKIE)?.value, pass)) return go(next);
  return page(next, q.get("out") ? "You are signed out." : "", 200);
}

export async function POST(req: NextRequest) {
  const pass = process.env.HUB_PASS;
  const site = req.headers.get("sec-fetch-site");
  if (site && site !== "same-origin") return new Response("cross-site request refused", { status: 403 });
  let f: FormData;
  try { f = await req.formData(); } catch { return page("/", "That form could not be read. Try again.", 400, true); }
  const next = safeNext(String(f.get("next") ?? ""));
  if (!pass) return go(next);
  const now = Date.now();
  for (const [k, v] of tries) if (now - v.since > WINDOW) tries.delete(k);
  const id = who(req);
  const t = tries.get(id) ?? { n: 0, since: now };
  if (t.n >= LIMIT) return page(next, "Too many wrong tries. Wait ten minutes, then try again.", 429, true);
  if (!samePassword(String(f.get("password") ?? ""), pass)) {
    tries.set(id, { n: t.n + 1, since: t.since });
    await new Promise(r => setTimeout(r, 700));
    return page(next, "That password is not right. Try again.", 401, true);
  }
  tries.delete(id);
  const keep = f.get("keep") === "on";
  const secure = (req.headers.get("x-forwarded-proto") ?? req.nextUrl.protocol).startsWith("https") ? "; Secure" : "";
  return go(next, `${COOKIE}=${makeSession(pass, keep ? LONG : SHORT)}; Path=/; HttpOnly; SameSite=Lax${secure}${keep ? `; Max-Age=${LONG}` : ""}`);
}

function page(next: string, note: string, status: number, bad = false) {
  const html = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Sign in | MACLLP command center</title><link rel="icon" href="/icon.svg">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600&family=IBM+Plex+Sans:wght@400;500;600&family=Instrument+Serif:ital@0;1&display=swap">
<style>
:root{color-scheme:light;--bg:#f1ece2;--pan:#f6f2ea;--stage:#e6dfd1;--ink:#17150f;--hair:rgba(23,21,15,.26);--acc:#c92f14;--acc2:#1f3fb5;--bad:#b3231a;--on:#fff}
@media(prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#080b10;--pan:#111620;--stage:#0a0e16;--ink:#f4f7fc;--hair:#4a5c7a;--acc:#ff8a3a;--acc2:#4cc9ea;--bad:#ff8b7f;--on:#0a0e15}}
*{box-sizing:border-box}body{margin:0;min-height:100svh;display:grid;grid-template-columns:minmax(0,1.15fr) minmax(360px,1fr);background:var(--bg);color:var(--ink);font:400 16px/1.5 "IBM Plex Sans",system-ui,sans-serif;-webkit-font-smoothing:antialiased}
.art{background:var(--stage);border-right:1.5px solid var(--ink);display:grid;place-items:center;padding:40px;overflow:hidden}.art svg{width:min(560px,100%);height:auto}
main{display:grid;align-content:center;padding:40px clamp(24px,6vw,84px)}form{max-width:400px;width:100%}
h1{font:400 clamp(40px,4.4vw,58px)/1.02 "Instrument Serif",Georgia,serif;margin:0 0 12px;letter-spacing:-.01em}h1 em{color:var(--acc);display:block}p{margin:0 0 28px}
label.l{display:block;font:600 13px/1.2 "IBM Plex Mono",ui-monospace,monospace;margin-bottom:8px}.in{display:flex;border:1.5px solid var(--ink);background:var(--pan)}.in:focus-within{outline:2px solid var(--acc2);outline-offset:2px}
.in input{flex:1;min-width:0;height:50px;border:0;background:none;color:inherit;font:inherit;font-size:17px;padding:0 14px;outline:0}.in button{border:0;border-left:1px solid var(--hair);background:none;color:inherit;font:500 13px "IBM Plex Mono",monospace;padding:0 14px;cursor:pointer}
.ck{display:flex;gap:10px;align-items:center;margin:16px 0 22px;cursor:pointer}.ck input{width:18px;height:18px;accent-color:var(--acc2);margin:0}
.go{width:100%;height:52px;border:0;background:var(--acc);color:var(--on);font:600 15px "IBM Plex Sans",sans-serif;cursor:pointer}.go:hover{filter:brightness(1.1)}.go:disabled{opacity:.6;cursor:default}
.note{border:1.5px solid var(--acc2);padding:10px 13px;margin:0 0 20px;font-size:15px}.note.bad{border-color:var(--bad);color:var(--bad)}:focus-visible{outline:2px solid var(--acc2);outline-offset:2px}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
@media(max-width:820px){body{grid-template-columns:minmax(0,1fr);grid-template-rows:auto 1fr}.art{border:0;border-bottom:1.5px solid var(--ink);padding:20px}.art svg{max-width:300px}main{align-content:start;padding-top:32px}form{margin:auto}}
</style></head><body>
<div class="art" aria-hidden="true">${building()}</div>
<main><form method="post" action="/login"><h1>MACLLP <em>command center</em></h1><p>Sign in to run missions on the Mac Studio.</p>
${note ? `<div class="note${bad ? " bad" : ""}" role="${bad ? "alert" : "status"}" id="note">${esc(note)}</div>` : ""}
<input type="hidden" name="next" value="${esc(next)}"><input class="vh" type="text" name="username" value="owner" autocomplete="username" tabindex="-1" aria-hidden="true" readonly>
<label class="l" for="pw">Password</label><div class="in"><input id="pw" name="password" type="password" autocomplete="current-password" required autofocus${bad ? ' aria-invalid="true" aria-describedby="note"' : ""}><button type="button" id="see" aria-pressed="false" aria-controls="pw">Show</button></div>
<label class="ck"><input type="checkbox" name="keep" checked> Keep me signed in for 30 days</label>
<button class="go" id="go">Sign in</button></form></main>
<script>
if(top!==self)top.location=location.href;
var p=document.getElementById("pw"),s=document.getElementById("see"),g=document.getElementById("go");
s.onclick=function(){var on=p.type==="password";p.type=on?"text":"password";s.textContent=on?"Hide":"Show";s.setAttribute("aria-pressed",on);p.focus()};
document.forms[0].onsubmit=function(){p.type="password";g.disabled=true;g.textContent="Signing in…"};
addEventListener("pageshow",function(){g.disabled=false;g.textContent="Sign in"});
</script></body></html>`;
  return new Response(html, { status, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Frame-Options": "SAMEORIGIN", "Referrer-Policy": "same-origin" } });
}

// Eight rooms as blocks on one plate, the plan of the building behind the door.
function building() {
  const P = (x: number, y: number, z: number) => `${(280 + (x - y) * 40).toFixed(1)},${(150 + (x + y) * 21 - z * 34).toFixed(1)}`;
  const box = (x: number, y: number, z: number, w: number, d: number, h: number, c: string) => {
    const face = (pts: string[], k: string) => `<polygon points="${pts.join(" ")}" fill="${k}" stroke="#17150f" stroke-width="1.3" stroke-linejoin="round"/>`;
    const t = z + h;
    return face([P(x, y + d, t), P(x + w, y + d, t), P(x + w, y + d, z), P(x, y + d, z)], `color-mix(in srgb,${c} 82%,#17150f)`)
      + face([P(x + w, y, t), P(x + w, y + d, t), P(x + w, y + d, z), P(x + w, y, z)], `color-mix(in srgb,${c} 66%,#17150f)`)
      + face([P(x, y, t), P(x + w, y, t), P(x + w, y + d, t), P(x, y + d, t)], c);
  };
  const colors = ["#2f9e8f", "#3f6fd1", "#d9662b", "#8a5bd0", "#c9408f", "#e0a92e", "#4c9a4a", "#d9432f"];
  const tall = [1, 1.7, 1.3, 0.8, 1.5, 0.9, 1.2, 2];
  let s = box(-0.4, -0.4, -0.35, 6.8, 6.2, 0.35, "#f6f2ea");
  const cells = colors.map((c, i) => ({ c, h: tall[i], x: (i % 3) * 2.05, y: Math.floor(i / 3) * 1.9 })).sort((a, b) => a.x + a.y - b.x - b.y);
  for (const { c, h, x, y } of cells) {
    s += box(x, y, 0, 1.75, 1.55, h, c);
    for (const [a, b] of [[0.25, 0.22], [1.05, 0.22], [0.25, 0.9], [1.05, 0.9]]) s += box(x + a, y + b, h, 0.42, 0.4, 0.16, c);
  }
  return `<svg viewBox="22 40 540 440" role="presentation">${s}</svg>`;
}
