"use client";
import { useEffect } from "react";

export default function RouteError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => console.error(error), [error]);
  return (
    <div className="page">
      <h1 className="text-4xl">This page <em>stopped working</em></h1>
      <p className="lede">The other pages still work. Try this one again, or open another from the menu.</p>
      <pre className="card overflow-auto p-4 text-xs">{error.message}{error.digest ? `\nError code ${error.digest}` : ""}</pre>
      <div><button type="button" className="btn btn-primary" onClick={reset}>Try again</button></div>
    </div>
  );
}
