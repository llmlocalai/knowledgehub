"use client";
import { useSync } from "./useSync";

const PARTS: Record<string, string | undefined> = { flows: "flows", runs: "runs", scores: "scores", lab: "lab", models: "models", sources: "sources", inventory: "inventory", downloads: "downloads", desk: "desk", loops: "loops", catalog: "catalog", "raw-inventory": "raw-inventory", schedule: "schedule", identity: "identity" };
const WRAPPED = ["flows", "runs", "sources"]; // the bridge's own routes put these lists in an object

// Read one part of the last sync. This makes no request of its own.
export function useBridge<T>(path: string): { data: T | null } {
  const { snap } = useSync();
  const part = PARTS[path], v = part && snap?.health.ok ? snap[part] : null;
  return { data: v == null ? null : ((WRAPPED.includes(path) ? { [path]: v } : v) as T) };
}
