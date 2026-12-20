"use client";
import { type Inv, LIVE as SNAP_LIVE, RAW as SNAP_RAW, SOURCES as SNAP_SOURCES, type Source } from "@/lib/data";
import { useBridge } from "./useBridge";

// One source of truth for catalog data: live from the Mac when the bridge answers,
// the build-time snapshot otherwise. Shared query keys, so every widget polls once.
export function useCatalog() {
  const src = useBridge<{ sources: Source[] }>("sources", 60_000);
  const inv = useBridge<{ raw: Inv[]; live: Inv[]; at: string }>("inventory", 300_000);
  return {
    sources: src.data?.sources ?? SNAP_SOURCES,
    raw: inv.data?.raw ?? SNAP_RAW,
    live: inv.data?.live ?? SNAP_LIVE,
    at: inv.data?.at,
    isLive: !!(src.data || inv.data),
  };
}
