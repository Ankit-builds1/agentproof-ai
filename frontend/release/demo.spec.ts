import { expect, test, type Page } from "@playwright/test";
import { inspectPage } from "../e2e/accessibility";

test.use({baseURL: "http://127.0.0.1:3211", viewport: {width:1440, height:990}});

// The static site uses folder addresses, preloads pages with HEAD and has no page for an unknown run.
const files = process.env.AGENTPROOF_STATIC_TEST === "1";

// Every page the demo offers, with its heading and a fact that only recorded data can supply.
const sections = [
  ["/","Overview","Overview","Integrity verified"],
  ["/runs","Run History","Run history","79.41%"],
  ["/trace","Trace Explorer","Trace Explorer","68 of 68 events"],
  ["/findings","Findings & Evidence","Findings and evidence","7 critical checks failed."],
  ["/compare","Compare Runs","Compare runs","7 checks with a different result"],
  ["/reports","Reports & Replay","Reports and replay","Same decision digest"],
  files ? ["/connection","Site Status","Site status","Recorded data loaded"]
    : ["/connection","Connection","Connection","All checks passed"],
  ["/licences","Licences & Notices","Licences and notices","lucide-react"],
] as const;

function problems(page:Page) {
  const found:string[] = [];
  page.on("console",message=>{ if (["error","warning"].includes(message.type())) found.push(message.text()); });
  page.on("pageerror",error=>found.push(error.message));
  page.on("response",response=>{ if (response.status() >= 400) found.push(response.status()+" "+response.url()); });
  page.on("requestfailed",request=>{
    // Leaving a page cancels its open reads and link prefetches.
    if (request.failure()?.errorText !== "net::ERR_ABORTED") found.push("failed "+request.url());
  });
  return found;
}

test("every section opens from the navigation with recorded data and no errors", async ({page}) => {
  test.setTimeout(120000);
  const found = problems(page);
  await page.goto("/");
  for (const [path,link,heading,fact] of sections) {
    await page.getByRole("navigation").getByRole("link",{name:link,exact:true}).click();
    await expect(page.getByRole("heading",{level:1,name:heading})).toBeVisible();
    expect(new URL(page.url()).pathname).toBe(files && path !== "/" ? path+"/" : path);
    await expect(page.locator("main").getByText(fact).first()).toBeVisible();
    await expect(page.locator('main [role=alert]')).toHaveCount(0);
    await expect(page.locator("input[type=file]")).toHaveCount(0);
    await inspectPage(page,"section-"+(path.slice(1) || "overview"));
  }
  expect(found).toEqual([]);
});

test("every internal link leads to a working page", async ({page,request}) => {
  test.setTimeout(120000);
  const seen = new Set<string>();
  const queue = ["/"];
  while (queue.length) {
    const path = queue.shift()!;
    if (seen.has(path)) continue;
    seen.add(path);
    if (path.includes(".")) { expect((await request.get(path)).status(),path).toBe(200); continue; }
    const response = await page.goto(path);
    expect(response!.status(),path).toBe(200);
    // One evidence link per page is followed. The next test checks what they all open.
    if (path.includes("&case=")) continue;
    await expect(page.locator(".indicator")).toHaveText(files ? "Data loaded" : "Connected");
    await expect(page.locator("main").getByText("Loading runs…")).toHaveCount(0);
    const links = await page.locator("a[href^='/']").evaluateAll(items=>items.map(item=>item.getAttribute("href")!));
    const evidence = links.filter(link=>link.includes("&case="));
    queue.push(...links.filter(link=>!link.includes("&case=")),...evidence.slice(0,1));
  }
  expect(seen.size).toBeGreaterThan(12);
});

