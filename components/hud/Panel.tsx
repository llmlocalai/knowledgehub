"use client";
import { motion } from "motion/react";
import { cn } from "cn";

// HUD panel: corner brackets (from .card), a mono header strip with an optional code and status light.
export function Panel({
  label, code, status, actions, children, className, bodyClassName, delay = 0, flush,
}: {
  label?: React.ReactNode; code?: string; status?: "ok" | "warn" | "bad" | "idle" | "live"; actions?: React.ReactNode;
  children: React.ReactNode; className?: string; bodyClassName?: string; delay?: number; flush?: boolean;
}) {
  const dot = { ok: "bg-ok", warn: "bg-warn", bad: "bg-bad", idle: "bg-mute", live: "bg-brand" }[status ?? "idle"];
  return (
    <motion.section
      initial={{ opacity: 0, y: 16 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-40px" }}
      transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1], delay }}
      className={cn("card flex min-w-0 flex-col", className)}
    >
      {(label || actions) && (
        <div className="flex items-center gap-3 border-b border-line/70 px-4 py-2.5">
          {status && <span className={cn("size-1.5 rounded-full shadow-[0_0_10px_currentColor]", dot, status === "live" && "pulse")} />}
          <span className="hud-label text-mute">{label}</span>
          {code && <span className="hud-label font-medium text-faint">{code}</span>}
          <div className="ml-auto flex items-center gap-2">{actions}</div>
        </div>
      )}
      <div className={cn(!flush && "p-4", "min-h-0 flex-1", bodyClassName)}>{children}</div>
    </motion.section>
  );
}

export function Stat({ label, value, sub, tone }: { label: string; value: React.ReactNode; sub?: React.ReactNode; tone?: string }) {
  return (
    <div className="min-w-0">
      <div className="hud-label">{label}</div>
      <div className="font-display mt-1.5 text-2xl font-extrabold tabular-nums tracking-[-0.03em]" style={{ color: tone }}>{value}</div>
      {sub && <div className="mt-1 text-xs leading-relaxed text-mute">{sub}</div>}
    </div>
  );
}
