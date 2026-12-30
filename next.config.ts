import type { NextConfig } from "next";

// Pages that were merged into another one (December 21 and 29, 2026). Old links still land somewhere useful.
const moved = { "/status": "/", "/builder": "/", "/harness": "/missions", "/improve": "/tuning", "/runs": "/tracker", "/sources": "/plan" };

const nextConfig: NextConfig = {
  reactStrictMode: true,
  reactCompiler: true,
  typedRoutes: true,
  // The building's files. A file with a version in its address never changes, so the browser keeps it. The 3D library and the fonts are kept for a week.
  // The others are shown from the browser's copy at once and looked up again behind it. The page itself (index.html) is always asked for.
  headers: async () => {
    const to = (source: string, value: string, has?: { type: "query"; key: string }[]) => ({ source, has, headers: [{ key: "Cache-Control", value }] });
    return [
      to("/foundry-app/:file", "private, max-age=60, stale-while-revalidate=604800"),
      to("/foundry-app/three/:path*", "private, max-age=604800"),
      to("/foundry-app/fonts/:path*", "private, max-age=604800"),
      to("/foundry-app/:file", "private, max-age=31536000, immutable", [{ type: "query", key: "v" }]),
      ...["index.html", "brain.html"].map(f => to(`/foundry-app/${f}`, "private, no-cache")),
    ];
  },
  redirects: async () => Object.entries(moved).map(([source, destination]) => ({ source, destination, permanent: false })),
};
export default nextConfig;
