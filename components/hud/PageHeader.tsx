"use client";
import { motion } from "motion/react";

const ease = [0.16, 1, 0.3, 1] as const;

// Editorial page header: mono index + section, large title with an accent word, a short brief,
// and a row of key/value telemetry on the right.
export function PageHeader({
  index, section, title, accent, description, meta = [], actions,
}: {
  index: string; section: string; title: string; accent?: string; description?: React.ReactNode;
  meta?: [string, React.ReactNode][]; actions?: React.ReactNode;
}) {
  return (
    <header className="relative flex flex-col gap-6 border-b border-line/70 pb-7 lg:flex-row lg:items-end lg:justify-between">
      <div className="max-w-3xl">
        <motion.div initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.5, ease }} className="hud-label flex items-center gap-2">
          <span className="text-brand">[ {index} ]</span><span>{section}</span><span className="h-px w-10 bg-line" />
        </motion.div>
        <motion.h1 initial={{ opacity: 0, y: 14, filter: "blur(6px)" }} animate={{ opacity: 1, y: 0, filter: "blur(0px)" }} transition={{ duration: 0.7, ease, delay: 0.05 }}
          className="mt-3 text-4xl font-semibold leading-[1.02] tracking-[-0.035em] md:text-[56px]">
          {title}{accent && <> <span className="text-accent-grad">{accent}</span></>}
        </motion.h1>
        {description && (
          <motion.p initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, ease, delay: 0.15 }} className="mt-4 max-w-2xl text-[15px] leading-relaxed text-mute">
            {description}
          </motion.p>
        )}
      </div>
      {(meta.length > 0 || actions) && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.6, delay: 0.25 }} className="flex flex-col items-start gap-4 lg:items-end">
          {meta.length > 0 && (
            <dl className="grid grid-cols-2 gap-x-8 gap-y-3 sm:grid-cols-[repeat(auto-fit,minmax(0,auto))] sm:grid-flow-col">
              {meta.map(([k, v]) => (
                <div key={k} className="min-w-0">
                  <dt className="hud-label">{k}</dt>
                  <dd className="mt-1 font-mono text-lg tabular-nums tracking-tight text-text">{v}</dd>
                </div>
              ))}
            </dl>
          )}
          {actions}
        </motion.div>
      )}
    </header>
  );
}
