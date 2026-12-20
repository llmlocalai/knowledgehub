import "./globals.css";
import type { Metadata } from "next";
import { JobsProvider } from "@/components/JobsProvider";
import Sidebar from "@/components/Sidebar";

export const metadata: Metadata = {
  title: "KnowledgeHub | MACLLP command center",
  description: "Central hub for collection, raw store, extraction, embedding, indexing, harness and agentic workflows on the Mac Studio.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <JobsProvider>
          <div className="flex min-h-screen">
            <Sidebar />
            <main className="flex-1 min-w-0 p-6">{children}</main>
          </div>
        </JobsProvider>
      </body>
    </html>
  );
}
