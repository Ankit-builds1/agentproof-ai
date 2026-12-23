import { randomUUID } from "node:crypto";
import { inspectPage } from "./accessibility";
import { REPORT_LIMIT } from "../lib/reports";
import { isEvidence } from "../lib/evidence";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

// One temporary SQLite database per invocation. Keep the empty-workspace
// checks ahead of the real fixture submissions, even under --fully-parallel.
test.describe.configure({ mode: "default" });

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

const submissionHeaders = {
  Origin: "http://127.0.0.1:3210",
  "Sec-Fetch-Site": "same-origin",
  "X-AgentProof-Action": "submit",
};

async function history(request: APIRequestContext) {
  const result = await request.get("/api/runs");
  expect(result.status()).toBe(200);
  expect(result.headers()["cache-control"]).toContain("no-store");
  return result.json();
}

test("rejects cross-origin, unconfirmed and non-packaged requests without recording a run", async ({ request }) => {
  const { total } = await history(request);
  const data = { fixture: "reference", request_key: randomUUID() };
  for (const headers of [
    { ...submissionHeaders, Origin: "http://127.0.0.1:4444" },
    { ...submissionHeaders, "Sec-Fetch-Site": "cross-site" },
    { ...submissionHeaders, "Sec-Fetch-Site": "same-site" },
    { ...submissionHeaders, "X-AgentProof-Action": "" },
    {},
  ]) {
    const response = await request.post("/api/runs", { headers, data });
    expect(response.status()).toBe(403);
    expect(response.headers()["access-control-allow-origin"]).toBeUndefined();
  }
  for (const invalid of [
    { ...data, fixture: "custom" },
    { ...data, agent_version_id: randomUUID() },
    { ...data, request_key: "invalid" },
  ]) {
    const response = await request.post("/api/runs", { headers: submissionHeaders, data: invalid });
    expect([400, 422]).toContain(response.status());
  }
  const direct = await request.post("http://127.0.0.1:8210/v1/runs", { data });
  expect(direct.status()).toBe(401);
  expect((await history(request)).total).toBe(total);
});

for (const [fixture, verdict, score] of [
  ["Reference", "Passed", "100%"],
  ["Faulty", "Blocked", "79.41%"],
] as const) {
  test(`confirms the ${fixture} fixture and follows the persisted decision`, async ({ page, request }) => {
    const { total } = await history(request);
    await page.goto("/");
    await page.getByRole("button", { name: "New run" }).click();
    await page.getByRole("radio", { name: new RegExp(fixture) }).check();
    expect((await history(request)).total).toBe(total);
    const submitted = page.waitForResponse(response =>
      response.url().endsWith("/api/runs") && response.request().method() === "POST",
    );
    await page.getByRole("button", { name: "Confirm run" }).click();
    const response = await submitted;
    expect(response.status()).toBe(202);
    const sent = response.request();
    expect("authorization" in await sent.allHeaders()).toBe(false);
    expect(sent.postDataJSON()).toEqual({ fixture: fixture.toLowerCase(), request_key: expect.any(String) });
    const { id } = await response.json();
    await expect(page).toHaveURL("/runs/" + id);
    await expect(page.getByRole("heading", { name: "Run details" })).toBeVisible();
    await expect(page.getByText("Completed", { exact: true })).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(verdict, { exact: true })).toBeVisible();
    await expect(page.getByText(score, { exact: true })).toBeVisible();
    expect((await history(request)).total).toBe(total + 1);
    expect((await page.content()).includes("dashboard-e2e-")).toBe(false);
  });
}

async function submitFixture(request: APIRequestContext, fixture: "reference" | "faulty") {
  const data = { fixture, request_key: randomUUID() };
  const response = await request.post("/api/runs", { headers: submissionHeaders, data });
  expect(response.status()).toBe(202);
  const { id } = await response.json();
  await expect.poll(async () => {
    const run = await request.get("/api/runs/" + id);
    expect(run.status()).toBe(200);
    return (await run.json()).state;
  }, { timeout: 20_000 }).toBe("finalized");
  return { id, data };
}

