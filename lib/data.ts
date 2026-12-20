import snap from "./snapshot.json";

export type Source = {
  id: string; title: string; method: string; dest: string; tier: number | null; cadence: string | null;
  raw: boolean; manual: boolean; confidence: string | null; health: string | null;
  last_run: string | null; total_files: number | null; last_count: number | null;
};
export type Inv = { path: string; files: number; bytes: number };

export const SNAPSHOT_AT: string = snap.generated;
export const SOURCES: Source[] = snap.sources as Source[];
export const RAW: Inv[] = snap.raw as Inv[];
export const LIVE: Inv[] = snap.live as Inv[];

export const sum = (xs: Inv[]) => xs.reduce((a, x) => ({ files: a.files + x.files, bytes: a.bytes + x.bytes }), { files: 0, bytes: 0 });

export const domainOf = (p: string) => p.split("/")[0];
export const rawByDomain = (raw: Inv[] = RAW) => {
  const m = new Map<string, Inv>();
  for (const r of raw) {
    const d = domainOf(r.path);
    if (d.startsWith("_") || !/^\d/.test(d)) continue;
    const c = m.get(d) ?? { path: d, files: 0, bytes: 0 };
    c.files += r.files; c.bytes += r.bytes; m.set(d, c);
  }
  return [...m.values()].sort((a, b) => a.path.localeCompare(b.path));
};
