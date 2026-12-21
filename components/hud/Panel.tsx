import { cn } from "cn";

// A flat, square panel with a serif title and an optional note beside it.
export function Panel({ label, code, status, actions, children, className, bodyClassName, flush }: {
  label?: React.ReactNode; code?: string; status?: "ok" | "warn" | "bad" | "idle" | "live"; actions?: React.ReactNode;
  children: React.ReactNode; className?: string; bodyClassName?: string; flush?: boolean;
}) {
  const dot = { ok: "bg-ok", warn: "bg-warn", bad: "bg-bad", idle: "bg-mute", live: "bg-link" }[status ?? "idle"];
  return (
    <section className={cn("card flex min-w-0 flex-col", className)}>
      {(label || actions) && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-line px-4 py-2.5">
          {status && <span className={cn("size-[9px] shrink-0 rounded-full", dot)} />}
          <h2 className="min-w-0 break-words text-xl">{label}</h2>
          {code && <span className="text-sm text-mute">{code}</span>}
          {actions && <div className="ml-auto flex flex-wrap items-center gap-2">{actions}</div>}
        </div>
      )}
      <div className={cn(!flush && "p-4", "min-h-0 flex-1", bodyClassName)}>{children}</div>
    </section>
  );
}

export function Stat({ label, value, sub, tone }: { label: string; value: React.ReactNode; sub?: React.ReactNode; tone?: string }) {
  return (
    <div className="min-w-0">
      <div className="hud-label">{label}</div>
      <div className="num mt-1" style={{ color: tone }}>{value}</div>
      {sub && <div className="mt-1 text-sm">{sub}</div>}
    </div>
  );
}
