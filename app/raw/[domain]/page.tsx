import { DomainDetail } from "@/components/raw/DomainDetail";
import { RAW_INV } from "@/lib/rawinv";

export function generateStaticParams() {
  return RAW_INV.domains.filter((d) => d.files > 0).map((d) => ({ domain: d.id }));
}

export default async function RawDomain({ params }: { params: Promise<{ domain: string }> }) {
  const { domain } = await params;
  return <DomainDetail id={decodeURIComponent(domain)} />;
}
