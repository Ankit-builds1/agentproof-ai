import type { NextConfig } from "next";

const demo = process.env.AGENTPROOF_MODE === "demo";
const container = process.env.AGENTPROOF_CONTAINER === "1";
if (container && !demo && process.env.AGENTPROOF_MODE !== "local") {
  throw new Error("Choose local or demo when building the container.");
}

const config: NextConfig = {
  output: container ? "standalone" : undefined,
  // Bake the non-secret view into both bundles. A runtime flag cannot unlock a demo.
  env: { AGENTPROOF_VIEW: demo ? "demo" : "local" },
  // No view uses next/image, so neither image ships sharp or its LGPL libvips library.
  images: { unoptimized: true },
  outputFileTracingExcludes: { "*": ["node_modules/sharp/**", "node_modules/@img/**"] },
  poweredByHeader: false,
  devIndicators: false,
  logging: false,
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "Content-Security-Policy", value: "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'" },
        { key: "Referrer-Policy", value: "no-referrer" },
        { key: "X-Content-Type-Options", value: "nosniff" },
      ],
    }];
  },
};
export default config;
