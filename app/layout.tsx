import "./globals.css";
import type { Metadata, Viewport } from "next";
import { cookies } from "next/headers";
import { Analytics } from "@vercel/analytics/next";
import { SpeedInsights } from "@vercel/speed-insights/next";
import { AppSidebar } from "@/components/app-sidebar";
import Providers from "@/components/Providers";
import { Starfield } from "@/components/hud/Starfield";
import { SiteHeader } from "@/components/site-header";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";

export const metadata: Metadata = {
  title: "KnowledgeHub | MACLLP command center",
  description: "Central hub for collection, raw store, extraction, embedding, indexing, harness and agentic workflows on the Mac Studio.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#0a0d14" },
    { media: "(prefers-color-scheme: light)", color: "#f7f5f0" },
  ],
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const sidebarOpen = (await cookies()).get("sidebar_state")?.value !== "false";
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <Starfield />
        <div className="kh-aurora" aria-hidden />
        <Providers>
          <SidebarProvider defaultOpen={sidebarOpen}>
            <AppSidebar />
            <SidebarInset className="min-w-0 bg-transparent">
              <SiteHeader />
              <div className="flex-1 min-w-0 px-6 py-8 lg:px-10">{children}</div>
            </SidebarInset>
          </SidebarProvider>
        </Providers>
        <Analytics />
        <SpeedInsights />
      </body>
    </html>
  );
}
