import type { NextConfig } from "next";

// Pages the command center replaced on December 21, 2026. Old links still land somewhere useful.
const moved = { "/status": "/", "/builder": "/", "/harness": "/missions" };

const nextConfig: NextConfig = {
  reactStrictMode: true,
  reactCompiler: true,
  typedRoutes: true,
  redirects: async () => Object.entries(moved).map(([source, destination]) => ({ source, destination, permanent: false })),
};
export default nextConfig;
