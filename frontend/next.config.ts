import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  cacheComponents: true,
  partialPrefetching: true,
  devIndicators: { position: "bottom-right" }, // keep the dev badge off the sidebar footer
};

export default nextConfig;
