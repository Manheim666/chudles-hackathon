import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  cacheComponents: true,
  partialPrefetching: true,
  devIndicators: { position: "bottom-right" },
  redirects: async () => [{ source: "/dashboard", destination: "/admin#analytics", permanent: false }],
};

export default nextConfig;
