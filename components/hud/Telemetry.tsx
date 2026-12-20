"use client";
import { useEffect, useState } from "react";
import { sum } from "@/lib/data";
import { useCatalog } from "../useCatalog";
import { gb } from "@/lib/format";
import { useJobs } from "../JobsProvider";

// Thin mission-control strip under the header: UTC clock, link state and a scrolling telemetry tape.
export function Telemetry() {
  const { bridge, jobs } = useJobs();
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    setNow(new Date());
    const t = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(t);
  }, []);
  const { sources: SOURCES, raw: RAW, live: LIVE } = useCatalog();
  const raw = sum(RAW), live = sum(LIVE);
  const running = jobs.filter(j => j.status === "running" || j.status === "queued").length;
  const items: [string, string][] = [
    ["MISSION", "MACLLP"],
    ["HOST", "MAC STUDIO M3 ULTRA · 96 GB"],
    ["VOLUME", "/Volumes/AI_DATA"],
    ["SOURCES", `${SOURCES.length} REGISTERED`],
    ["RAW STORE", gb(raw.bytes).toUpperCase()],
    ["LIVE BANK", gb(live.bytes).toUpperCase()],
    ["ATOMS", "5.77M"],
    ["CLAIMS", "48,958 VERIFIED"],
    ["JOBS", `${running} RUNNING · ${jobs.length} THIS SESSION`],
    ["EMBED", "NOMIC-EMBED-TEXT"],
    ["INDEX", "PGVECTOR + FTS"],
    ["CEILING", "OLLAMA 56 GB"],
  ];
  const tape = items.map(([k, v]) => (
    <span key={k} className="flex shrink-0 items-center gap-2 pr-8">
      <span className="text-mute/70">{k}</span>
      <span className="text-text/85">{v}</span>
      <span className="text-line">/</span>
    </span>
  ));
  return (
    <div className="relative flex h-7 items-center overflow-hidden border-b border-line/70 bg-background/60 font-mono text-[10.5px] uppercase tracking-[0.14em] backdrop-blur">
      <div className="z-10 flex h-full shrink-0 items-center gap-3 border-r border-line/70 bg-background/90 px-4">
        <span className={`size-1.5 rounded-full ${bridge.online ? "bg-ok" : "bg-warn"} pulse`} />
        <span className="text-text/85">{bridge.online ? (bridge.writable ? "LINK UP" : "LINK · READ-ONLY") : "SIM"}</span>
        <span className="tabular-nums text-mute">{now ? `${now.toISOString().slice(11, 19)} UTC` : "--:--:-- UTC"}</span>
      </div>
      <div className="flex min-w-0 flex-1 overflow-hidden [mask-image:linear-gradient(90deg,transparent,black_4%,black_96%,transparent)]">
        <div className="kh-marquee flex shrink-0 pl-6">{tape}{tape}</div>
      </div>
    </div>
  );
}
