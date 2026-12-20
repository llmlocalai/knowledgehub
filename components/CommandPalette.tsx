"use client";
import { ArrowRight, Download, MessageSquareText, Play } from "lucide-react";
import type { Route } from "next";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator } from "@/components/ui/command";
import { useCatalog } from "./useCatalog";
import { NAV } from "@/lib/nav";
import { SPECIAL_ACTIONS, STAGES } from "@/lib/pipeline";
import { useJobs } from "./JobsProvider";

// ⌘K / Ctrl+K: jump to a page, fire a pipeline trigger, collect one source, or send a question to Search.
export default function CommandPalette() {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const router = useRouter();
  const { start, bridge } = useJobs();
  const { sources: SOURCES } = useCatalog();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen(o => !o);
      }
    };
    const onOpen = () => setOpen(true);
    window.addEventListener("keydown", onKey);
    window.addEventListener("kh:palette", onOpen);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("kh:palette", onOpen);
    };
  }, []);

  const run = (fn: () => void) => {
    fn();
    setOpen(false);
    setQ("");
  };
  const mode = bridge.online && bridge.writable ? "live on the Mac" : "demo";

  return (
    <CommandDialog open={open} onOpenChange={setOpen} title="Command palette" description="Go to a page, run a trigger, or search the knowledge base" className="sm:max-w-2xl">
      <CommandInput value={q} onValueChange={setQ} placeholder="Go to a page, run a trigger, collect a source, or ask ..." />
      <CommandList className="max-h-[60vh]">
        <CommandEmpty>No match.</CommandEmpty>
        <CommandGroup heading="Go to">
          {NAV.map(({ href, label, icon: Icon }) => (
            <CommandItem key={href} value={`go ${label}`} onSelect={() => run(() => router.push(href))}>
              <Icon />
              {label}
            </CommandItem>
          ))}
        </CommandGroup>
        <CommandSeparator />
        <CommandGroup heading={`Run (${mode})`}>
          {STAGES.filter(s => s.action && s.action !== "collect.source").map(s => (
            <CommandItem
              key={s.id}
              value={`run ${s.name} ${s.actionLabel}`}
              onSelect={() =>
                run(() => start(s.action!, `${s.actionLabel}: ${s.name}`, Object.fromEntries((s.params ?? []).map(p => [p.key, p.default ?? ""])), s.demo))
              }
            >
              <Play />
              {s.actionLabel}
              <span className="ml-auto text-xs text-muted-foreground">{s.name}</span>
            </CommandItem>
          ))}
          {SPECIAL_ACTIONS.map(a => (
            <CommandItem key={a.action} value={`run ${a.label} ${a.what}`} onSelect={() => run(() => start(a.action, a.label, {}, a.demo))}>
              <Download />
              {a.label}
              <span className="ml-auto max-w-[50%] truncate text-xs text-muted-foreground">{a.what}</span>
            </CommandItem>
          ))}
        </CommandGroup>
        <CommandSeparator />
        <CommandGroup heading="Collect one source">
          {SOURCES.filter(s => !s.manual).map(s => (
            <CommandItem
              key={s.id}
              value={`collect ${s.id} ${s.title}`}
              onSelect={() => run(() => start("collect.source", `Collect ${s.id}`, { source: s.id }, STAGES[0].demo))}
            >
              <ArrowRight />
              <span className="font-mono text-xs">{s.id}</span>
              <span className="ml-auto max-w-[55%] truncate text-xs text-muted-foreground">{s.title}</span>
            </CommandItem>
          ))}
        </CommandGroup>
        {q.trim().length >= 3 && (
          <CommandGroup heading="Ask" forceMount>
            <CommandItem value="__ask__" forceMount onSelect={() => run(() => router.push(`/search?q=${encodeURIComponent(q.trim())}` as Route))}>
              <MessageSquareText />
              Search the knowledge base for &ldquo;{q.trim()}&rdquo;
            </CommandItem>
          </CommandGroup>
        )}
      </CommandList>
    </CommandDialog>
  );
}
