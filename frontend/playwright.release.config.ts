import { defineConfig } from "@playwright/test";

// Run against the two real containers. Reuse the full local workflow without starting dev services.
export default defineConfig({
  testDir: ".",
  testMatch: ["e2e/foundation.spec.ts", "release/demo.spec.ts"],
  grep: /investigates two real runs|browses the read-only demo/,
  workers: 1,
  forbidOnly: true,
  use: { baseURL: "http://127.0.0.1:3210", browserName: "chromium" },
});
