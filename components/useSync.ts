"use client";
import { useEffect, useSyncExternalStore } from "react";
import { sync } from "@/lib/sync";

export function useSync() {
  useEffect(() => sync.start(), []);
  return useSyncExternalStore(sync.sub, sync.get, sync.empty);
}
