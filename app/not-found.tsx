import Link from "next/link";

export default function NotFound() {
  return (
    <div className="page">
      <h1 className="text-4xl">There is no page <em>at this address</em></h1>
      <p className="lede">Pick a page from the menu, or press ⌘K to search for one.</p>
      <div><Link href="/" className="btn btn-primary">Open the building</Link></div>
    </div>
  );
}
