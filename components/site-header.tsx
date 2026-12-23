"use client";
import { ChevronDown, MessageCircleQuestion, Moon, Sun, RefreshCw, Search } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect, useRef, useState } from "react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { isActive, MAIN, MENUS, NAV } from "@/lib/nav";
import { sync } from "@/lib/sync";
import { useJobs } from "./JobsProvider";
import { useSync } from "./useSync";
import { useBridge } from "./useBridge";

type Flow = { status: string };
type Run = { status: string; flow?: string };

// The one header. Every page has it, the command center included.
export function SiteHeader() {
  const path = usePathname();
  const { bridge, jobs, mode } = useJobs();
  const { resolvedTheme, setTheme } = useTheme();
  const [ready, setReady] = useState(false);
  const ref = useRef<HTMLElement>(null);
  const flows = useBridge<{ flows: Flow[] }>("flows").data?.flows ?? [];
  const runs = useBridge<{ runs: Run[] }>("runs").data?.runs ?? [];
  const desk = useBridge<{ now: number }>("desk").data;
  const waiting = desk ? desk.now : flows.filter(f => f.status === "waiting").length + runs.filter(r => r.status === "awaiting_approval" && !r.flow).length;
  const models = useBridge<{ ollama?: { installed_error?: string }; mlx_error?: string }>("models").data;
  const asleep = mode.live && (!!models?.ollama?.installed_error || !!models?.mlx_error);
  const { list, busy, error, follow } = useSync();
  const something = mode.live && (follow > 0 || sync.busyOnMac() || jobs.some(j => j.status === "running" && j.mode === "live"));
  const clock = (t: number) => new Date(t).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  useEffect(() => {
    setReady(true);
    window.KH_TR?.start(); // after React has taken over the page, so both agree on the text
    const el = ref.current;
    if (!el) return;
    const o = new ResizeObserver(() => document.documentElement.style.setProperty("--hd", `${el.offsetHeight}px`));
    o.observe(el);
    return () => o.disconnect();
  }, []);
  const [left, setLeft] = useState(0);
  useEffect(() => {
    const look = () => setLeft(window.KH_TR?.zh ? window.KH_TR.waiting().length : 0);
    look();
    window.addEventListener("kh:zh", look); window.addEventListener("storage", look); window.addEventListener("kh:lang", look);
    return () => { window.removeEventListener("kh:zh", look); window.removeEventListener("storage", look); window.removeEventListener("kh:lang", look); };
  }, []);
  const zh = ready && !!window.KH_TR?.zh;
  const dark = ready && resolvedTheme === "dark";
  const tab = (href: string) => ({ href: href as "/", "aria-current": isActive(href, path) ? ("page" as const) : undefined });
  return (
    <header ref={ref} className="kh-header">
      <title>{`${NAV.find(n => isActive(n.href, path))?.label ?? "Page not found"} | MACLLP command center`}</title>
      <Link href="/" prefetch={false} className="kh-title">MACLLP <em>command center</em></Link>
      <nav className="kh-seg" aria-label="Pages">
        {MAIN.map(n => (
          <Link key={n.href} prefetch={false} className="btn" {...tab(n.href)}>{n.label}{n.label === "Your desk" && waiting > 0 ? ` (${waiting})` : ""}</Link>
        ))}
        {MENUS.map(m => {
          const here = m.items.find(i => isActive(i.href, path));
          return (
            <DropdownMenu key={m.label} modal={false}>
              <DropdownMenuTrigger className="btn" aria-current={here ? "page" : undefined}>{m.label}<ChevronDown size={13} /></DropdownMenuTrigger>
              <DropdownMenuContent align="start" className="w-72">
                {m.items.map(({ href, label, hint, icon: Icon }) => (
                  <DropdownMenuItem key={href} asChild>
                    <Link href={href} prefetch={false} aria-current={isActive(href, path) ? "page" : undefined}><Icon /><span><b>{label}</b><small>{hint}</small></span></Link>
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
          );
        })}
      </nav>
      <div className="kh-tools">
        <Link href="/models" prefetch={false} className="kh-mode" style={{ color: asleep || error ? "var(--bad)" : mode.live ? "var(--ok)" : "var(--mag)" }} title={error || (asleep ? "The Mac is connected. One of its model servers is off." : "") || bridge.health?.detail || (ready && mode.live ? `Next automatic sync ${clock(sync.next())}` : undefined)}>{asleep && !error ? "Models off" : mode.label}</Link>
        <button type="button" className={`btn ${list.length ? "btn-primary" : ""}`} disabled={busy} title={list.length ? `Send ${list.length} waiting and read the Mac now` : "Read the Mac now"} onClick={() => sync.now()}><RefreshCw size={13} />{busy ? "Syncing" : list.length ? `Sync now (${list.length})` : "Sync now"}</button>
        {something && <button type="button" className="btn" aria-pressed={follow > 0} title="Look every 15 seconds for up to 10 minutes" onClick={() => sync.follow(follow === 0)}>{follow > 0 ? "Following" : "Follow"}</button>}
        <button type="button" className="btn btn-ask" title="Ask how, where, why, who and what comes next" onClick={() => window.dispatchEvent(new Event("kh:guide"))}><MessageCircleQuestion size={14} />Ask the guide</button>
        <button type="button" className="btn" aria-label="Search or run a command" title="Search or run a command (⌘K)" onClick={() => window.dispatchEvent(new Event("kh:palette"))}><Search size={14} /></button>
        <div className="kh-lang" role="group" aria-label="Language" data-en>
          <button type="button" className="btn" aria-pressed={!zh} title="English" onClick={() => zh && window.KH_TR?.set("en")}>EN</button>
          <button type="button" className="btn" aria-pressed={zh} title={left ? `${left} 句新内容还没有中文。点“立即同步”，本机模型会翻译。` : "整个网站显示中文"} onClick={() => !zh && window.KH_TR?.set("zh")}>中文{zh && left > 0 ? ` (${left})` : ""}</button>
        </div>
        <button type="button" className="btn" aria-label={dark ? "Light" : "Dark"} title={dark ? "Light" : "Dark"} onClick={() => setTheme(dark ? "light" : "dark")}>{dark ? <Sun size={14} /> : <Moon size={14} />}</button>
        {bridge.health?.login && <form method="post" action="/logout"><button type="submit" className="btn">Sign out</button></form>}
      </div>
    </header>
  );
}
