"use client";
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";
import { type ChartConfig, ChartContainer, ChartLegend, ChartLegendContent, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";
import { type Inv, LIVE, RAW } from "@/lib/data";

const config = {
  raw: { label: "Raw store (GB)", color: "var(--raw)" },
  live: { label: "Live bank (GB)", color: "var(--brand)" },
} satisfies ChartConfig;

// GB per numbered domain, raw originals next to what the indexer already sees.
function byDomain(xs: Inv[]) {
  const m = new Map<string, number>();
  for (const x of xs) {
    const d = x.path.split("/")[0];
    if (/^\d\d-/.test(d)) m.set(d, (m.get(d) ?? 0) + x.bytes);
  }
  return m;
}

export function StorageChart({ raw = RAW, live = LIVE }: { raw?: Inv[]; live?: Inv[] }) {
  const r = byDomain(raw), l = byDomain(live);
  const data = [...new Set([...r.keys(), ...l.keys()])].sort().map(d => ({
    domain: d.slice(0, 2),
    name: d,
    raw: +((r.get(d) ?? 0) / 1e9).toFixed(2),
    live: +((l.get(d) ?? 0) / 1e9).toFixed(2),
  }));
  return (
    <ChartContainer config={config} className="h-[240px] w-full">
      <BarChart data={data} margin={{ left: 0, right: 8, top: 8 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="domain" tickLine={false} axisLine={false} tickMargin={8} />
        <YAxis tickLine={false} axisLine={false} width={56} unit=" GB" />
        <ChartTooltip cursor={false} content={<ChartTooltipContent labelFormatter={(_, p) => p?.[0]?.payload?.name ?? ""} />} />
        <ChartLegend content={<ChartLegendContent />} />
        <Bar dataKey="live" fill="var(--color-live)" radius={4} />
        <Bar dataKey="raw" fill="var(--color-raw)" radius={4} />
      </BarChart>
    </ChartContainer>
  );
}
