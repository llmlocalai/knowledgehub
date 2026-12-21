import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "MACLLP command center",
    short_name: "MACLLP",
    description: "Sources, knowledge base, models, harness, agents and missions on the Mac Studio.",
    start_url: "/",
    display: "standalone",
    background_color: "#f1ece2",
    theme_color: "#f1ece2",
    icons: [
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml" },
      { src: "/apple-icon.png", sizes: "180x180", type: "image/png" },
    ],
  };
}
