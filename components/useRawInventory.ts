"use client";
import { RAW_INV, type RawInventory } from "@/lib/rawinv";
import { useBridge } from "./useBridge";

// Live raw inventory from the Mac when the bridge answers, the bundled scan otherwise.
export function useRawInventory() {
  const q = useBridge<RawInventory>("raw-inventory", 300_000);
  return { inv: q.data ?? RAW_INV, isLive: !!q.data };
}
