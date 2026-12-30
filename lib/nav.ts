import type { Route } from "next";
import { Activity, BookCopy, BookMarked, Armchair, BookOpen, Boxes, Building2, ClipboardList, Cpu, Database, FolderArchive, Footprints, Gauge, GitBranch, Hammer, HelpCircle, Lightbulb, ListChecks, type LucideIcon, Network, Map as MapIcon, Medal, PackageCheck, RefreshCw, Rocket, Search, SlidersHorizontal, Split, TrendingUp } from "lucide-react";

export type NavItem = { href: Route; label: string; icon: LucideIcon; hint?: string };

// Views the command center draws itself. Each has its own address; the 3D building stays loaded between them.
export const VIEWS: Record<string, string> = { "/": "building", "/map": "map", "/solutions": "solutions", "/tuning": "tuning", "/improve": "improve", "/missions": "missions", "/guide": "guide", "/steps": "steps", "/tracker": "tracker", "/trees": "play", "/plan": "plan", "/fmr": "fmr", "/facts": "facts", "/install": "setup", "/build": "build", "/desk": "desk" };
export const viewPath = (view: string) => Object.keys(VIEWS).find(p => VIEWS[p] === view) ?? (view === "building" ? "/" : `/#${view}`);

const v = (href: string, label: string, icon: LucideIcon): NavItem => ({ href: href as Route, label, icon });
export const MAIN: NavItem[] = [
  v("/", "Building", Building2), v("/desk", "Your desk", Armchair), v("/loops", "Loops", RefreshCw), v("/evolution", "Evolution", TrendingUp), v("/build", "Build it", Hammer), v("/steps", "Step by step", Footprints), v("/tracker", "Tracker", Activity), v("/solutions", "Solutions", Lightbulb),
  v("/missions", "Missions", Rocket),
];
export const MENUS: { label: string; items: NavItem[] }[] = [
  {
    label: "Lab",
    items: [
      { href: "/tuning" as Route, label: "Tuning", icon: SlidersHorizontal, hint: "Teach the local model, then test it" },
      { href: "/improve" as Route, label: "Improve", icon: TrendingUp, hint: "One rule at a time, kept only when it helps" },
    ],
  },
  {
    label: "Learn",
    items: [
      { href: "/trees" as Route, label: "Decision trees", icon: Split, hint: "Which way? 14 trees, every step" },
      { href: "/guide" as Route, label: "How it works", icon: HelpCircle, hint: "The whole path with live measures" },
      { href: "/map" as Route, label: "Map", icon: MapIcon, hint: "All blocks, plugged together" },
    ],
  },
  {
    label: "Library",
    items: [
      { href: "/catalog" as Route, label: "Source book", icon: BookCopy, hint: "Every source: state, value, use" },
      { href: "/brain" as Route, label: "Brain", icon: Network, hint: "Ships, budgets and dollars, linked" },
      { href: "/plan" as Route, label: "Download plan", icon: ClipboardList, hint: "What, why, where, how and who" },
      { href: "/fmr" as Route, label: "FMR master list", icon: BookMarked, hint: "Every paragraph, with its page" },
      { href: "/facts" as Route, label: "Gold facts", icon: Medal, hint: "Checked six ways, approved by you" },
      { href: "/search", label: "Search", icon: Search, hint: "Ask the knowledge base" },
      { href: "/sources", label: "Collectors", icon: Database, hint: "Collect one or all" },
      { href: "/raw", label: "Raw store", icon: FolderArchive, hint: "Original files, by domain" },
      { href: "/jbooks", label: "J-books", icon: BookOpen, hint: "Budget justification books" },
      { href: "/pipeline", label: "Pipeline", icon: GitBranch, hint: "Nine stages, one button each" },
    ],
  },
  {
    label: "System",
    items: [
      { href: "/install" as Route, label: "Install list", icon: PackageCheck, hint: "Programs, models, libraries, keys" },
      { href: "/monitor", label: "Downloads", icon: Gauge, hint: "Transfers and collector logs" },
      { href: "/models", label: "Models", icon: Cpu, hint: "What is loaded in memory" },
      { href: "/runs", label: "Job log", icon: ListChecks, hint: "Jobs started from this browser" },
      { href: "/architecture", label: "Connections", icon: Boxes, hint: "How the site reaches the Mac" },
    ],
  },
];
export const NAV: NavItem[] = [...MAIN, ...MENUS.flatMap(m => m.items)];
export const isActive = (href: string, path: string) => (href === "/" ? path === "/" : path === href || path.startsWith(`${href}/`));
