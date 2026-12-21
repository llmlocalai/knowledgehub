import snap from "./raw-inventory.json";

// Detailed raw-store inventory written on the Mac by bridge/raw_inventory.py
// (/Volumes/AI_DATA/logs/raw-inventory.json). Served live at /api/bridge/raw-inventory;
// this bundled copy is the fallback while the bridge is offline.

export type Count = { files: number; bytes: number };
export type Folder = { path: string } & Count;
export type Ledger = {
  entries: number;
  verified: number;
  missing: number;
  size_mismatch: number;
  sha_mismatch: number;
  sha_checked: boolean;
  archived?: number;
  kept_as_duplicate?: number;
  kept_in_live?: number;
  overwritten_paths?: number;
  overwritten_versions?: number;
  overwritten_entries?: number;
  overwritten_recovered?: number;
  overwritten_examples?: string[];
  missing_examples: string[];
};
export type Domain = {
  id: string;
  path: string;
  files: number;
  bytes: number;
  newest: number | null;
  types: Record<string, number>;
  years: Record<string, Count>;
  name_years?: Record<string, Count>;
  folders: Folder[];
  subfolders: Folder[];
  largest: { path: string; bytes: number }[];
  support?: Count;
  integrity: {
    zero_byte: string[];
    zero_byte_count: number;
    truncated: { path: string; bytes: number }[];
    truncated_count: number;
    partial: { path: string; bytes: number; modified: number }[];
  };
  ledger: Ledger;
  sources: { id: string; title: string; health: string | null; last_run: string | null; total_files: number | null }[];
};
export type JBook = {
  root: string;
  template: string;
  example: string;
  catalog: {
    file: string;
    entries: number;
    downloaded: number;
    failed: number;
    verified: number;
    missing: number;
    mismatch: number;
    not_in_catalog: number;
    missing_examples: string[];
    mismatch_examples: string[];
    not_in_catalog_examples: string[];
  };
  failed: { id: string; fy: string; cycle: string; org: string; name: string; url: string; http: string; note: string }[];
  fy_org: Record<string, Record<string, number>>;
  org_approp: Record<string, Record<string, number>>;
  cycles: Record<string, number>;
  support: { path: string; files: number }[];
};
export type RawInventory = {
  generated: string;
  root: string;
  full_hash: boolean;
  seconds: number;
  domains: Domain[];
  jbook: JBook | null;
  totals: Count;
};

export const RAW_INV = snap as unknown as RawInventory;
export const JBOOK_ID = "11-Budget-Justification";

export const label = (id: string) => id.replace(/^\d\d-/, "").replace(/-/g, " ");
export const shortOrg = (o: string) =>
  o
    .replace(/^\d\d_/, "")
    .replace(/-/g, " ")
    .replace("DoW OSD Summary", "OSD summary");
export const shortApp = (a: string) =>
  a
    .replace(/^\d\d_/, "")
    .replace(/-/g, " ")
    .replace("RDTandE", "RDT&E");

// Problems worth a badge: anything that is not a clean, ledger-verified file.
export function issues(d: Domain) {
  const l = d.ledger;
  // Ledger versions that share a file name: each one counts as recovered once a file with its SHA-256 exists anywhere in the domain.
  const unrecovered = (l.overwritten_entries ?? 0) - (l.overwritten_recovered ?? 0);
  return {
    zero: d.integrity.zero_byte_count,
    truncated: d.integrity.truncated_count,
    partial: d.integrity.partial.length,
    missing: l.missing,
    mismatch: l.size_mismatch + l.sha_mismatch,
    overwritten: Math.max(0, unrecovered),
  };
}

// Ledger entries whose content is on disk: verified in place, plus recovered overwritten versions.
export const accounted = (l: Ledger) => l.verified + (l.overwritten_recovered ?? 0);

// Fiscal years when paths carry "FY2024"; otherwise the edition or report year in file names.
export const yearSeries = (d: Domain) => {
  const fy = Object.values(d.years).reduce((s, v) => s + v.files, 0);
  const ny = Object.values(d.name_years ?? {}).reduce((s, v) => s + v.files, 0);
  return fy >= Math.max(3, ny * 0.25) ? { kind: "fy" as const, years: d.years } : { kind: "name" as const, years: d.name_years ?? {} };
};
export const yearRange = (d: Domain) => {
  const { kind, years } = yearSeries(d);
  const ys = Object.keys(years).sort();
  const p = kind === "fy" ? "FY" : "";
  return ys.length ? (ys.length === 1 ? `${p}${ys[0]}` : `${p}${ys[0]}-${kind === "fy" ? ys[ys.length - 1].slice(2) : ys[ys.length - 1]}`) : null;
};