test("reuses an admitted request and rejects a conflicting profile", async ({ request }) => {
  const { total } = await history(request);
  const { id, data } = await submitFixture(request, "reference");
  const retry = await request.post("/api/runs", { headers: submissionHeaders, data });
  expect(retry.status()).toBe(200);
  expect((await retry.json()).id).toBe(id);
  const conflict = await request.post("/api/runs", {
    headers: submissionHeaders, data: { ...data, fixture: "faulty" },
  });
  expect(conflict.status()).toBe(409);
  expect((await history(request)).total).toBe(total + 1);
});

async function capture(page: Page, name: string) {
  await page.evaluate(() => document.fonts.ready.then(() => true));
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: "test-results/runs-" + name + ".png", fullPage: true });
}

test("shows global counts across pages and filters only the current page", async ({ page, request }) => {
  test.setTimeout(90_000);
  const before = await history(request);
  const ids: string[] = [];
  // Six fresh runs span the page boundary even when running this test alone.
  for (let i = 0; i < 6; i++) {
    const { id } = await submitFixture(request, i % 2 ? "faulty" : "reference");
    ids.unshift(id);
  }
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.goto("/");
  const counts = {
    total: before.total + 6,
    pass: before.verdicts.pass + 3,
    block: before.verdicts.block + 3,
    incomplete: before.verdicts.incomplete,
  };
  for (const [metric, expected] of Object.entries(counts)) {
    await expect(page.getByTestId(metric)).toHaveText(String(expected));
  }
  await expect(page.locator('a[href="/runs/' + ids[0] + '"]:visible').first()).toBeVisible();
  await capture(page, "overview");
  await page.goto("/runs");
  await expect(page.getByRole("heading", { name: "Runs explorer" })).toBeVisible();
  const rows = page.locator('main a[href^="/runs/"]:visible');
  const expectOrder = async (expected: string[]) => {
    await expect.poll(() => rows.evaluateAll(links =>
      [...new Set(links.map(link => link.getAttribute("href")?.split("/").pop()))],
    )).toEqual(expected);
  };
  const firstPage = ids.slice(0, 5);
  await expectOrder(firstPage);
  await capture(page, "explorer");
  const sort = page.getByRole("combobox", { name: "Sort this page" });
  await sort.selectOption("oldest");
  await expectOrder([...firstPage].reverse());
  await sort.selectOption("newest");
  const search = page.getByRole("searchbox", { name: "Search this page" });
  await search.fill(ids[1]!);
  await expectOrder([ids[1]!]);
  await search.clear();
  await expectOrder(firstPage);
  const verdict = page.getByRole("combobox", { name: "Verdict" });
  const initial = await verdict.inputValue();
  await verdict.selectOption("block");
  await expectOrder([ids[0]!, ids[2]!, ids[4]!]);
  await verdict.selectOption(initial);
  await expectOrder(firstPage);
  await page.getByRole("button", { name: "Next" }).click();
  await expect(rows.first()).toHaveAttribute("href", "/runs/" + ids[5]);
  await page.getByRole("button", { name: "Previous" }).click();
  await expectOrder(firstPage);
  await page.setViewportSize({ width: 390, height: 844 });
  await expectOrder(firstPage);
  await capture(page, "mobile");
  await rows.first().click();
  await expect(page).toHaveURL("/runs/" + ids[0]);
  await expect(page.getByText("Blocked", { exact: true })).toBeVisible();
});

