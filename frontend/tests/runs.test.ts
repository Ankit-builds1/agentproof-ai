import { randomUUID } from "node:crypto";
import { createServer } from "node:http";
import { afterEach, expect, test, vi } from "vitest";
import { GET, POST } from "../app/api/runs/route";
import { GET as details } from "../app/api/runs/[id]/route";
import { isPage, isRun } from "../lib/runs";

vi.mock("server-only", () => ({}));
const host = "127.0.0.1:3000";
const url = "http://" + host + "/api/runs";
const headers = {host, origin:"http://" + host, "sec-fetch-site":"same-origin",
  "x-agentproof-action":"submit", "content-type":"application/json"};
const intent = {fixture:"reference", request_key:randomUUID()};
const payload = JSON.stringify(intent);
const post = (body = payload, extra = {}) => POST(new Request(url, {method:"POST", headers:{...headers,...extra}, body}));
const token = randomUUID();
const servers: ReturnType<typeof createServer>[] = [];

afterEach(() => {
  vi.unstubAllEnvs();
  for (const server of servers.splice(0)) { server.closeAllConnections(); server.close(); }
});

test.each([{origin:""}, {origin:"http://localhost:3000"}, {"sec-fetch-site":""}, {"sec-fetch-site":"same-site"},
  {"x-agentproof-action":""}, {host:"not-local"}])("denies invalid submission context", async extra => {
  expect((await post(payload, extra)).status).toBe(403);
});

test("rejects malformed, oversized and ambiguous input before reaching the API", async () => {
  for (const raw of ["", "{}", payload.replace("reference","file.py"), payload.replace("}", ',"fixture":"faulty"}'),
    payload.replace("}", ',"url":"http://localhost"}')]) expect((await post(raw)).status).toBe(400);
  expect((await post(payload, {"content-type":"text/plain"})).status).toBe(415);
  expect((await post(payload, {"content-length":"257"})).status).toBe(413);
  expect((await post(" ".repeat(257))).status).toBe(413);
});

test("refuses caller-provided paths, invalid IDs and ambiguous query parameters", async () => {
  for (const query of ["?upstream=elsewhere","?cursor=bad","?totals=false&totals=false","?limit=200"])
    expect((await GET(new Request(url+query,{headers}))).status).toBe(400);
  expect((await details(new Request(url,{headers}), {params:Promise.resolve({id:"../catalog"})})).status).toBe(400);
});

const pins = {agent_version_id:randomUUID(),suite_revision_id:randomUUID(),policy_revision_id:randomUUID()};
const id = randomUUID();
async function api(responseCode: number, state: unknown = "running") {
  const calls: unknown[] = [];
  const server = createServer(async (req,res) => {
    let body = "";
    for await (const chunk of req) body += chunk;
    calls.push([req.method,req.url,req.headers.authorization === "Bearer "+token,req.headers.cookie,body && JSON.parse(body)]);
    res.setHeader("content-type","application/json");
    if (req.url === "/v1/dashboard/fixtures") return void res.end(JSON.stringify({reference:pins}));
    res.statusCode = responseCode;
    res.end(JSON.stringify({...pins,id,state,private:token,code:"runner_busy"}));
  });
  servers.push(server);
  await new Promise<void>(resolve => server.listen(0,"127.0.0.1",resolve));
  const address = server.address();
  if (!address || typeof address === "string") throw new Error("missing port");
  vi.stubEnv("AGENTPROOF_API_TOKEN",token);
  vi.stubEnv("AGENTPROOF_BASE_URL","http://127.0.0.1:"+address.port);
  return calls;
}

test("forwards only verified pins and the stable key to the owner API", async () => {
  const calls = await api(202);
  const result = await post(payload,{cookie:"private=yes",authorization:"untrusted"});
  expect(result.status).toBe(202);
  expect(await result.json()).toEqual({id});
  expect(calls).toEqual([
    ["GET","/v1/dashboard/fixtures",true,undefined,""],
    ["POST","/v1/runs",true,undefined,{...pins,request_key:intent.request_key}],
  ]);
});

test("rejects a retry response whose state only coerces to a terminal string", async () => {
  await api(200, ["finalized"]);
  const result = await post();
  expect(result.status).toBe(502);
  expect(await result.json()).toEqual({status:"error", code:"invalid_response"});
});

test("returns only the run ID for a valid terminal retry", async () => {
  await api(200, "finalized");
  const result = await post();
  expect(result.status).toBe(200);
  expect(await result.json()).toEqual({id});
});

test.each([[401,"unauthorized"],[409,"conflict"],[503,"busy"]] as const)("sanitizes submission failure %i", async (status, code) => {
  await api(status);
  const result = await post();
  expect(result.status).toBe(status);
  expect(await result.json()).toEqual({status:"error", code});
});

test("checks global totals independently of the visible run count", () => {
  const pin = {key:"support",revision:"2"};
  const run = {agent:pin,suite:pin,policy:pin,id,state:"finalized",decision_status:"pass",score_bps:10000,
    created_at:new Date().toISOString(),finished_at:new Date().toISOString()};
  const counts = {pass:1,block:5,incomplete:2,undecided:1};
  const page = {items:[run],next_cursor:null,total:9,verdicts:counts};
  expect(isPage(page)).toBe(true);
  expect(isPage({...page,verdicts:null})).toBe(true);
  expect(isPage({...page,total:1})).toBe(false);
  expect(isPage({...page,verdicts:{...counts,pass:0,block:6}})).toBe(false);
  expect(isRun({...run,state:"abandoned"})).toBe(false);
  expect(isRun({...run,finished_at:null})).toBe(false);
  expect(isRun({...run,agent:{...pin,key:"Bad.Key"}})).toBe(false);
  expect(isRun({...run,score_bps:null})).toBe(false);
  expect(isRun({...run,decision_status:"incomplete",score_bps:null})).toBe(true);
});
