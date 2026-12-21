import type { NextConfig } from "next";

// Pages the command center replaced on December 21, 2026. Old links still land somewhere useful.
const moved = { "/status": "/", "/builder": "/", "/harness": "/missions" };

const nextConfig: NextConfig = {
  reactStrictMode: true,
  reactCompiler: true,
  typedRoutes: true,
  // The 3D library and the fonts change only with a new version, so the browser keeps them for a week.
  headers: async () => ["/foundry-app/three/:path*", "/foundry-app/fonts/:path*"].map(source => ({ source, headers: [{ key: "Cache-Control", value: "private, max-age=604800" }] })),
  redirects: async () => Object.entries(moved).map(([source, destination]) => ({ source, destination, permanent: false })),
};
export default nextConfig;
