"use client";
import { useEffect, useState } from "react";
import { useJobs } from "./JobsProvider";

// GET a bridge route while the bridge is online; refresh every `every` ms. Returns null in demo mode.
export function useBridge<T>(path: string, every = 15000): { data: T | null; error?: string; loading: boolean } {
  const { bridge } = useJobs();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string>();
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    if (!bridge.online) { setData(null); return; }
    let alive = true;
    const load = async () => {
      setLoading(true);
      try {
        const r = await fetch(`/api/bridge/${path}`, { cache: "no-store" });
        const d = await r.json();
        if (!alive) return;
        if (!r.ok) setError(d.error ?? `HTTP ${r.status}`); else { setData(d); setError(undefined); }
      } catch (e) { if (alive) setError(String(e)); }
      finally { if (alive) setLoading(false); }
    };
    load();
    const t = setInterval(load, every);
    return () => { alive = false; clearInterval(t); };
  }, [bridge.online, path, every]);
  return { data, error, loading };
}
