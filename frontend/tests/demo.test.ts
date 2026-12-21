import { randomUUID } from "node:crypto";
import { request } from "node:http";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { POST as submit } from "../app/api/runs/route";
import { GET as download } from "../app/api/runs/[id]/report/route";
import { POST as upload } from "../app/api/reports/[action]/route";
import { GET as sample } from "../app/api/sample/route";
import { backend } from "../lib/server/backend";
import { guard } from "../lib/server/boundary";
import { proxy } from "../proxy";

vi.mock("server-only", () => ({}));
vi.mock("../lib/mode", () => ({isDemo:true}));
vi.mock("node:http", () => ({request:vi.fn(() => { throw new Error("offline"); })}));

const host = "agentproof-demo.onrender.com";
const origin = "https://" + host;
const headers = {host, origin, "sec-fetch-site":"same-origin"};
beforeEach(() => vi.stubEnv("RENDER_EXTERNAL_HOSTNAME",host));
afterEach(() => { vi.unstubAllEnvs(); vi.clearAllMocks(); });

test("only the assigned Render origin or local health probe can read demo data", async () => {
  expect(guard(new Request(origin,{headers}))).toBeUndefined();
  expect(guard(new Request("http://127.0.0.1:10000", {headers:{host:"127.0.0.1:10000"}}))).toBeUndefined();
  for (const extra of [{origin:"http://"+host}, {host:"other.onrender.com",origin:"https://other.onrender.com"},
    {origin:"null"}, {"sec-fetch-site":"cross-site"}]) {
    expect((await sample(new Request(origin+"/api/sample",{headers:{...headers,...extra}}))).status).toBe(403);
  }
  expect((await sample(new Request(origin+"/api/sample?source=other",{headers}))).status).toBe(400);
  expect(request).not.toHaveBeenCalled();
});

test("even same-origin intent cannot submit, import, replay or export", async () => {
  for (const action of ["submit","inspect","replay"]) {
    const post = new Request(origin,{method:"POST",body:"{}",headers:{
      ...headers, "content-type":"application/json", "x-agentproof-action":action,
    }});
    const response = action === "submit" ? await submit(post) : await upload(post,{params:Promise.resolve({action})});
    expect(response.status).toBe(405);
    expect(post.bodyUsed).toBe(false);
  }
  expect((await download(new Request(origin,{headers}),{params:Promise.resolve({id:randomUUID()})})).status).toBe(403);
  for (const method of ["POST","PUT","PATCH","DELETE"]) {
    expect(proxy(new Request(origin,{method}))?.status).toBe(405);
  }
  expect(request).not.toHaveBeenCalled();
});

test("the demo client rejects owner operations and unexpected paths before networking", async () => {
  const call = backend();
  for (const path of ["/v1/dashboard/fixtures","/v1/dashboard/runs/../fixtures","/v1/dashboard/runs?limit=50",
    "/v1/runs/id/report"] as const) {
    await expect(call({path})).rejects.toMatchObject({code:"denied"});
  }
  await expect(call({path:"/v1/runs",body:"{}"})).rejects.toMatchObject({code:"denied"});
  await expect(call({path:"/v1/reports/replay",body:Buffer.from("{}")})).rejects.toMatchObject({code:"denied"});
  expect(request).not.toHaveBeenCalled();
});

test("sample access uses the fixed loopback port and no credentials", async () => {
  vi.stubEnv("AGENTPROOF_API_TOKEN", randomUUID());
  vi.stubEnv("AGENTPROOF_BASE_URL","http://127.0.0.1:9999");
  const result = await sample(new Request(origin+"/api/sample",{headers:{...headers,authorization:"ignored"}}));
  expect(result.status).toBe(503);
  expect(request).toHaveBeenCalledWith(expect.objectContaining({
    hostname:"127.0.0.1",port:8000,path:"/v1/demo/sample",method:"GET",headers:{},
  }),expect.any(Function));
});
