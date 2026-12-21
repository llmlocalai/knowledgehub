import { COOKIE } from "@/lib/session";

export function POST(req: Request) {
  const site = req.headers.get("sec-fetch-site");
  if (site && site !== "same-origin") return new Response("cross-site request refused", { status: 403 });
  return new Response(null, { status: 303, headers: { Location: "/login?out=1", "Set-Cookie": `${COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0` } });
}
