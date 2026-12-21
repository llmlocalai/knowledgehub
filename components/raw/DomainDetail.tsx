"use client";
import { Check, Copy, FolderTree } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";
import { PageHeader } from "@/components/hud/PageHeader";
import { Panel, Stat } from "@/components/hud/Panel";
import { useJobs } from "@/components/JobsProvider";
import { type ChartConfig, ChartContainer, ChartLegend, ChartLegendContent, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";
import { useRawInventory } from "@/components/useRawInventory";
import { gb, num } from "@/lib/format";
import { accounted, type Domain, issues, JBOOK_ID, yearSeries, type JBook, label, shortApp, shortOrg, yearRange } from "@/lib/rawinv";

const ORG_COLORS = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)", "var(--chart-4)", "var(--chart-5)", "var(--raw)"];
const tone = (n: number, bad = false) => (n === 0 ? "var(--ok)" : bad ? "var(--bad)" : "var(--warn)");

export function CopyPath({ path }: { path: string }) {
  const [ok, setOk] = useState(false);
  return (
    <div className="flex min-w-0 items-center gap-2 rounded-[12px] border border-line bg-[var(--code-bg)] px-3 py-2">
      <FolderTree size={14} className="shrink-0 text-brand" />
      <code className="mono min-w-0 flex-1 truncate text-[13px] text-[var(--code-text)]" title={path}>
        {path}
      </code>
      <button
        type="button"
        title="Copy path"
        className="shrink-0 text-brand transition hover:text-brand-2"
        onClick={() => {
          navigator.clipboard?.writeText(path);
          setOk(true);
          setTimeout(() => setOk(false), 1400);
        }}
      >
        {ok ? <Check size={14} /> : <Copy size={14} />}
      </button>
    </div>
  );
}

