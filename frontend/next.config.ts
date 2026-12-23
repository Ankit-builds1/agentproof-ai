import type { NextConfig } from "next";

const files = process.env.AGENTPROOF_MODE === "static";
const demo = files || process.env.AGENTPROOF_MODE === "demo";
const container = process.env.AGENTPROOF_CONTAINER === "1";
if (container && files) throw new Error("The static site does not run in a container.");
if (container && !demo && process.env.AGENTPROOF_MODE !== "local") {
  throw new Error("Choose local or demo when building the container.");
}

// Next.js adds pages in the order that parallel work finishes, which changes the webpack runtime file.
// Sorting them keeps repeat builds identical.
type Compilation = { entries: Map<string, unknown>; hooks: { beforeChunks: { tap(name: string, run: () => void): void } } };
type Compiler = { hooks: { compilation: { tap(name: string, run: (compilation: Compilation) => void): void } } };
const sortedPages = {
  apply(compiler: Compiler) {
    compiler.hooks.compilation.tap("SortedPages", compilation => compilation.hooks.beforeChunks.tap("SortedPages", () => {
      const pages = [...compilation.entries].sort(([a], [b]) => (a < b ? -1 : 1));
      compilation.entries.clear();
      for (const [name, page] of pages) compilation.entries.set(name, page);
    }));
  },
};

const config: NextConfig = {
  output: container ? "standalone" : undefined,
  // Every API route and the request proxy are .ts files. Reading only .tsx leaves them out of the static site.
  // The fixed build ID keeps repeat builds identical.
  ...(files && { output: "export" as const, trailingSlash: true, pageExtensions: ["tsx", "jsx"], generateBuildId: () => "static",
    webpack: (options: { plugins: object[] }) => { options.plugins.push(sortedPages); return options; } }),
  // Bake the non-secret view into both bundles. A runtime flag cannot unlock a demo.
  env: { AGENTPROOF_VIEW: demo ? "demo" : "local", AGENTPROOF_STATIC: files ? "1" : "" },
  // No view uses next/image, so neither image ships sharp or its LGPL libvips library.
  images: { unoptimized: true },
  outputFileTracingExcludes: { "*": ["node_modules/sharp/**", "node_modules/@img/**"] },
  poweredByHeader: false,
  devIndicators: false,
  logging: false,
  // The static host sets these from its own configuration.
  headers: files ? undefined : async () => {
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
