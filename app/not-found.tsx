import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto flex min-h-[60vh] max-w-xl flex-col items-start justify-center gap-4">
      <div className="eyebrow">404 · signal lost</div>
      <h1 className="text-3xl">This page is <span className="text-accent-grad">off the map</span></h1>
      <p className="lede">The route does not exist in KnowledgeHub. Use the sidebar or press ⌘K to jump anywhere.</p>
      <Link href="/" className="btn btn-primary">Back to the command center</Link>
    </div>
  );
}
