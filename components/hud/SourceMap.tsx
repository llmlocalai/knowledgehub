"use client";
import type { Source } from "@/lib/data";

const COLOR: Record<string, string> = { ok: "var(--ok)", degraded: "var(--warn)", barren: "var(--warn)", needs_review: "var(--warn)", failing: "var(--bad)", manual: "var(--mag)" };
const NAME: Record<string, string> = { ok: "Healthy", degraded: "Degraded", barren: "Finds nothing", quiet: "Quiet", failing: "Failing", manual: "By hand", paused: "Paused", needs_review: "Needs review", needs_endpoint_review: "Needs review" };
const key = (s: Source) => (s.manual ? "manual" : s.health ?? "");
export const healthColor = (s: Source) => COLOR[key(s)] ?? "var(--ink2)";
export const healthName = (s: Source) => NAME[key(s)] ?? (key(s) ? key(s).replaceAll("_", " ") : "Not run yet");
export const domainOf = (s: Source) => s.dest.replace(/^_raw\//, "").split("/")[0];

// One row per domain, one square per source, colored by health. A row filters the list beside it.
export function SourceMap({ sources, active, onDomain }: { sources: Source[]; active?: string; onDomain: (d?: string) => void }) {
  const groups = new Map<string, Source[]>();
  for (const s of sources) groups.set(domainOf(s), [...(groups.get(domainOf(s)) ?? []), s]);
  const kinds = [...new Map(sources.map(s => [healthName(s), healthColor(s)])).entries()];
  return (
    <div>
      <div className="grid gap-1 md:grid-cols-2 md:gap-x-8 2xl:grid-cols-1">
      {[...groups.entries()].sort((a, b) => a[0].localeCompare(b[0])).map(([d, list]) => (
        <button type="button" key={d} aria-pressed={active === d} onClick={() => onDomain(active === d ? undefined : d)}
          className={`grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 border px-2.5 py-2 text-left text-sm ${active === d ? "border-link bg-ink" : "border-transparent hover:border-line"}`}>
          <span className="truncate" title={d}>{d.replaceAll("-", " ")}</span>
          <span className="flex max-w-[190px] flex-wrap justify-end gap-[3px]">
            {list.map(s => <i key={s.id} title={`${s.title}: ${healthName(s)}`} className="size-3" style={{ background: healthColor(s) }} />)}
          </span>
        </button>
      ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 border-t border-line pt-3 text-xs">{kinds.map(([n, c]) => <span key={n} className="flex items-center gap-1.5"><i className="size-3" style={{ background: c }} />{n}</span>)}</div>
    </div>
  );
}
