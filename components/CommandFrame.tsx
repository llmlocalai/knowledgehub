"use client";
import type { Route } from "next";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { NAV, VIEWS, viewPath } from "@/lib/nav";

// The command center (public/foundry-app) lives in one frame that stays loaded while you visit other pages.
// The header, the address bar and the color mode belong to the site. The frame says which view it opened.
export function CommandFrame() {
  const path = usePathname();
  const router = useRouter();
  const view = VIEWS[path];
  const ref = useRef<HTMLIFrameElement>(null);
  const [src, setSrc] = useState<string>();
  const now = useRef(view);
  now.current = view;

  useEffect(() => {
    if (!view) return;
    const want = view === "building" ? window.location.hash.slice(1) || view : view;
    setSrc(s => s ?? `/foundry-app/index.html#${want}`);
    ref.current?.contentWindow?.postMessage({ kh: 1, go: want }, window.location.origin);
  }, [view]);

  useEffect(() => {
    const onMessage = (e: MessageEvent) => {
      if (e.origin !== window.location.origin || e.source !== ref.current?.contentWindow || !e.data?.kh) return;
      if (e.data.palette) window.dispatchEvent(new Event("kh:palette"));
      // A button in the frame may open another page of this site, and nothing else.
      if (typeof e.data.href === "string" && NAV.some(n => n.href === e.data.href.split("?")[0])) return router.push(e.data.href as Route);
      if (!e.data.page || !now.current) return;
      const to = viewPath(e.data.page);
      if (to !== window.location.pathname + window.location.hash) router.push(to as Route, { scroll: false });
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, [router]);

  return src ? <iframe ref={ref} id="foundry-frame" title="MACLLP command center" src={src} hidden={!view} className="kh-frame" /> : view ? <div className="kh-frame" /> : null;
}
