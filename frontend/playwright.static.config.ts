import { defineConfig } from "@playwright/test";

// Runs the demo tests on the finished static files. AGENTPROOF_SITE is the folder to serve.
process.env.AGENTPROOF_STATIC_TEST = "1";
export default defineConfig({
  testDir: "./release",
  testMatch: "demo.spec.ts",
  workers: 1,
  forbidOnly: true,
  use: { browserName: "chromium" },
  webServer: {
    command: `uv run --locked python -m release.static_site serve "${process.env.AGENTPROOF_SITE}" --port 3211`,
    cwd: "..",
    url: "http://127.0.0.1:3211/",
    reuseExistingServer: false,
  },
});
