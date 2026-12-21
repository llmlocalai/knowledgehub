import type { Route } from "next";
import { Activity, BookOpen, Boxes, Cpu, Database, FolderArchive, Gauge, GitBranch, LayoutDashboard, ListChecks, type LucideIcon, Puzzle, Search, Wrench } from "lucide-react";

export type NavItem = { href: Route; label: string; icon: LucideIcon };
export const NAV_GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: "Knowledge",
    items: [
      { href: "/", label: "Command center", icon: LayoutDashboard },
      { href: "/status", label: "Pipeline status", icon: Activity },
      { href: "/pipeline", label: "Knowledge pipeline", icon: GitBranch },
      { href: "/sources", label: "Sources", icon: Database },
      { href: "/raw", label: "Raw store", icon: FolderArchive },
      { href: "/jbooks", label: "J-book library", icon: BookOpen },
      { href: "/monitor", label: "Monitor", icon: Gauge },
    ],
  },
  {
    label: "AI",
    items: [
      { href: "/search", label: "Search", icon: Search },
      { href: "/models", label: "Models", icon: Cpu },
      { href: "/builder", label: "Agent builder", icon: Puzzle },
      { href: "/harness", label: "Harness", icon: Wrench },
    ],
  },
  {
    label: "Operations",
    items: [
      { href: "/runs", label: "Runs", icon: ListChecks },
      { href: "/architecture", label: "Architecture", icon: Boxes },
    ],
  },
];
export const NAV: NavItem[] = NAV_GROUPS.flatMap(g => g.items);
export const isActive = (href: string, path: string) => (href === "/" ? path === "/" : path.startsWith(href));
