"use client";
import { Activity, BrainCircuit } from "lucide-react";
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
import { isActive, NAV_GROUPS } from "@/lib/nav";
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
                <div className="flex aspect-square size-8 items-center justify-center rounded-lg bg-sidebar-primary text-sidebar-primary-foreground">
                  <BrainCircuit className="size-4" />
                </div>
                <div className="grid flex-1 text-left text-sm leading-tight">
                  <span className="truncate font-semibold">KnowledgeHub</span>
                  <span className="truncate text-xs text-muted-foreground">MACLLP command center</span>
                </div>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent>
        {NAV_GROUPS.map(g => (
          <SidebarGroup key={g.label}>
            <SidebarGroupLabel>{g.label}</SidebarGroupLabel>
            <SidebarMenu>
              {g.items.map(({ href, label, icon: Icon }) => (
                <SidebarMenuItem key={href}>
                  <SidebarMenuButton asChild isActive={isActive(href, path)} tooltip={label}>
                    <Link href={href}>
                      <Icon />
                      <span>{label}</span>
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
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" tooltip={bridge.online ? "Live: Mac bridge" : "Demo mode"} className="cursor-default">
              <Activity className={bridge.online ? "text-ok" : "text-warn"} />
              <div className="grid flex-1 text-left text-xs leading-tight">
                <span className="font-medium">{bridge.online ? "Live: Mac bridge" : "Demo mode"}</span>
                <span className="truncate text-muted-foreground">{bridge.online ? `Triggers run on ${bridge.host ?? "the Mac Studio"}` : "Triggers simulate over the real catalog"}</span>
              </div>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}
