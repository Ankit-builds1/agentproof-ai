import { expect, test } from "@playwright/test";

test("shows an authenticated empty workspace without browser credentials", async ({
  page,
  request,
}) => {
  let sentAuthorization = false;
  await page.route("**/*", async (route) => {
    const headers = await route.request().allHeaders();
    if ("authorization" in headers) sentAuthorization = true;
    await route.continue();
  });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  await expect(page.getByText("Connected", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("No runs yet")).toBeVisible();
  await page.evaluate(() => document.fonts.ready.then(() => true));
  await page.screenshot({path: "test-results/overview.png", fullPage: true});
  expect(sentAuthorization).toBe(false);
  expect((await page.content()).includes("dashboard-e2e-")).toBe(false);
  const stored = await page.evaluate(() =>
    JSON.stringify([localStorage, sessionStorage]).includes("dashboard-e2e-"),
  );
  expect(stored).toBe(false);

  const summary = await request.get("/api/connection");
  expect(summary.status()).toBe(200);
  const data = await summary.json();
  expect(JSON.stringify(data).includes("dashboard-e2e-")).toBe(false);
  expect(data).toEqual({ status: "connected", hasRuns: false });
  expect(summary.headers()["cache-control"]).toContain("no-store");
  const direct = await request.get("http://127.0.0.1:8210/v1/runs");
  expect(direct.status()).toBe(401);
});

test("denies foreign origins, parameters and writes", async ({ request }) => {
  const foreign = await request.get("/api/connection", {
    headers: { Origin: "http://127.0.0.1:4444" },
  });
  expect(foreign.status()).toBe(403);
  expect(foreign.headers()["access-control-allow-origin"]).toBeUndefined();
  expect((await request.get("/api/connection?path=/v1/runs")).status()).toBe(400);
  expect((await request.post("/api/connection")).status()).toBe(405);
});

test("navigates the compact shell by keyboard", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByText("No runs yet")).toBeVisible();
  await page.screenshot({path: "test-results/mobile.png", fullPage: true});
  const menu = page.getByRole("button", { name: "Open navigation" });
  await menu.press("Enter");
  const connection = page.getByRole("dialog").getByRole("link", {
    name: "Connection",
    exact: true,
  });
  await connection.press("Enter");
  await expect(page).toHaveURL("/connection");
  await expect(page.getByRole("heading", { name: "Connection", exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
