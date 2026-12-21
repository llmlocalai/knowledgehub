"use client";
import { Activity, BrainCircuit, LogOut } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuBadge,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar";
import { isActive, NAV, NAV_GROUPS } from "@/lib/nav";
import { useJobs } from "./JobsProvider";

// shadcn sidebar-07 pattern: collapses to icons (⌘B), groups by area, bridge status in the footer.
export function AppSidebar(props: React.ComponentProps<typeof Sidebar>) {
  const path = usePathname();
  const { bridge, jobs } = useJobs();
  const running = jobs.filter(j => j.status === "running" || j.status === "queued").length;
  return (
    <Sidebar collapsible="icon" {...props}>
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" asChild>
              <Link href="/">
                <div className="kh-logo relative flex aspect-square size-8 items-center justify-center rounded-md border border-brand/40 bg-brand/10 text-brand">
                  <BrainCircuit className="size-4" />
                </div>
                <div className="grid flex-1 text-left text-sm leading-tight">
                  <span className="truncate font-semibold tracking-tight">KnowledgeHub</span>
                  <span className="truncate font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">MACLLP · Mission control</span>
                </div>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent>
        {NAV_GROUPS.map(g => (
          <SidebarGroup key={g.label}>
            <SidebarGroupLabel className="font-mono text-[10px] uppercase tracking-[0.18em]">{g.label}</SidebarGroupLabel>
            <SidebarMenu>
              {g.items.map(({ href, label, icon: Icon }) => (
                <SidebarMenuItem key={href}>
                  <SidebarMenuButton asChild isActive={isActive(href, path)} tooltip={label} className="kh-nav">
                    <Link href={href}>
                      <Icon />
                      <span className="flex-1">{label}</span>
                      <span className="font-mono text-[10px] text-muted-foreground group-data-[collapsible=icon]:hidden">{String(NAV.findIndex(n => n.href === href) + 1).padStart(2, "0")}</span>
                    </Link>
                  </SidebarMenuButton>
                  {href === "/runs" && running > 0 && <SidebarMenuBadge className="text-brand">{running}</SidebarMenuBadge>}
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroup>
        ))}
      </SidebarContent>
      <SidebarFooter>
        <SidebarMenu>
          {bridge.login && (
            <SidebarMenuItem>
              <form method="post" action="/logout">
                <SidebarMenuButton type="submit" tooltip="Sign out"><LogOut /><span>Sign out</span></SidebarMenuButton>
              </form>
            </SidebarMenuItem>
          )}
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" tooltip={bridge.online ? "Live: Mac bridge" : "Demo mode"} className="cursor-default">
              <Activity className={bridge.online ? "text-ok" : "text-warn"} />
              <div className="grid flex-1 text-left text-xs leading-tight">
                <span className="font-medium">{bridge.online ? (bridge.writable ? "Live: Mac bridge" : "Live · read-only") : "Demo mode"}</span>
                <span className="truncate text-muted-foreground">{bridge.online ? (bridge.writable ? `Triggers run on ${bridge.host ?? "the Mac Studio"}` : "Set HUB_PASS to enable triggers") : "Triggers simulate over the real catalog"}</span>
              </div>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}
