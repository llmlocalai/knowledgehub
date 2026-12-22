import type { Route } from "next";
import { Activity, BookOpen, Boxes, Building2, Cpu, Database, FolderArchive, Footprints, Gauge, GitBranch, HelpCircle, Lightbulb, ListChecks, type LucideIcon, Map as MapIcon, Rocket, Search, SlidersHorizontal, TrendingUp } from "lucide-react";

export type NavItem = { href: Route; label: string; icon: LucideIcon; hint?: string };

// Views the command center draws itself. Each has its own address; the 3D building stays loaded between them.
export const VIEWS: Record<string, string> = { "/": "building", "/map": "map", "/solutions": "solutions", "/tuning": "tuning", "/improve": "improve", "/missions": "missions", "/guide": "guide", "/steps": "steps", "/tracker": "tracker" };
export const viewPath = (view: string) => Object.keys(VIEWS).find(p => VIEWS[p] === view) ?? (view === "building" ? "/" : `/#${view}`);

const v = (href: string, label: string, icon: LucideIcon): NavItem => ({ href: href as Route, label, icon });
export const MAIN: NavItem[] = [
  v("/", "Building", Building2), v("/steps", "Step by step", Footprints), v("/tracker", "Tracker", Activity), v("/guide", "How it works", HelpCircle), v("/map", "Map", MapIcon), v("/solutions", "Solutions", Lightbulb), v("/tuning", "Tuning", SlidersHorizontal),
  v("/improve", "Improve", TrendingUp), v("/missions", "Missions", Rocket),
];
export const MENUS: { label: string; items: NavItem[] }[] = [
  {
    label: "Library",
    items: [
      { href: "/search", label: "Search", icon: Search, hint: "Ask the knowledge base" },
      { href: "/sources", label: "Sources", icon: Database, hint: "Collect one or all" },
      { href: "/raw", label: "Raw store", icon: FolderArchive, hint: "Original files, by domain" },
      { href: "/jbooks", label: "J-books", icon: BookOpen, hint: "Budget justification books" },
      { href: "/pipeline", label: "Pipeline", icon: GitBranch, hint: "Nine stages, one button each" },
    ],
  },
  {
    label: "System",
    items: [
      { href: "/monitor", label: "Downloads", icon: Gauge, hint: "Transfers and collector logs" },
      { href: "/models", label: "Models", icon: Cpu, hint: "What is loaded in memory" },
      { href: "/runs", label: "Job log", icon: ListChecks, hint: "Jobs started from this browser" },
      { href: "/architecture", label: "Connections", icon: Boxes, hint: "How the site reaches the Mac" },
    ],
  },
];
export const NAV: NavItem[] = [...MAIN, ...MENUS.flatMap(m => m.items)];
export const isActive = (href: string, path: string) => (href === "/" ? path === "/" : path === href || path.startsWith(`${href}/`));
