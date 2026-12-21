"use client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ThemeProvider } from "next-themes";
import { useState } from "react";
import { Toaster } from "@/components/ui/sonner";
import CommandPalette from "./CommandPalette";
import { JobsProvider } from "./JobsProvider";

export default function Providers({ children }: { children: React.ReactNode }) {
  const [qc] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: true, staleTime: 5_000 } } }));
  return (
    <ThemeProvider attribute="class" defaultTheme="light" enableSystem disableTransitionOnChange>
      <QueryClientProvider client={qc}>
          <JobsProvider>
            {children}
            <CommandPalette />
            <Toaster position="bottom-right" closeButton />
          </JobsProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}
