"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, Boxes, Cpu, Database, FolderArchive, GitBranch, Gauge, LayoutDashboard, ListChecks, Puzzle, Search, Wrench } from "lucide-react";
import { useJobs } from "./JobsProvider";

const NAV = [
  { href: "/", label: "Command center", icon: LayoutDashboard },
  { href: "/pipeline", label: "Knowledge pipeline", icon: GitBranch },
  { href: "/sources", label: "Sources", icon: Database },
  { href: "/raw", label: "Raw store", icon: FolderArchive },
  { href: "/monitor", label: "Monitor", icon: Gauge },
  { href: "/search", label: "Search", icon: Search },
  { href: "/models", label: "Models", icon: Cpu },
  { href: "/builder", label: "Agent builder", icon: Puzzle },
  { href: "/harness", label: "Harness", icon: Wrench },
  { href: "/runs", label: "Runs", icon: ListChecks },
  { href: "/architecture", label: "Architecture", icon: Boxes },
];

export default function Sidebar() {
  const path = usePathname();
  const { bridge, jobs } = useJobs();
  const running = jobs.filter(j => j.status === "running" || j.status === "queued").length;
  return (
    <aside className="w-60 shrink-0 border-r border-line bg-panel p-4 flex flex-col gap-1 sticky top-0 h-screen">
      <div className="mb-4">
        <div className="text-lg font-semibold tracking-tight">KnowledgeHub</div>
        <div className="text-xs text-mute">MACLLP command center</div>
      </div>
      {NAV.map(({ href, label, icon: Icon }) => {
        const active = href === "/" ? path === "/" : path.startsWith(href);
        return (
          <Link key={href} href={href}
            className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm ${active ? "bg-panel2 text-text border border-line" : "text-mute hover:text-text"}`}>
            <Icon size={16} />{label}
            {href === "/runs" && running > 0 && <span className="ml-auto chip text-accent border-accent">{running}</span>}
          </Link>
        );
      })}
      <div className="mt-auto card p-3 text-xs">
        <div className="flex items-center gap-2">
          <Activity size={14} className={bridge.online ? "text-ok" : "text-warn"} />
          <span className="font-medium">{bridge.online ? "Live: Mac bridge" : "Demo mode"}</span>
        </div>
        <div className="text-mute mt-1 leading-snug">
          {bridge.online ? `Triggers run on ${bridge.host ?? "the Mac Studio"}.` : "Triggers run simulations over the real catalog. Set BRIDGE_URL, BRIDGE_TOKEN and HUB_PASS to go live."}
        </div>
      </div>
    </aside>
  );
}
