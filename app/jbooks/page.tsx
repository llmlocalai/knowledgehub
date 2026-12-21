import { DomainDetail } from "@/components/raw/DomainDetail";
import { JBOOK_ID } from "@/lib/rawinv";

export const metadata = { title: "J-book library · KnowledgeHub" };

export default function JBooks() {
  return <DomainDetail id={JBOOK_ID} index="05" />;
}
