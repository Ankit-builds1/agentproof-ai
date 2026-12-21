import { randomUUID } from "node:crypto";
import { createServer } from "node:http";
import { afterEach, expect, test, vi } from "vitest";
import { POST } from "../app/api/reports/[action]/route";
import { GET as download } from "../app/api/runs/[id]/report/route";
import { GET as evidence } from "../app/api/runs/[id]/evidence/route";
import { REPORT_LIMIT } from "../lib/reports";

vi.mock("server-only",()=>({}));
const host = "127.0.0.1:3000", origin = "http://"+host;
const headers = {host,origin,"sec-fetch-site":"same-origin","content-type":"application/json"};
const token = randomUUID(), id = randomUUID(), hash = "sha256:"+"1".repeat(64);
const decision = {status:"block",score_bps:7000,manifest_digest:hash,trace_digest:hash,reasons:["access"],
  findings:[{case_id:"test",check_id:"access",code:"denied",critical:true,outcome:"fail",
    category:"policy",source_refs:[],event_refs:[{case_id:"test",seq:1}]}]};
const report = {schema_version:1,payload_digest:hash,payload:{manifest:{},trace:{},expected_decision:decision}};
const replay = {schema_version:1,trace_schema_version:1,payload_digest:hash,decision,
  original_decision_digest:hash,reproduced_decision_digest:hash};
const raw = JSON.stringify(report,null,2)+"\n";
const servers:ReturnType<typeof createServer>[] = [];
afterEach(()=>{
  vi.unstubAllEnvs();
  for (const server of servers.splice(0)) {server.closeAllConnections();server.close();}
});
async function upstream(body:string,status=200) {
  const calls:unknown[]=[];
  const server=createServer(async(req,res)=>{
    let bytes="";
    for await (const part of req) bytes+=part;
    calls.push([req.method,req.url,req.headers.authorization === "Bearer "+token,req.headers.cookie,bytes===raw]);
    res.writeHead(status,{"Content-Type":"application/json"});
    res.end(body);
  });
  servers.push(server);
  await new Promise<void>(resolve=>server.listen(0,"127.0.0.1",resolve));
  const address=server.address();
  if (!address || typeof address==="string") throw Error("No port");
  vi.stubEnv("AGENTPROOF_API_TOKEN",token);
  vi.stubEnv("AGENTPROOF_BASE_URL","http://127.0.0.1:"+address.port);
  return calls;
}
function post(action="replay",extra={},body=raw) {
  const request=new Request(origin+"/api/reports/"+action,{method:"POST",body,headers:{
    ...headers,"x-agentproof-action":action,authorization:"ignored",cookie:"browser=yes",...extra,
  }});
  return POST(request,{params:Promise.resolve({action})});
}
test("report actions require matching intent and bounded JSON before contacting the API",async()=>{
  const calls=await upstream("{}");
  for (const action of ["inspect","replay"]) {
    for (const extra of [{origin:"null"},{host:"example.org"},{"x-agentproof-action":"submit"},{"sec-fetch-site":"same-site"}])
      expect((await post(action,extra)).status).toBe(403);
    expect((await post(action,{"content-type":"text/plain"})).status).toBe(415);
    expect((await post(action,{"content-encoding":"gzip"})).status).toBe(415);
    expect((await post(action,{"content-length":String(REPORT_LIMIT+1)})).status).toBe(413);
  }
  expect((await post("replay",{}," ".repeat(REPORT_LIMIT+1))).status).toBe(413);
  expect((await post("submit")).status).toBe(400);
  expect(calls).toHaveLength(0);
});
test("preserves uploaded bytes and never forwards client credentials",async()=>{
  const calls=await upstream(JSON.stringify({...replay,private:token}));
  const result=await post();
  expect(result.status).toBe(200);
  expect((await result.text()).includes(token)).toBe(false);
  expect(calls).toEqual([["POST","/v1/reports/replay",true,undefined,true]]);
});
test.each(["verdict","reference","digest"])("rejects a contradictory replay %s",async kind=>{
  const data=structuredClone(replay);
  if (kind==="verdict") data.decision.status="pass";
  if (kind==="reference") data.decision.findings[0]!.event_refs[0]!.seq=2;
  if (kind==="digest") data.reproduced_decision_digest="sha256:"+"2".repeat(64);
  await upstream(JSON.stringify(data));
  const result=await post();
  expect(result.status).toBe(422);
  expect(await result.json()).toEqual({status:"error",code:"report_mismatch"});
});
test("accepts signed integer zero only after the backend confirms replay",async()=>{
  const zero = {...decision,score_bps:0};
  await upstream(JSON.stringify({...replay,decision:zero}));
  const response=await post("replay",{},raw.replace('"score_bps": 7000','"score_bps": -0'));
  expect(response.status).toBe(200);
  expect((await response.json()).decision.score_bps).toBe(0);
});
test("reports unavailable verification without forwarding error payloads",async()=>{
  await upstream(token,503);
  expect(await (await post("inspect")).json()).toEqual({status:"error",code:"verification_unavailable"});
});
test("returns exact attachment bytes for a pinned run and rejects caller paths",async()=>{
  const calls=await upstream(raw);
  const request=new Request(origin+"/api/runs/"+id+"/report",{headers});
  const response=await download(request,{params:Promise.resolve({id})});
  expect(response.headers.get("content-disposition")).toBe('attachment; filename="'+id+'.agentproof.json"');
  expect(await response.text()).toBe(raw);
  expect((await download(request,{params:Promise.resolve({id:"../other"})})).status).toBe(400);
  expect(calls).toEqual([["GET","/v1/runs/"+id+"/report",true,undefined,false]]);
});
test.each(["missing_evidence_reference","storage_unavailable"])("fails closed on %s",async code=>{
  await upstream(JSON.stringify({code,message:token}),503);
  const response=await evidence(new Request(origin+"/api/runs/"+id+"/evidence",{headers}),{params:Promise.resolve({id})});
  expect(response.status).toBe(503);
  expect(await response.json()).toEqual({status:"error",code:code==="storage_unavailable"?"evidence":"missing_reference"});
});
