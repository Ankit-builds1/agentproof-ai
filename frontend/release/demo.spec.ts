import { expect, test } from "@playwright/test";

test.use({baseURL: "http://127.0.0.1:3211", viewport: {width:1440, height:990}});

test("browses the read-only demo without sending credentials or uploads", async ({page}) => {
  const unexpected: string[] = [];
  page.on("request", request => {
    if (request.headers().authorization || request.method() !== "GET" ||
        new URL(request.url()).origin !== "http://127.0.0.1:3211") unexpected.push(request.method());
  });
  await page.goto("/");
  const notices = page.getByRole("link", {name: "Third-party notices"});
  await expect(notices).toHaveAttribute("href", "/third-party-notices.txt");
  const response = await page.request.get("/third-party-notices.txt");
  expect(response.status()).toBe(200);
  expect(response.headers()["content-type"]).toContain("text/plain");
  expect(await response.text()).toContain("SIL OFL 1.1");
  await expect(page.getByText("Read-only demo", {exact:true})).toBeVisible();
  await expect(page.getByTestId("total")).toHaveText("2");
  await expect(page.getByTestId("pass")).toHaveText("1");
  await expect(page.getByTestId("block")).toHaveText("1");
  await expect(page.getByRole("button",{name:/new run/i})).toHaveCount(0);
  await page.evaluate(async()=>{await document.fonts.ready;});
  await page.screenshot({path:"test-results/demo.png"});
  await page.getByRole("link",{name:"Compare Runs",exact:true}).click();
  await page.getByRole("button",{name:"Reference vs Faulty"}).click();
  await expect(page.locator(".cmp-summary").first()).toContainText("Passed");
  await expect(page.locator(".cmp-summary").last()).toContainText("Blocked");
  await page.getByRole("button",{name:"Tool activity"}).click();
  await page.locator('main a[href*="&case="]').first().click();
  await expect(page.locator(".trace-event[data-selected=true]")).toBeVisible();
  await page.getByRole("link",{name:"Reports",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Faulty sample report"})).toBeVisible();
  await expect(page.getByText("Integrity verified",{exact:true})).toBeVisible();
  await expect(page.locator('input[type=file]')).toHaveCount(0);
  await page.screenshot({path:"test-results/sample.png"});
  expect(unexpected).toEqual([]);
});
