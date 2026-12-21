"use client";
import { ArrowUpRight, ChevronRight } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { ResponsiveContainer, Tooltip, Treemap } from "recharts";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel } from "@/components/hud/Panel";
import { useJobs } from "@/components/JobsProvider";
import { useBridge } from "@/components/useBridge";
import { useRawInventory } from "@/components/useRawInventory";
import { accounted, issues, JBOOK_ID, yearRange } from "@/lib/rawinv";
import { type Inv, RAW as SNAP, rawByDomain, SNAPSHOT_AT, sum } from "@/lib/data";
import { gb, num } from "@/lib/format";
import { STAGES } from "@/lib/pipeline";

const PALETTE = ["var(--chart-1)", "var(--chart-3)", "var(--chart-2)", "var(--chart-4)", "var(--chart-5)", "var(--raw)", "var(--brand)", "var(--ok)"];

type Cell = { x: number; y: number; width: number; height: number; name: string; depth: number; root?: { name: string }; index: number; size?: number; fill?: string };
function TreeCell(p: Cell & { onPick: (n: string) => void; colorFor: (d: string) => string }) {
  const { x, y, width: w, height: h, name, depth } = p;
  if (depth !== 2 || w < 2 || h < 2) return null;
  const dom = name.split("/")[0];
  const c = p.colorFor(dom);
  return (
    <g onClick={() => p.onPick(name)} style={{ cursor: "pointer" }}>
      <rect x={x + 1} y={y + 1} width={w - 2} height={h - 2} rx={2} fill={c} fillOpacity={0.16} stroke={c} strokeOpacity={0.55} />
      {w > 90 && h > 34 && (
        <>
          <text x={x + 8} y={y + 18} className="fill-[var(--foreground)] text-[11px] font-medium">{name.split("/").slice(1).join("/").slice(0, Math.floor(w / 7))}</text>
          <text x={x + 8} y={y + 32} className="fill-[var(--muted-foreground)] font-mono text-[10px]">{gb(p.size ?? 0)}</text>
        </>
      )}
    </g>
  );
}

