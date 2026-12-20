"use client";
import { useEffect } from "react";

// Route-level error boundary: keeps the shell, shows what broke, offers a retry.
export default function RouteError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => console.error(error), [error]);
  return (
    <div className="mx-auto flex min-h-[60vh] max-w-2xl flex-col items-start justify-center gap-4">
      <div className="eyebrow text-bad">fault · this view stopped</div>
      <h1 className="text-3xl">Something on this page <span className="text-accent-grad">failed</span></h1>
      <p className="lede">The rest of the hub is fine. Retry this view, or open another page from the sidebar.</p>
      <pre className="card max-w-full overflow-auto p-4 text-xs text-mute">{error.message}{error.digest ? `\ndigest ${error.digest}` : ""}</pre>
      <button type="button" className="btn btn-primary" onClick={reset}>Retry</button>
    </div>
  );
}
