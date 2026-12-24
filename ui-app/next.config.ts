import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  allowedDevOrigins: ["10.0.0.230"],
  cacheComponents: true,
  partialPrefetching: true,
};

export default nextConfig;