async function recordFromRuns(page:Page,request:APIRequestContext,profile:"Reference"|"Faulty") {
  // Overview has the same trigger until the client-side transition commits.
  await expect(page.getByRole("heading",{name:"Runs explorer"})).toBeVisible();
  const trigger = page.getByRole("button",{name:"New run"});
  await expect(trigger).toBeEnabled();
  await trigger.press("Enter");
  await expect(page.getByRole("dialog",{name:"New fixture run"})).toBeVisible();
  await page.getByRole("radio",{name:new RegExp(profile)}).check();
  const response = page.waitForResponse(r=>r.url().endsWith("/api/runs") && r.request().method()==="POST");
  await page.getByRole("button",{name:"Confirm run"}).press("Enter");
  const admitted = await response;
  expect(admitted.status()).toBe(202);
  const {id} = await admitted.json();
  await expect(page).toHaveURL("/runs/"+id);
  await expect(page.getByText("Completed",{exact:true})).toBeVisible({timeout:20000});
  const evidence:unknown = await (await request.get("/api/runs/"+id+"/evidence")).json();
  if (!isEvidence(evidence) || !evidence.decision || !evidence.decision_digest ||
      !evidence.trace_digest || evidence.run.score_bps == null) {
    throw new Error("Expected a scored fixture with complete evidence");
  }
  const run = {...evidence.run, score_bps:evidence.run.score_bps};
  expect(run).toEqual(await (await request.get("/api/runs/"+id)).json());
  expect(run).toMatchObject({id,state:"finalized",agent:{key:"support",revision:profile.toLowerCase()+"-2"},
    suite:{key:"support-suite",revision:"2"},policy:{key:"support-policy",revision:"2"},
    decision_status:profile==="Reference"?"pass":"block",score_bps:profile==="Reference"?10000:7941});
  expect(evidence.sealed).toBe(true);
  expect(evidence.decision.status).toBe(run.decision_status);
  expect(evidence.decision.score_bps).toBe(run.score_bps);
  const main = page.getByRole("main");
  for (const pin of [run.agent,run.suite,run.policy]) await expect(main).toContainText(pin.key+" · "+pin.revision);
  await expect(main).toContainText(run.score_bps/100+"%");
  await expect(main).toContainText(profile==="Reference"?"Passed":"Blocked");
  return {...evidence, decision:evidence.decision, decision_digest:evidence.decision_digest,
    trace_digest:evidence.trace_digest, run};
}

