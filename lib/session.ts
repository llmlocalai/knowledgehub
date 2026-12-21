// The sign-in cookie. It holds an end time and a signature made with HUB_PASS, never the password.
// Changing HUB_PASS signs every browser out.
import { createHash, createHmac, timingSafeEqual } from "node:crypto";

export const COOKIE = "kh_session";
export const LONG = 30 * 24 * 3600; // "keep me signed in"
export const SHORT = 12 * 3600;

const sign = (end: string, pass: string) => createHmac("sha256", pass).update(`kh-session:${end}`).digest("hex");
const same = (a: string, b: string) => timingSafeEqual(createHash("sha256").update(a).digest(), createHash("sha256").update(b).digest());

export const samePassword = same;

export function makeSession(pass: string, seconds: number) {
  const end = String(Math.floor(Date.now() / 1000) + seconds);
  return `${end}.${sign(end, pass)}`;
}

export function validSession(value: string | undefined, pass: string) {
  const [end, sig] = (value ?? "").split(".");
  if (!end || !sig || !/^\d{1,12}$/.test(end) || Number(end) * 1000 < Date.now()) return false;
  return same(sig, sign(end, pass));
}

// Only a path on this site may follow a sign-in.
export function safeNext(next: string | null | undefined) {
  if (!next?.startsWith("/")) return "/";
  try {
    const u = new URL(next, "http://hub.invalid");
    if (u.origin !== "http://hub.invalid" || u.pathname.startsWith("//") || /^\/(login|logout)\b/.test(u.pathname)) return "/";
    return u.pathname + u.search;
  } catch {
    return "/";
  }
}
