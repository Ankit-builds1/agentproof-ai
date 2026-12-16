import { randomBytes } from "node:crypto";
import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:3210";
const backend = "http://127.0.0.1:8210";
const env = {
  AGENTPROOF_API_TOKEN: "dashboard-e2e-" + randomBytes(32).toString("hex"),
  AGENTPROOF_BASE_URL: backend,
};

export default defineConfig({
  testDir: "./e2e",
  forbidOnly: !!process.env.CI,
  use: { baseURL, browserName: "chromium" },
  webServer: [
    {
      command: "uv run --locked python frontend/e2e/serve_api.py",
      cwd: "..",
      url: backend + "/readyz",
      env,
      reuseExistingServer: false,
      gracefulShutdown: { signal: "SIGTERM", timeout: 5000 },
    },
    {
      command: "npm run start -- --port 3210",
      url: baseURL,
      env,
      reuseExistingServer: false,
    },
  ],
});
