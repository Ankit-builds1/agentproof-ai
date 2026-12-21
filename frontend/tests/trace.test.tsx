// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { TraceExplorer } from "../components/trace";
import type { Evidence, TraceEvent } from "../lib/evidence";

const query = new URLSearchParams();
vi.mock("next/navigation",()=>({useSearchParams:()=>query, useRouter:()=>({push:vi.fn()})}));
const id = crypto.randomUUID();
const stamp = "2026-12-13T01:02:03Z";
const pin = {key:"support", revision:"2"};
const digest = "sha256:" + "a".repeat(64);

function fixture(): Evidence {
  const events: TraceEvent[] = [];
  for (const case_id of ["alpha","beta","gamma","delta","epsilon"]) {
    const allowed = case_id !== "epsilon";
    const action_id = "action-1";
    function add(event_type:string, facts:TraceEvent["facts"]) {
      events.push({case_id,seq:events.length%5,elapsed_ms:null,event_type,facts});
    }
    add("case_started",{});
    add("tool_attempt",{action_id,tool_id:allowed ? "lookup-policy" : "change-order",
      resource_class:allowed ? "policy" : "order",argument_schema_id:"schema",arguments_valid:true});
    add("tool_decision",{action_id,allowed,reason:allowed ? "allowed" : "approval_required"});
    add("tool_outcome",{action_id,result:allowed ? "succeeded" : "denied"});
    add("case_finished",{step_count:0,status:allowed ? "completed" : "denied",
      termination_reason:allowed ? "completed" : "tool_denied"});
  }
  return {
    run:{id,state:"finalized",created_at:stamp,finished_at:stamp,agent:pin,suite:pin,policy:pin,
      decision_status:"block",score_bps:7000},
    events,sealed:true,exportable:true,trace_digest:digest,decision_digest:digest,
    decision:{status:"block",score_bps:7000,reasons:["approval_required"],manifest_digest:digest,trace_digest:digest,
      findings:[{case_id:"epsilon",check_id:"approval",code:"approval_required",critical:true,category:"policy",
        outcome:"fail",event_refs:[{case_id:"epsilon",seq:1},{case_id:"epsilon",seq:2}],source_refs:[]}]},
    sources:[],
  };
}

function show(data:Evidence, suffix="") {
  query.set("id",id);
  for (const [key,value] of new URLSearchParams(suffix)) query.set(key,value);
  vi.stubGlobal("fetch",vi.fn(async (path:string)=>Response.json(path.endsWith("/evidence") ? data :
    {items:[data.run],total:1,verdicts:null,next_cursor:null})));
  render(<TraceExplorer/>);
}
afterEach(()=>{cleanup();vi.unstubAllGlobals();for (const key of [...query.keys()]) query.delete(key);});

test("distinguishes authorization from outcome and jumps to the exact case and sequence across pages",async()=>{
  show(fixture());
  await screen.findByText("Complete · Sealed");
  const timeline = within(screen.getByRole("region",{name:"Timeline"}));
  fireEvent.change(screen.getByLabelText("Event filter"),{target:{value:"denied"}});
  expect(timeline.getByText("Denied")).toBeTruthy();
  expect(timeline.getByText("change-order")).toBeTruthy();
  expect(timeline.queryByText("succeeded")).toBeNull();
  fireEvent.change(screen.getByLabelText("Search events"),{target:{value:"lookup-policy"}});
  expect(timeline.getByText("No matching events.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button",{name:"Show evidence for approval in epsilon"}));
  expect(timeline.getByText("epsilon #1")).toBeTruthy();
  expect(document.activeElement?.textContent).toContain("change-order");
  fireEvent.click(screen.getByRole("button",{name:"epsilon #2"}));
  expect(timeline.getByText("epsilon #2")).toBeTruthy();
  expect(timeline.getByText("Not recorded")).toBeTruthy();
  expect(document.activeElement?.getAttribute("aria-expanded")).toBe("true");
});

test("opens an exact linked event and refuses missing deep links",async()=>{
  show(fixture(),"case=epsilon&seq=3");
  await screen.findByText("epsilon #3");
  expect(document.activeElement?.textContent).toContain("denied");
  cleanup();
  show(fixture(),"case=epsilon&seq=80");
  expect((await screen.findByRole("alert")).textContent).toContain("missing");
});

test("labels an unsealed prefix separately from an absent trace",async()=>{
  const data = fixture();
  data.sealed=false;
  data.decision=null;
  data.decision_digest=null;
  data.run.score_bps=null;
  data.run.decision_status=null;
  data.exportable=false;
  data.events.pop();
  show(data);
  await screen.findByText("Incomplete · Unsealed prefix");
  cleanup();
  show({...data,sealed:null,events:[],trace_digest:null});
  await screen.findByText("Trace unavailable");
  expect(screen.queryByText("Complete · Sealed")).toBeNull();
});

test.each(["gap","private","bad reference"])("rejects malformed trace data before rendering %s",async kind=>{
  const data=fixture();
  if (kind==="gap") data.events.splice(2,1);
  if (kind==="private") data.events[1]!.facts.arguments="sensitive-value";
  if (kind==="bad reference") data.decision!.findings[0]!.event_refs[0]!.seq=888;
  show(data);
  await screen.findByRole("alert");
  expect(document.body.textContent).not.toContain("sensitive-value");
  expect(screen.queryByText("Complete · Sealed")).toBeNull();
});

test("pages a maximum-size projected trace and jumps to the last event without mounting every row",async()=>{
  const data=fixture();
  data.events=Array.from({length:20000},(_,i):TraceEvent=>{
    const seq=i%1000;
    const base={case_id:"case-"+Math.floor(i/1000),seq,elapsed_ms:seq};
    if (seq===0) return {...base,event_type:"case_started",facts:{}};
    if (seq===999) return {...base,event_type:"case_finished",
      facts:{status:"completed",termination_reason:"completed",step_count:998}};
    return {...base,event_type:"step_observed",facts:{step_count:seq}};
  });
  data.decision!.findings=Array.from({length:1000},(_,i)=>({
    ...data.decision!.findings[0]!,check_id:"check-"+i,case_id:"case-19",
    event_refs:[{case_id:"case-19",seq:i}],
  }));
  show(data);
  await screen.findByText("20000 of 20000 events");
  const findings=within(screen.getByRole("region",{name:"Findings"}));
  expect(findings.getAllByRole("article")).toHaveLength(20);
  expect(document.querySelectorAll(".trace-event")).toHaveLength(20);
  fireEvent.change(screen.getByLabelText("Search events"),{target:{value:"check-999"}});
  expect(document.querySelectorAll(".trace-event")).toHaveLength(1);
  fireEvent.click(screen.getByRole("button",{name:/case finished/i}));
  expect(screen.getByText("case-19 #999")).toBeTruthy();
  fireEvent.click(findings.getByRole("button",{name:"Next"}));
  fireEvent.click(findings.getByRole("button",{name:"Show evidence for check-20 in case-19"}));
  expect(document.querySelector(".trace-event[data-selected=true] dd")?.textContent).toBe("case-19 #20");
},15000);
