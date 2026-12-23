"use client";
import { useQuery } from "@tanstack/react-query";
import { useSync } from "./useSync";

const PARTS: Record<string, string | undefined> = { flows: "flows", runs: "runs", scores: "scores", lab: "lab", models: "models", sources: "sources", inventory: "inventory", downloads: "downloads", desk: "desk" };
const WRAPPED = ["flows", "runs", "sources"]; // the bridge's own routes put these lists in an object

// Read one part of the last sync. This makes no request of its own.
// "raw-inventory" is large and read by two pages only, so it is fetched when one of them opens and kept for an hour.
export function useBridge<T>(path: string): { data: T | null } {
  const { snap } = useSync();
  const part = PARTS[path], online = !!snap?.health.ok;
  const q = useQuery<T>({
    queryKey: ["bridge", path],
    enabled: online && !part,
    staleTime: 3_600_000,
    gcTime: 3_600_000,
    queryFn: async ({ signal }) => {
      const r = await fetch(`/api/bridge/${path}`, { cache: "no-store", signal });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error ?? `HTTP ${r.status}`);
      return d as T;
    },
  });
  if (!online) return { data: null };
  if (!part) return { data: q.data ?? null };
  const v = snap?.[part];
  return { data: v == null ? null : ((WRAPPED.includes(part) ? { [part]: v } : v) as T) };
}