export default function Raw() {
  const { start } = useJobs();
  const live = useBridge<{ raw: Inv[]; at: string }>("inventory", 300000);
  const RAW = live.data?.raw ?? SNAP;
  const total = sum(RAW);
  const promote = STAGES.find(s => s.id === "promote")!;
  const domains = rawByDomain(RAW);
  const [pick, setPick] = useState<string>();
  const colorFor = (d: string) => PALETTE[Math.max(0, domains.findIndex(x => x.path === d)) % PALETTE.length];
  const tree = useMemo(
    () => domains.map(d => ({ name: d.path, children: RAW.filter(r => r.path.startsWith(`${d.path}/`) && r.bytes > 0).map(r => ({ name: r.path, size: r.bytes })) })).filter(d => d.children.length),
    [RAW, domains],
  );
  const picked = RAW.find(r => r.path === pick);
  const { inv } = useRawInventory();
  const detail = (id: string) => inv.domains.find(x => x.id === id);
  const href = (id: string) => (id === JBOOK_ID ? "/jbooks" : `/raw/${id}`) as "/jbooks";
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-8">
      <PageHeader
        index="04"
        section="Knowledge / Raw store"
        title="Originals,"
        accent="untouched"
        description={<>Every file as published, filed by source with provenance. <span className="mono text-text">kb_sync</span> skips this tree; promoting a folder into its live domain is the deliberate step that starts extraction. {live.data ? `Live count ${live.data.at.slice(11, 16)}.` : `Snapshot ${SNAPSHOT_AT.slice(0, 16).replace("T", " ")}.`}</>}
        meta={[["Files", num(total.files)], ["Volume", gb(total.bytes)], ["Domains", domains.length], ["Folders", RAW.length]]}
      />
      <Panel label="Volume map" code="AREA = BYTES · CLICK TO INSPECT" status="live" bodyClassName="p-2">
        <div className="h-[440px]">
          <ResponsiveContainer width="100%" height="100%">
            <Treemap data={tree} dataKey="size" isAnimationActive animationDuration={700} content={<TreeCell x={0} y={0} width={0} height={0} name="" depth={0} index={0} onPick={setPick} colorFor={colorFor} />}>
              <Tooltip content={({ payload }) => {
                const d = payload?.[0]?.payload as { name?: string; size?: number } | undefined;
                return d?.name ? <div className="rounded-[12px] border border-line bg-popover px-3 py-2 text-xs"><div className="mono">{d.name}</div><div className="hud-label mt-1">{gb(d.size ?? 0)}</div></div> : null;
              }} />
            </Treemap>
          </ResponsiveContainer>
        </div>
        {picked && (
          <div className="mt-2 flex flex-wrap items-center gap-4 border-t border-line/70 px-3 pt-3 pb-1 text-sm">
            <span className="hud-label">Selected</span><span className="mono text-text">{picked.path}</span>
            <span className="font-mono text-xs text-mute">{num(picked.files)} files · {gb(picked.bytes)}</span>
            <button type="button" className="btn btn-primary ml-auto" onClick={() => start("promote.raw", `Promote ${picked.path}`, { path: picked.path }, promote.demo)}>
              <ArrowUpRight size={13} />Promote to live
            </button>
          </div>
        )}
      </Panel>
      <Panel label="Inventory and integrity" code={`SCAN ${inv.generated.slice(0, 16).replace("T", " ")}${inv.full_hash ? " · SHA-256" : ""}`} status="ok" flush>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[980px] text-sm">
            <thead>
              <tr className="border-b border-line/70">
                {["Domain", "Files", "Volume", "Years", "Verified", "Issues", "Location", ""].map(h => <th key={h} className="hud-label px-4 py-2.5 text-left">{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {inv.domains.filter(x => x.files > 0).map(x => {
                const is = issues(x);
                const jb = x.id === JBOOK_ID ? inv.jbook : null;
                const verified = jb ? `${num(jb.catalog.verified)}/${num(jb.catalog.downloaded)} catalog` : x.ledger.entries ? `${num(accounted(x.ledger))}/${num(x.ledger.entries)} ledger` : "no ledger";
                const flags = [is.zero && `${is.zero} empty`, is.truncated && `${is.truncated} truncated`, is.overwritten && `${is.overwritten} overwritten`, is.missing && `${is.missing} missing`, is.partial && `${is.partial} downloading`].filter(Boolean) as string[];
                return (
                  <tr key={x.id} className="border-b border-line/40 last:border-0 hover:bg-[var(--glass)]">
                    <td className="px-4 py-2.5"><Link href={href(x.id)} className="font-medium text-text hover:text-brand">{x.id}</Link></td>
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono tabular-nums text-text">{num(jb ? jb.catalog.verified + jb.catalog.not_in_catalog : x.files)}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono tabular-nums text-text">{gb(x.bytes)}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs text-text">{yearRange(x) ?? ""}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs text-text">{verified}</td>
                    <td className="px-4 py-2.5 text-xs">{flags.length ? flags.map(f => <span key={f} className="mr-1.5 inline-block whitespace-nowrap rounded-full border border-warn/60 px-2 py-0.5 font-mono text-warn">{f}</span>) : <span className="font-mono text-ok">clean</span>}</td>
                    <td className="max-w-[320px] px-4 py-2.5"><span className="mono block truncate text-xs text-text" title={x.path}>{x.path.replace("/Volumes/AI_DATA/knowledge-bank/DOD-FM-Knowledge-Bank", "…")}</span></td>
                    <td className="px-4 py-2.5"><Link href={href(x.id)} className="text-brand" aria-label={`Open ${x.id}`}><ChevronRight size={16} /></Link></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Panel>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {domains.map((d, i) => (
          <Panel key={d.path} delay={i * 0.03} label={<span style={{ color: colorFor(d.path) }}>{d.path}</span>} code={`${num(d.files)} · ${gb(d.bytes)}`}>
            {detail(d.path) && (() => {
              const x = detail(d.path)!; const yr = yearRange(x); const t = Object.entries(x.types).slice(0, 4);
              return (
                <div className="mb-3 flex flex-col gap-2">
                  <span className="mono truncate text-xs text-text" title={x.path}>{x.path}</span>
                  <div className="flex flex-wrap gap-1.5 text-xs">
                    {yr && <span className="chip">{yr}</span>}
                    {t.map(([e, n]) => <span key={e} className="chip"><span className="mono">{e}</span>{num(n)}</span>)}
                  </div>
                  <Link href={href(x.id)} className="inline-flex items-center gap-1 text-xs font-semibold text-brand hover:text-brand-2">{x.id === JBOOK_ID ? "Open the J-book library" : "Open inventory"}<ChevronRight size={13} /></Link>
                </div>
              );
            })()}
            <div className="mb-3 h-1 overflow-hidden rounded-full bg-line/60">
              <div className="h-full rounded-full" style={{ width: `${(d.bytes / total.bytes) * 100}%`, background: colorFor(d.path), boxShadow: `0 0 10px ${colorFor(d.path)}` }} />
            </div>
            <div className="flex flex-col">
              {RAW.filter(r => r.path.startsWith(`${d.path}/`)).sort((a, b) => b.bytes - a.bytes).slice(0, 10).map(r => (
                <div key={r.path} className="group flex items-center gap-2 border-b border-line/30 py-1.5 text-xs last:border-0">
                  <span className="mono flex-1 truncate text-text">{r.path.slice(d.path.length + 1)}</span>
                  <span className="font-mono tabular-nums text-mute">{num(r.files)} · {gb(r.bytes)}</span>
                  <button type="button" title="Promote to live (starts extraction on next kb_sync)" className="text-brand transition hover:text-brand-2"
                    onClick={() => start("promote.raw", `Promote ${r.path}`, { path: r.path }, promote.demo)}>
                    <ArrowUpRight size={14} />
                  </button>
                </div>
              ))}
            </div>
          </Panel>
        ))}
      </div>
    </div>
  );
}
