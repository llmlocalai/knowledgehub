"use client";
import { Moon, Search, Sun } from "lucide-react";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import { Badge } from "@/components/ui/badge";
import { Breadcrumb, BreadcrumbItem, BreadcrumbList, BreadcrumbPage, BreadcrumbSeparator } from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { Kbd } from "@/components/ui/kbd";
import { Separator } from "@/components/ui/separator";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { isActive, NAV, NAV_GROUPS } from "@/lib/nav";
import { useJobs } from "./JobsProvider";

export function SiteHeader() {
  const path = usePathname();
  const { bridge } = useJobs();
  const { resolvedTheme, setTheme } = useTheme();
  const item = [...NAV].reverse().find(n => isActive(n.href, path));
  const group = NAV_GROUPS.find(g => g.items.some(i => i.href === item?.href));
  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center gap-2 border-b bg-background/80 backdrop-blur supports-[backdrop-filter]:bg-background/60">
      <div className="flex w-full items-center gap-2 px-4">
        <SidebarTrigger className="-ml-1" />
        <Separator orientation="vertical" className="mr-2 data-[orientation=vertical]:h-4" />
        <Breadcrumb>
          <BreadcrumbList>
            <BreadcrumbItem className="hidden md:block">{group?.label ?? "KnowledgeHub"}</BreadcrumbItem>
            <BreadcrumbSeparator className="hidden md:block" />
            <BreadcrumbItem>
              <BreadcrumbPage>{item?.label ?? "Page"}</BreadcrumbPage>
            </BreadcrumbItem>
          </BreadcrumbList>
        </Breadcrumb>
        <div className="ml-auto flex items-center gap-2">
          <Button variant="outline" size="sm" aria-label="Search or run" className="justify-start text-muted-foreground md:w-56" onClick={() => window.dispatchEvent(new Event("kh:palette"))}>
            <Search />
            <span className="hidden md:inline">Search or run ...</span>
            <Kbd className="ml-auto hidden md:inline-flex">⌘K</Kbd>
          </Button>
          <Badge variant="outline" className="gap-1.5">
            <span className={`size-1.5 rounded-full ${bridge.online ? "bg-ok" : "bg-warn"}`} />
            {bridge.online ? "Live" : "Demo"}
          </Badge>
          <Button variant="ghost" size="icon" aria-label="Toggle theme" onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}>
            <Sun className="hidden dark:block" />
            <Moon className="dark:hidden" />
          </Button>
        </div>
      </div>
    </header>
  );
}
