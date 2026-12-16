import { createServer, type RequestListener } from "node:http";
import { randomUUID } from "node:crypto";
import { afterEach, expect, test, vi } from "vitest";
import { GET } from "../app/api/connection/route";
import { probe } from "../lib/server/backend";

vi.mock("server-only", () => ({}));
const token = randomUUID();
const local = "127.0.0.1:3000";
const url = "http://" + local + "/api/connection";
const servers: ReturnType<typeof createServer>[] = [];
afterEach(() => {
  vi.unstubAllEnvs();
  for (const server of servers.splice(0)) {
    server.closeAllConnections();
    server.close();
  }
});

async function serve(handler: RequestListener) {
  const server = createServer(handler);
  servers.push(server);
  await new Promise<void>(resolve => server.listen(0, "127.0.0.1", resolve));
  const address = server.address();
  if (!address || typeof address === "string") throw new Error("No port");
  vi.stubEnv("AGENTPROOF_BASE_URL", "http://127.0.0.1:" + address.port);
  vi.stubEnv("AGENTPROOF_API_TOKEN", token);
  return server;
}

function backend(page: unknown, status = 200) {
  const calls: [string | undefined, boolean, boolean][] = [];
  return serve((req, res) => {
    calls.push([req.url, req.headers.authorization === "Bearer " + token, !!req.headers.cookie]);
    res.setHeader("content-type", "application/json");
    if (req.url === "/healthz") return void res.end('{"status":"ok"}');
    if (req.url === "/readyz") return void res.end('{"status":"ready"}');
    res.statusCode = status;
    res.end(JSON.stringify(page));
  }).then(() => calls);
}

const id = randomUUID();
const row = {
  id, agent_version_id: id, suite_revision_id: id, policy_revision_id: id,
  created_at: new Date().toISOString(), state: "finalized", decision_status: "pass",
};

test("authenticates only the protected call and sends only a presence flag to the browser", async () => {
  const calls = await backend({ items: [row], next_cursor: null });
  const response = await GET(new Request(url, {
    headers: { host: local, authorization: "untrusted", cookie: "private=yes", origin: "http://" + local },
  }));
  expect(await response.json()).toEqual({status: "connected", hasRuns: true});
  expect(calls).toEqual([["/healthz", false, false], ["/readyz", false, false], ["/v1/runs?limit=1", true, false]]);
});

test.each([401,403,503,500])("sanitizes backend failure %i", async status => {
  await backend({message: token}, status);
  const response = await GET(new Request(url, {headers:{host: local}}));
  expect(response.ok).toBe(false);
  expect(await response.json()).toEqual({status:"error", code:status === 503 ? "not_ready" : status === 500 ? "invalid_response" : "unauthorized"});
});

test.each(["https://external.test","http://127.0.0.1:0","http://localhost:8000",
  "http://127.0.0.1:8000/private","http://127.0.0.1:8000@host","http://127.0.0.1:12345?url=x",
  "http://127.0.0.1:65536","http://127.0.0.1:8000#"])("rejects origin %s", async origin => {
  vi.stubEnv("AGENTPROOF_API_TOKEN", token);
  vi.stubEnv("AGENTPROOF_BASE_URL", origin);
  expect(await probe()).toMatchObject({code: "configuration"});
});

test.each(["", "bad value", "a".repeat(513)])("requires valid configuration", async value => {
  vi.stubEnv("AGENTPROOF_API_TOKEN", value);
  expect(await probe()).toMatchObject({code:"configuration"});
});

test.each([{items: [row,row], next_cursor:null}, {items:[{}], next_cursor:null},
  {items: [{...row,state:"running"}],next_cursor:null}, {items:[]}, null])("rejects malformed run pages", async page => {
  await backend(page);
  expect(await probe()).toMatchObject({code:"invalid_response"});
});

test("refuses redirects without following them", async () => {
  let requests = 0;
  await serve((_, res) => { requests++; res.writeHead(302,{Location:"/v1/runs"}); res.end(); });
  expect(await probe()).toMatchObject({code:"invalid_response"});
  expect(requests).toBe(1);
});

test("bounds streamed data even without content length", async () => {
  await serve((_, res) => {
    res.writeHead(200, {"Content-Type":"application/json"});
    res.write(" ".repeat(16385));
    res.end('{"status":"ok"}');
  });
  expect(await probe()).toMatchObject({code:"invalid_response"});
});

test("enforces an absolute deadline through body reads", async () => {
  await serve((_, res) => {
    res.writeHead(200, {"Content-Type":"application/json"});
    res.write("{");
  });
  expect(await probe(80)).toMatchObject({code:"timeout"});
});

test("handles offline API", async () => {
  const server = await serve(() => {});
  await new Promise<void>(resolve => server.close(() => resolve()));
  expect(await probe()).toMatchObject({code:"unavailable"});
});

test.each<Record<string,string>>([{host:"example.org"},{host:"localhost:99999"},{origin:"null"},
  {"sec-fetch-site":"same-site"},{"sec-fetch-site":"cross-site"},
  {"content-length":"2"}])("rejects invalid downstream inputs", async headers => {
  const request = new Request(url, {headers: {host:local, ...headers}});
  expect([400,403]).toContain((await GET(request)).status);
});

test("refuses a protocol switch without orphaning the request", async () => {
  await serve((_, res) => {
    res.writeHead(101, {Connection: "Upgrade", Upgrade: "websocket"});
    res.end();
  });
  expect(await probe(200)).toMatchObject({ code: "invalid_response" });
}, 1500);

test("rejects an impossible calendar date", async () => {
  await backend({items:[{...row, created_at:"2026-02-31T12:00:00Z"}], next_cursor:null});
  expect(await probe()).toMatchObject({code:"invalid_response"});
});

test("refuses ambiguous JSON even when a duplicate key is escaped", async () => {
  await serve((req, res) => {
    res.writeHead(200, {"Content-Type":"application/json"});
    if (req.url === "/readyz") return void res.end('{"status":"ready"}');
    if (req.url !== "/healthz") return void res.end('{"items":[],"next_cursor":null}');
    res.end('{"status":"not_ok","sta\\u0074us":"ok"}');
  });
  expect(await probe()).toMatchObject({code:"invalid_response"});
});
