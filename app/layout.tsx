import "./globals.css";
import { Analytics } from "@vercel/analytics/next";
import { SpeedInsights } from "@vercel/speed-insights/next";
import type { Metadata, Viewport } from "next";
import { CommandFrame } from "@/components/CommandFrame";
import { Guide } from "@/components/Guide";
import Providers from "@/components/Providers";
import { SiteHeader } from "@/components/site-header";

export const metadata: Metadata = {
  description: "Sources, knowledge base, models, harness, agents and missions on the Mac Studio.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#080b10" },
    { media: "(prefers-color-scheme: light)", color: "#f1ece2" },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script src={`/foundry-app/i18n.js?v=${(process.env.VERCEL_GIT_COMMIT_SHA ?? "0").slice(0, 10)}`} /></head>
      <body>
        <Providers>
          <SiteHeader />
          <CommandFrame />
          {children}
          <Guide />
        </Providers>
        <Analytics />
        <SpeedInsights />
      </body>
    </html>
  );
}
