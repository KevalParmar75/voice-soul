import type { NextConfig } from "next";
import path from "path";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  experimental: {
    optimizePackageImports: ["@astryxdesign/core"],
  },
  webpack: (config) => {
    config.resolve.alias = {
      ...(config.resolve.alias || {}),
      [path.resolve(
        __dirname,
        "node_modules/@astryxdesign/core/dist/AppShell/appShellActivity.js"
      )]: path.resolve(__dirname, "src/lib/appShellActivity.tsx"),
    };
    return config;
  },
};

export default nextConfig;