function Bars({ rows, total }: { rows: { path: string; files: number; bytes: number }[]; total: number }) {
  return (
    <div className="flex flex-col">
      {rows.map((r) => (
        <div key={r.path} className="border-b border-line/40 py-2 last:border-0">
          <div className="flex items-center gap-3 text-sm">
            <span className="mono min-w-0 flex-1 truncate text-text" title={r.path}>
              {r.path}
            </span>
            <span className="font-mono text-xs tabular-nums text-text">{num(r.files)} files</span>
            <span className="w-20 text-right font-mono text-xs tabular-nums text-text">{gb(r.bytes)}</span>
          </div>
          <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-line/60">
            <div className="h-full rounded-full bg-brand" style={{ width: `${Math.max(0.6, (r.bytes / Math.max(1, total)) * 100)}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}

function YearChart({ d, jb }: { d: Domain; jb: JBook | null }) {
  if (jb) {
    const orgs = Object.keys(jb.org_approp);
    const config = Object.fromEntries(orgs.map((o, i) => [o, { label: shortOrg(o), color: ORG_COLORS[i % ORG_COLORS.length] }])) satisfies ChartConfig;
    const data = Object.entries(jb.fy_org).map(([fy, m]) => ({ fy: fy.replace("FY", ""), ...m }));
    return (
      <ChartContainer config={config} className="h-[300px] w-full">
        <BarChart data={data} margin={{ left: 0, right: 8, top: 8 }}>
          <CartesianGrid vertical={false} />
          <XAxis dataKey="fy" tickLine={false} axisLine={false} tickMargin={8} interval={1} />
          <YAxis tickLine={false} axisLine={false} width={44} />
          <ChartTooltip cursor={false} content={<ChartTooltipContent labelFormatter={(l) => `FY${l}`} />} />
          <ChartLegend content={<ChartLegendContent />} />
          {orgs.map((o, i) => (
            <Bar key={o} dataKey={o} stackId="a" fill={`var(--color-${o})`} radius={i === orgs.length - 1 ? [3, 3, 0, 0] : 0} />
          ))}
        </BarChart>
      </ChartContainer>
    );
  }
  const ser = yearSeries(d);
  const data = Object.entries(ser.years).map(([y, v]) => ({ fy: y, files: v.files }));
  if (!data.length) return <p className="text-sm text-text">No year appears in these file names.</p>;
  const config = { files: { label: "Files", color: "var(--brand)" } } satisfies ChartConfig;
  return (
    <ChartContainer config={config} className="h-[240px] w-full">
      <BarChart data={data} margin={{ left: 0, right: 8, top: 8 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="fy" tickLine={false} axisLine={false} tickMargin={8} />
        <YAxis tickLine={false} axisLine={false} width={44} />
        <ChartTooltip cursor={false} content={<ChartTooltipContent labelFormatter={(l) => `FY${l}`} />} />
        <Bar dataKey="files" fill="var(--color-files)" radius={3} />
      </BarChart>
    </ChartContainer>
  );
}

function PathList({ items, empty }: { items: string[]; empty: string }) {
  if (!items.length) return <p className="text-sm text-ok">{empty}</p>;
  return (
    <ul className="flex flex-col gap-1">
      {items.map((p) => (
        <li key={p} className="mono truncate text-xs text-text" title={p}>
          {p}
        </li>
      ))}
    </ul>
  );
}

function JBookPanels({ jb }: { jb: JBook }) {
  const c = jb.catalog;
  const orgs = Object.keys(jb.org_approp);
  const apps = [...new Set(orgs.flatMap((o) => Object.keys(jb.org_approp[o])))].sort();
  const max = Math.max(...orgs.flatMap((o) => Object.values(jb.org_approp[o])));
  return (
    <>
      <Panel label="Catalog check" code="TRACKING.CSV · EXACT PATH + SHA-256" status={c.missing + c.mismatch === 0 ? "ok" : "bad"}>
        <div className="grid grid-cols-2 gap-5 md:grid-cols-3 xl:grid-cols-6">
          <Stat label="Catalog entries" value={num(c.entries)} />
          <Stat label="Downloaded" value={num(c.downloaded)} />
          <Stat label="Verified" value={num(c.verified)} tone="var(--ok)" sub="file at catalog path, hash matches" />
          <Stat label="Missing" value={num(c.missing)} tone={tone(c.missing, true)} />
          <Stat label="Hash mismatch" value={num(c.mismatch)} tone={tone(c.mismatch, true)} />
          <Stat label="Failed at source" value={num(c.failed)} tone={tone(c.failed)} sub="cannot be downloaded" />
        </div>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          <div>
            <div className="hud-label mb-1.5">Catalog file</div>
            <CopyPath path={c.file} />
          </div>
          <div>
            <div className="hud-label mb-1.5">On disk, not in catalog ({c.not_in_catalog})</div>
            <PathList items={c.not_in_catalog_examples} empty="None" />
          </div>
        </div>
      </Panel>

      <Panel label="Organization × appropriation" code={`${orgs.length} ORGS · ${apps.length} APPROPRIATIONS · VERIFIED FILES`} flush>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[860px] text-sm">
            <thead>
              <tr className="border-b border-line/70">
                <th className="hud-label px-4 py-2.5 text-left">Appropriation</th>
                {orgs.map((o) => (
                  <th key={o} className="hud-label px-3 py-2.5 text-right">
                    {shortOrg(o)}
                  </th>
                ))}
                <th className="hud-label px-4 py-2.5 text-right">Total</th>
              </tr>
            </thead>
            <tbody>
              {apps.map((a) => {
                const row = orgs.map((o) => jb.org_approp[o][a] ?? 0);
                return (
                  <tr key={a} className="border-b border-line/40 last:border-0">
                    <td className="px-4 py-2 text-text">{shortApp(a)}</td>
                    {row.map((n, i) => (
                      <td
                        key={orgs[i]}
                        className="px-3 py-2 text-right font-mono tabular-nums text-text"
                        style={{ background: n ? `color-mix(in oklab, var(--brand) ${Math.round(8 + (n / max) * 32)}%, transparent)` : undefined }}
                      >
                        {n ? num(n) : ""}
                      </td>
                    ))}
                    <td className="px-4 py-2 text-right font-mono font-semibold tabular-nums text-text">{num(row.reduce((s, n) => s + n, 0))}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-[1fr_2fr]">
        <Panel label="Budget cycle" code="FROM FILE NAMES">
          <div className="flex flex-col gap-2">
            {Object.entries(jb.cycles).map(([k, n]) => (
              <div key={k} className="flex items-center gap-3 text-sm">
                <span className="w-32 font-mono text-text">{k}</span>
                <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-line/60">
                  <div className="h-full rounded-full bg-[var(--chart-2)]" style={{ width: `${(n / c.verified) * 100}%` }} />
                </div>
                <span className="w-14 text-right font-mono tabular-nums text-text">{num(n)}</span>
              </div>
            ))}
            <p className="mt-2 text-xs leading-relaxed text-text">
              PB President&apos;s Budget · OCO overseas contingency · AMD amendment · SUPP supplemental · GWOT war on terror
            </p>
          </div>
        </Panel>
        <Panel label="Failed at source" code={`${jb.failed.length} CATALOG ROWS`} status={jb.failed.length ? "warn" : "ok"} flush>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead>
                <tr className="border-b border-line/70">
                  {["FY", "Cycle", "Org", "File", "Why"].map((h) => (
                    <th key={h} className="hud-label px-3 py-2.5 text-left">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {jb.failed.map((f) => (
                  <tr key={f.id} className="border-b border-line/40 align-top last:border-0">
                    <td className="px-3 py-2 font-mono text-text">{f.fy}</td>
                    <td className="px-3 py-2 font-mono text-text">{f.cycle}</td>
                    <td className="px-3 py-2 font-mono text-text">{f.org}</td>
                    <td className="max-w-[260px] px-3 py-2">
                      <a href={f.url} target="_blank" rel="noreferrer" className="mono block truncate text-xs text-brand hover:underline" title={f.name}>
                        {f.name}
                      </a>
                    </td>
                    <td className="px-3 py-2 text-xs leading-relaxed text-text">{f.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>
    </>
  );
}

export function DomainDetail({ id, index = "04" }: { id: string; index?: string }) {
  const { inv, isLive } = useRawInventory();
  const { start } = useJobs();
  const d = inv.domains.find((x) => x.id === id);
  const jb = id === JBOOK_ID ? inv.jbook : null;
  if (!d) {
    return (
      <div className="mx-auto max-w-[1400px]">
        <PageHeader
          index={index}
          section="Raw store"
          title="Not in the inventory"
          description={
            <>
              No raw folder named <span className="mono">{id}</span> in the last scan.{" "}
              <Link href="/raw" className="text-brand">
                Back to the raw store
              </Link>
              .
            </>
          }
        />
      </div>
    );
  }
  const is = issues(d);
  const l = d.ledger;
  const types = Object.entries(d.types);
  const scanned = inv.generated.slice(0, 16).replace("T", " ");
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-8">
      <PageHeader
        index={index}
        section={jb ? "Knowledge / J-book library" : `Raw store / ${id}`}
        title={jb ? "Budget justification" : label(id)}
        accent={jb ? "books" : "inventory"}
        description={
          <>
            {jb
              ? "Every DoD budget justification book, filed by fiscal year, organization and appropriation, checked against its catalog by SHA-256."
              : "Original files as published, checked for empty files, truncated downloads and against the collector ledger."}{" "}
            {isLive ? "Live scan" : "Bundled scan"} from {scanned}
            {inv.full_hash ? ", full hash check" : ""}.
          </>
        }
        meta={[
          ["Files", num(jb ? jb.catalog.verified + jb.catalog.not_in_catalog : d.files)],
          ["Volume", gb(d.bytes)],
          ["Years", yearRange(d) ?? "n/a"],
          ["Types", types.length],
        ]}
        actions={
          <button
            type="button"
            className="btn"
            onClick={() => start("raw.audit", `Re-scan raw store`, { full: 1 }, ["Scanning raw store", "Hashing changed files", "Writing raw-inventory.json"])}
          >
            Re-scan with hashes
          </button>
        }
      />

      <Panel label="File location" code="ON THE MAC STUDIO" status="ok">
        <div className="flex flex-col gap-3">
          <CopyPath path={jb?.root ?? d.path} />
          {jb && (
            <div className="grid gap-3 md:grid-cols-2">
              <div>
                <div className="hud-label mb-1.5">Path pattern</div>
                <code className="mono block rounded-[12px] border border-line bg-[var(--code-bg)] px-3 py-2 text-[13px] text-[var(--code-text)]">
                  {jb.template}
                </code>
              </div>
              <div>
                <div className="hud-label mb-1.5">Example</div>
                <code className="mono block truncate rounded-[12px] border border-line bg-[var(--code-bg)] px-3 py-2 text-[13px] text-[var(--code-text)]">
                  {jb.example}
                </code>
              </div>
            </div>
          )}
          {jb && jb.support.length > 0 && (
            <div>
              <div className="hud-label mb-1.5">Support folders</div>
              <div className="flex flex-wrap gap-2">
                {jb.support.map((s) => (
                  <span key={s.path} className="chip mono" title={s.path}>
                    {s.path.split("/").pop()} · {num(s.files)}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </Panel>

      <Panel
        label="Integrity"
        code={l.entries ? `COLLECTOR LEDGER ${l.sha_checked ? "· SHA-256" : "· SIZE"}` : "FILE CHECKS"}
        status={is.zero + is.truncated + is.missing + is.mismatch + is.overwritten === 0 ? "ok" : "warn"}
      >
        <div className="grid grid-cols-2 gap-5 md:grid-cols-3 xl:grid-cols-6">
          {jb ? (
            <Stat
              label="Catalog verified"
              value={num(jb.catalog.verified)}
              tone={tone(jb.catalog.missing + jb.catalog.mismatch, true)}
              sub={`of ${num(jb.catalog.downloaded)} downloaded, SHA-256`}
            />
          ) : (
            <Stat
              label="Ledger verified"
              value={l.entries ? num(accounted(l)) : "none"}
              tone={l.entries ? tone(is.missing + is.mismatch, true) : undefined}
              sub={
                l.entries
                  ? [
                      `of ${num(l.entries)} ledger entries`,
                      l.archived ? `${num(l.archived)} in _archive` : "",
                      l.kept_as_duplicate ? `${num(l.kept_as_duplicate)} kept as duplicate` : "",
                      l.kept_in_live ? `${num(l.kept_in_live)} kept in live bank` : "",
                    ]
                      .filter(Boolean)
                      .join(" · ") || "every entry present"
                  : "manual or scripted download"
              }
            />
          )}
          <Stat label="Empty files" value={num(is.zero)} tone={tone(is.zero, true)} />
          <Stat label="Truncated" value={num(is.truncated)} tone={tone(is.truncated, true)} sub="PDF or zip with no end marker" />
          <Stat
            label="Overwritten names"
            value={num(l.overwritten_paths ?? 0)}
            tone={tone(is.overwritten, true)}
            sub={l.overwritten_paths ? `${num(l.overwritten_recovered ?? 0)} of ${num(l.overwritten_entries ?? 0)} versions on disk` : "one download per name"}
          />
          <Stat label="Missing" value={num(is.missing)} tone={tone(is.missing, true)} />
          <Stat
            label="In progress"
            value={num(is.partial)}
            tone={is.partial ? "var(--accent-2)" : "var(--ok)"}
            sub={is.partial ? gb(d.integrity.partial.reduce((s, p) => s + p.bytes, 0)) : "no partial downloads"}
          />
        </div>
        {is.zero + is.truncated + is.partial + is.missing + is.overwritten > 0 && (
          <div className="mt-5 grid gap-4 border-t border-line/70 pt-4 md:grid-cols-2">
            {is.zero > 0 && (
              <div>
                <div className="hud-label mb-1.5">Empty files</div>
                <PathList items={d.integrity.zero_byte} empty="" />
              </div>
            )}
            {is.truncated > 0 && (
              <div>
                <div className="hud-label mb-1.5">Truncated</div>
                <PathList items={d.integrity.truncated.map((t) => `${t.path}  (${gb(t.bytes)})`)} empty="" />
              </div>
            )}
            {is.partial > 0 && (
              <div>
                <div className="hud-label mb-1.5">Downloading now</div>
                <PathList items={d.integrity.partial.map((t) => `${t.path}  (${gb(t.bytes)})`)} empty="" />
              </div>
            )}
            {is.missing > 0 && (
              <div>
                <div className="hud-label mb-1.5">Missing from disk</div>
                <PathList items={l.missing_examples} empty="" />
              </div>
            )}
            {is.overwritten > 0 && (
              <div>
                <div className="hud-label mb-1.5">Names written by more than one download</div>
                <PathList items={l.overwritten_examples ?? []} empty="" />
              </div>
            )}
          </div>
        )}
      </Panel>

      {jb && <JBookPanels jb={jb} />}

      <Panel
        label={jb ? "Files by fiscal year and organization" : yearSeries(d).kind === "fy" ? "Files by fiscal year" : "Files by year in the file name"}
        code={jb || yearSeries(d).kind === "fy" ? "FY IN PATHS" : "EDITION OR REPORT YEAR"}
      >
        <YearChart d={d} jb={jb} />
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel label="Folders" code={`${d.folders.length} TOP LEVEL`}>
          <Bars rows={d.folders.slice(0, 14)} total={d.bytes + (d.support?.bytes ?? 0)} />
        </Panel>
        <Panel label="File types" code={`${types.length} EXTENSIONS`}>
          <div className="flex flex-wrap gap-2">
            {types.map(([e, n]) => (
              <span key={e} className="chip">
                <span className="mono">{e}</span>
                <span className="font-mono tabular-nums">{num(n)}</span>
              </span>
            ))}
          </div>
          <div className="hud-label mt-6 mb-2">Largest files</div>
          <ul className="flex flex-col gap-1.5">
            {d.largest.map((f) => (
              <li key={f.path} className="flex items-center gap-3 text-xs">
                <span className="mono min-w-0 flex-1 truncate text-text" title={f.path}>
                  {f.path.split("/").slice(-2).join("/")}
                </span>
                <span className="font-mono tabular-nums text-text">{gb(f.bytes)}</span>
              </li>
            ))}
          </ul>
        </Panel>
      </div>

      {!jb && (
        <Panel label="Subfolders" code="TWO LEVELS">
          <Bars rows={d.subfolders.slice(0, 30)} total={d.bytes} />
        </Panel>
      )}

      {d.sources.length > 0 && (
        <Panel label="Collector sources writing here" code={`${d.sources.length} SOURCES`} flush>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead>
                <tr className="border-b border-line/70">
                  {["Source", "Health", "Files", "Last run"].map((h) => (
                    <th key={h} className="hud-label px-4 py-2.5 text-left">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {d.sources.map((s) => (
                  <tr key={s.id} className="border-b border-line/40 last:border-0">
                    <td className="px-4 py-2">
                      <div className="text-text">{s.title}</div>
                      <div className="mono text-xs text-text">{s.id}</div>
                    </td>
                    <td
                      className="px-4 py-2 font-mono text-xs"
                      style={{ color: s.health === "healthy" || s.health === "ok" ? "var(--ok)" : s.health ? "var(--warn)" : undefined }}
                    >
                      {s.health ?? "n/a"}
                    </td>
                    <td className="px-4 py-2 font-mono tabular-nums text-text">{s.total_files ?? ""}</td>
                    <td className="px-4 py-2 font-mono text-xs text-text">{s.last_run?.slice(0, 16).replace("T", " ") ?? "never"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
    </div>
  );
}