test("investigates two real runs and replays the exported failure without changing history", async ({page,request})=>{
  test.setTimeout(180000);
  const start = await history(request);
  await page.goto("/");
  await expect(page.getByTestId("total")).toHaveText(String(start.total));
  await expect(page).toHaveTitle("Overview · AgentProof AI");
  await page.getByRole("link",{name:"View all runs"}).press("Enter");
  const records = [];
  for (const profile of ["Reference","Faulty"] as const) {
    const evidence = await recordFromRuns(page,request,profile);
    records.push(evidence);
    if (profile==="Faulty") await inspectPage(page,"details");
    await page.getByRole("link",{name:"Explore trace"}).press("Enter");
    await expect(page.getByRole("heading",{name:/Timeline/})).toContainText(evidence.events.length+" of "+evidence.events.length);
    await page.getByText("Revisions & digests").press("Enter");
    await expect(page.locator(".trace-strip")).toContainText(evidence.decision_digest);
    await expect(page.locator(".trace-strip")).toContainText(evidence.trace_digest);
    const finding = page.getByRole("button",{name:/Show evidence for/}).first();
    const ref = await finding.locator("..").locator(".trace-refs button").first().innerText();
    await finding.press("Enter");
    const selected = page.locator(".trace-event[data-selected=true]");
    await expect(selected.locator("button")).toBeFocused();
    await expect(selected.locator("button")).toHaveCSS("outline-style","solid");
    await expect(selected.locator("button")).toHaveAttribute("aria-expanded","true");
    await expect(selected.locator("dd").first()).toHaveText(ref);
    if (profile==="Reference") {
      await page.getByLabel("Event filter").selectOption("denied");
      await expect(page.locator(".trace-event").first()).toContainText("Denied");
      await page.getByRole("link",{name:"Runs",exact:true}).click();
    } else {
      await page.getByRole("checkbox",{name:/Only non-passing/}).check();
      const failed = evidence.decision.findings.filter(f=>f.outcome!=="pass");
      await expect(page.locator(".trace-results article")).toHaveCount(failed.length);
      for (const [i,f] of failed.entries()) {
        const article=page.locator(".trace-results article").nth(i);
        await expect(article).toContainText(f.check_id);
        await expect(article.locator(".trace-refs button")).toHaveText(f.event_refs.map(r=>r.case_id+" #"+r.seq));
      }
      await inspectPage(page,"trace");
    }
  }
  const [first,second] = records;
  if (!first || !second) throw new Error("Missing fixture pair");
  const a=first.run,b=second.run;
  const before = await history(request);
  const path = "/api/runs/"+b.id;
  const snapshot = async()=> (await request.get(path+"/evidence")).text();
  const original = await snapshot();
  const record = JSON.parse(original);
  expect(record.run?.decision_status).toBe("block");
  expect(original.includes('"claims"')).toBe(false);
  expect((await request.get("/api/runs/"+a.id+"/report")).status()).toBe(409);

  expect(before.total).toBe(start.total+2);
  expect(before.items.slice(0,2)).toEqual([b,a]);
  await page.getByRole("link",{name:"Overview",exact:true}).click();
  await expect(page.getByTestId("total")).toHaveText(String(before.total));
  for (const verdict of ["pass","block","incomplete"]) {
    await expect(page.getByTestId(verdict)).toHaveText(String(before.verdicts[verdict]));
  }
  await inspectPage(page,"overview");
  await page.getByRole("link",{name:"View all runs"}).click();
  await expect(page.getByRole("heading",{name:"Runs explorer"})).toBeVisible();
  for (const run of [a,b]) {
    const row=page.locator('tr').filter({has:page.getByRole("link",{name:"Open run "+run.id})});
    await expect(row).toContainText(run.agent.revision);
    await expect(row).toContainText(run.score_bps/100+"%");
  }
  await inspectPage(page,"runs");
  await page.getByRole("link",{name:"Findings & Evidence",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Select a run to review"})).toBeVisible();
  await page.getByLabel("Run",{exact:true}).selectOption(b.id);
  await expect(page.locator(".fd-row")).toHaveCount(record.decision.findings.filter((f:{outcome:string})=>f.outcome!=="pass").length);
  await inspectPage(page,"findings");
  await page.getByRole("link",{name:"Compare Runs",exact:true}).click();
  await page.getByRole("button",{name:"Reference vs Faulty"}).click();
  await expect(page.getByRole("region",{name:"Run A summary"})).toContainText(a.id);
  await expect(page.getByRole("region",{name:"Run B summary"})).toContainText(b.id);
  for (const [i,evidence] of records.entries()) {
    const panel=page.locator(".cmp-summary").nth(i);
    await expect(panel).toContainText(evidence.decision_digest);
    await expect(panel).toContainText(evidence.run.score_bps/100+"%");
    await expect(panel).toContainText(evidence.run.agent.revision);
    await expect(panel).toContainText(i===0?"Passed":"Blocked");
  }
  await inspectPage(page,"compare");
  await page.getByRole("button",{name:"Tool activity"}).click();
  const link = page.locator('main a[href*="&case="]').first();
  const target = new URL(await link.getAttribute("href") ?? "",page.url()).searchParams;
  await link.click();
  await expect(page.locator(".trace-event[data-selected=true] dd").first()).toHaveText(target.get("case")+" #"+target.get("seq"));
  await page.goBack();
  await page.getByRole("link",{name:"Open report"}).click();
  const download = page.waitForEvent("download");
  await page.getByRole("button",{name:"Download report"}).click();
  const file = await download;
  expect(file.suggestedFilename()).toEqual(b.id+".agentproof.json");
  const bytes = await (await import("node:fs/promises")).readFile(await file.path());
  expect(bytes.equals(await (await request.get(path+"/report")).body())).toBe(true);
  const choose = page.getByLabel("Choose report");
  await choose.setInputFiles({name:file.suggestedFilename(),mimeType:"application/json",buffer:bytes});
  await page.getByRole("button",{name:"Verify report"}).click();
  await expect(page.getByText("Integrity verified")).toBeVisible();
  const replay = page.waitForResponse(r=>r.url().endsWith("/api/reports/replay"));
  await page.getByRole("button",{name:"Replay offline"}).press("Enter");
  await expect(page.getByText("Replay reproduced")).toBeVisible();
  await expect(page.locator(".rp-decision code")).toHaveText([record.decision_digest,record.decision_digest]);
  await expect(page.locator(".rp-decision strong")).toHaveText(["BLOCKED","BLOCKED"]);
  const result = await (await replay).json();
  expect(result.decision).toEqual(record.decision);
  expect(result.payload_digest).toBe(JSON.parse(bytes.toString()).payload_digest);
  await inspectPage(page,"replay");
  await page.getByRole("button",{name:"Clear"}).click();
  const report = JSON.parse(bytes.toString());
  report.payload.expected_decision.score_bps = 1;
  await choose.setInputFiles({name:"tampered.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(report))});
  await page.getByRole("button",{name:"Verify report"}).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Invalid report");
  await expect(page.getByText("Replay reproduced")).toHaveCount(0);
  const headers = {...submissionHeaders,"Content-Type":"application/json","X-AgentProof-Action":"replay"};
  async function rejected(body:string,code:string) {
    const result = await request.post("/api/reports/replay",{headers,data:body});
    expect(result.status()).toBe(422);
    expect(await result.json()).toEqual({status:"error",code});
  }
  await rejected(JSON.stringify(report),"report_invalid");
  // This synthetic v1 export uses sorted ASCII keys and integer values.
  const {createHash} = await import("node:crypto");
  report.payload_digest = "sha256:"+createHash("sha256")
    .update(JSON.stringify({payload:report.payload,schema_version:1})).digest("hex");
  await rejected(JSON.stringify(report),"report_mismatch");
  await rejected('{"schema_version":2}',"report_unsupported");
  await rejected('{"schema_version":1,"schema_version":1}',"report_invalid");
  await rejected("{","report_invalid");
  expect(await history(request)).toEqual(before);
  expect((await snapshot())===original).toBe(true);
  await page.getByRole("link",{name:"Connection",exact:true}).click();
  await expect(page.getByRole("heading",{name:"All checks passed"})).toBeVisible();
  await inspectPage(page,"connection");
  await page.goto("/runs/"+randomUUID());
  await expect(page.getByRole("main").getByRole("alert")).toContainText("could not be found");
  await expect(page.locator(".verdict")).toHaveCount(0);
  expect((await page.content()).includes("dashboard-e2e-")).toBe(false);
});

test("verifies an exact 16 MiB JSON body and rejects one extra byte",async({request})=>{
  test.setTimeout(60000);
  const {id} = await submitFixture(request,"faulty");
  const historyBefore = await history(request);
  const raw = await (await request.get("/api/runs/"+id+"/report")).body();
  // JSON whitespace exercises the wire limit without changing the payload or its digest.
  const padded = Buffer.alloc(REPORT_LIMIT+1,32);
  raw.copy(padded);
  const headers = {...submissionHeaders,"Content-Type":"application/json","X-AgentProof-Action":"inspect"};
  const verified = await request.post("/api/reports/inspect",{headers,data:padded.subarray(0,REPORT_LIMIT)});
  expect(verified.status()).toBe(200);
  expect((await verified.json()).payload_digest).toBe(JSON.parse(raw.toString()).payload_digest);
  expect((await request.post("/api/reports/inspect",{headers,data:padded})).status()).toBe(413);
  expect(await history(request)).toEqual(historyBefore);
});