test("each finding explains the decision and opens its recorded event", async ({page}) => {
  test.setTimeout(120000);
  const found = problems(page);
  await page.goto("/findings");
  const rows = page.locator(".fd-row");
  await expect(rows).toHaveCount(7);
  await expect(page.getByLabel("Release decision")).toContainText("27 of 34");
  const links = await rows.locator('a[href*="&case="]').evaluateAll(items=>items.map(item=>item.getAttribute("href")!));
  expect(links).toHaveLength(9);
  for (const link of links) {
    await page.goto(link);
    const query = new URL(page.url()).searchParams;
    await expect(page.locator(".trace-event[data-selected=true]")).toContainText(query.get("case")+" #"+query.get("seq"));
  }
  await page.goto("/findings");
  await page.getByRole("button",{name:"All (34)"}).click();
  await expect(rows).toHaveCount(10);
  await page.getByRole("button",{name:"Next"}).click();
  await expect(page.getByText("11–20 of 34")).toBeVisible();
  const passed = page.getByLabel("Run",{exact:true});
  await passed.selectOption({label:(await passed.locator("option",{hasText:"reference-2"}).textContent())!.trim()});
  await expect(page.getByText("All 34 checks passed.")).toBeVisible();
  await expect(page.getByLabel("Release decision")).toContainText("100%");
  expect(found).toEqual([]);
});

test("unknown pages and runs show plain messages", async ({page}) => {
  const missing = await page.goto("/runs/not-a-run");
  expect(missing!.status()).toBe(404);
  await expect(page.getByRole("heading",{name:"Page not found"})).toBeVisible();
  await page.goto("/unknown");
  await expect(page.getByRole("heading",{name:"Page not found"})).toBeVisible();
  for (const path of [...(files ? [] : ["/runs/"]),"/trace?id=","/findings?id="]) {
    await page.goto(path+"00000000-0000-4000-8000-000000000000");
    await expect(page.getByRole("heading",{name:"Run data unavailable"})).toBeVisible();
    await expect(page.locator("main")).not.toContainText(/traceback|\bat \w+ \(|\.py|node_modules/i);
  }
  await page.goto("/findings?id=%3Cscript%3E");
  await expect(page.getByRole("heading",{name:"Invalid run ID"})).toBeVisible();
});

test("the status describes files, not an API", async ({page}) => {
  test.skip(!files,"Static site only");
  await page.goto("/");
  await expect(page.getByLabel("Platform health")).toContainText("Recorded data loaded");
  await expect(page.locator("body")).not.toContainText(/API health|Healthy|Demo API|Connected/);
  await page.route("**/data/runs.json",route=>route.fulfill({status:404,body:"missing"}));
  await page.goto("/connection/");
  await expect(page.getByRole("heading",{name:"Recorded data unavailable"})).toBeVisible();
  await expect(page.locator("main")).not.toContainText("Recorded data loaded");
  await page.goto("/");
  await expect(page.getByLabel("Platform health")).toContainText("Not loaded");
});

test("the mobile menu reaches the new pages", async ({page}) => {
  await page.setViewportSize({width:390,height:844});
  await page.goto("/");
  for (const name of ["Findings & Evidence","Licences & Notices"]) {
    await page.getByRole("button",{name:"Open navigation"}).click();
    await page.getByRole("dialog").getByRole("link",{name,exact:true}).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page.getByRole("heading",{level:1})).toHaveText(name.replace("&","and"),{ignoreCase:true});
  }
});

test("browses the read-only demo without sending credentials or uploads", async ({page}) => {
  const unexpected: string[] = [];
  page.on("request", request => {
    if (request.headers().authorization || !(files ? ["GET","HEAD"] : ["GET"]).includes(request.method()) ||
        new URL(request.url()).origin !== "http://127.0.0.1:3211") unexpected.push(request.method());
  });
  await page.goto("/");
  await page.getByRole("link", {name: "Licences & Notices"}).click();
  const notices = page.getByRole("link", {name: "Third-party notices"});
  await expect(notices).toHaveAttribute("href", "/third-party-notices.txt");
  const response = await page.request.get("/third-party-notices.txt");
  expect(response.status()).toBe(200);
  expect(response.headers()["content-type"]).toContain("text/plain");
  expect(await response.text()).toContain("SIL OFL 1.1");
  await page.getByRole("link", {name: "Overview", exact: true}).click();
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
  await page.getByRole("link",{name:"Reports & Replay",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Faulty sample report"})).toBeVisible();
  await expect(page.getByText("Integrity verified",{exact:true})).toBeVisible();
  await expect(page.locator('input[type=file]')).toHaveCount(0);
  await page.screenshot({path:"test-results/sample.png"});
  expect(unexpected).toEqual([]);
});
