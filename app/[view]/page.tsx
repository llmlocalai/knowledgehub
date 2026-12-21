import { VIEWS } from "@/lib/nav";

// Process map, Solutions, Tuning, Improve, Missions and How it works. The command center draws them.
export const dynamicParams = false;
export const generateStaticParams = () => Object.keys(VIEWS).filter(p => p !== "/").map(p => ({ view: p.slice(1) }));
export default function View() {
  return null;
}
