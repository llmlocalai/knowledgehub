"use client";
import { ChevronDown, Search } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect, useRef, useState } from "react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { HELP, isActive, MAIN, MENUS, NAV } from "@/lib/nav";
import { useJobs } from "./JobsProvider";
import { useBridge } from "./useBridge";

type Flow = { status: string };
type Run = { status: string; flow?: string };

// The one header. Every page has it, the command center included.
export function SiteHeader() {
  const path = usePathname();
  const { bridge, mode } = useJobs();
  const { resolvedTheme, setTheme } = useTheme();
  const [ready, setReady] = useState(false);
  const ref = useRef<HTMLElement>(null);
  const flows = useBridge<{ flows: Flow[] }>("flows", 15000).data?.flows ?? [];
  const runs = useBridge<{ runs: Run[] }>("runs", 15000).data?.runs ?? [];
  const waiting = flows.filter(f => f.status === "waiting").length + runs.filter(r => r.status === "awaiting_approval" && !r.flow).length;
  const models = useBridge<{ ollama?: { installed_error?: string } }>("models", 30000).data;
  const asleep = mode.live && !!models?.ollama?.installed_error;
  useEffect(() => {
    setReady(true);
    const el = ref.current;
    if (!el) return;
    const o = new ResizeObserver(() => document.documentElement.style.setProperty("--hd", `${el.offsetHeight}px`));
    o.observe(el);
    return () => o.disconnect();
  }, []);
  const dark = ready && resolvedTheme === "dark";
  const tab = (href: string) => ({ href: href as "/", "aria-current": isActive(href, path) ? ("page" as const) : undefined });
  return (
    <header ref={ref} className="kh-header">
      <title>{`${NAV.find(n => isActive(n.href, path))?.label ?? "Page not found"} | MACLLP command center`}</title>
      <Link href="/" className="kh-title">MACLLP <em>command center</em></Link>
      <nav className="kh-seg" aria-label="Pages">
        {MAIN.map(n => (
          <Link key={n.href} className="btn" {...tab(n.href)}>{n.label}{n.label === "Missions" && waiting > 0 ? ` (${waiting})` : ""}</Link>
        ))}
        {MENUS.map(m => {
          const here = m.items.find(i => isActive(i.href, path));
          return (
            <DropdownMenu key={m.label} modal={false}>
              <DropdownMenuTrigger className="btn" aria-current={here ? "page" : undefined}>{m.label}<ChevronDown size={13} /></DropdownMenuTrigger>
              <DropdownMenuContent align="start" className="w-72">
                {m.items.map(({ href, label, hint, icon: Icon }) => (
                  <DropdownMenuItem key={href} asChild>
                    <Link href={href} aria-current={isActive(href, path) ? "page" : undefined}><Icon /><span><b>{label}</b><small>{hint}</small></span></Link>
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
          );
        })}
        <Link className="btn" {...tab(HELP.href)}>{HELP.label}</Link>
      </nav>
      <div className="kh-tools">
        <Link href="/models" className="kh-mode" style={{ color: asleep ? "var(--bad)" : mode.live ? "var(--ok)" : "var(--mag)" }} title={asleep ? "The Mac is connected. Its model server is off." : bridge.detail}>{asleep ? "Live, models off" : mode.label}</Link>
        <button type="button" className="btn" aria-label="Search or run a command" title="Search or run a command (⌘K)" onClick={() => window.dispatchEvent(new Event("kh:palette"))}><Search size={14} /></button>
        <button type="button" className="btn" onClick={() => setTheme(dark ? "light" : "dark")}>{dark ? "Light" : "Dark"}</button>
        {bridge.login && <form method="post" action="/logout"><button type="submit" className="btn">Sign out</button></form>}
      </div>
    </header>
  );
}
