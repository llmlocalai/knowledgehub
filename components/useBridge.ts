"use client";
import { useQuery } from "@tanstack/react-query";
import { useJobs } from "./JobsProvider";

// GET a bridge route while the bridge is online and refetch every `every` ms.
// Returns null data in demo mode so pages fall back to their snapshot.
export function useBridge<T>(path: string, every = 15000): { data: T | null; error?: string; loading: boolean } {
  const { bridge } = useJobs();
  const q = useQuery<T>({
    queryKey: ["bridge", path],
    enabled: bridge.online,
    refetchInterval: every,
    queryFn: async ({ signal }) => {
      const r = await fetch(`/api/bridge/${path}`, { cache: "no-store", signal });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error ?? `HTTP ${r.status}`);
      return d as T;
    },
  });
  return { data: bridge.online ? (q.data ?? null) : null, error: q.error ? String(q.error.message) : undefined, loading: q.isFetching };
}
