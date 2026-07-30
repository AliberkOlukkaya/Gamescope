import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  images: {
    remotePatterns: [{ protocol: "https", hostname: "media.rawg.io", pathname: "/media/**" }],
  },
};

export default nextConfig;
