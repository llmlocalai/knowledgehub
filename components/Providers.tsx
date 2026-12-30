"use client";
import { ThemeProvider } from "next-themes";
import { Toaster } from "@/components/ui/sonner";
import CommandPalette from "./CommandPalette";
import { JobsProvider } from "./JobsProvider";

export default function Providers({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider attribute="class" defaultTheme="light" enableSystem disableTransitionOnChange>
      <JobsProvider>
        {children}
        <CommandPalette />
        <Toaster position="bottom-right" closeButton />
      </JobsProvider>
    </ThemeProvider>
  );
}
