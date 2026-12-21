import { randomUUID } from "node:crypto";
import { expect, test } from "vitest";
import { compare, demoPair } from "../lib/compare";
import { isEvidence, type Evidence, type Finding, type TraceEvent } from "../lib/evidence";

const digest = "sha256:" + "a".repeat(64);
const check:Finding = {case_id:"one",check_id:"access",code:"rule_satisfied",category:"policy",
  outcome:"pass",critical:true,event_refs:[{case_id:"one",seq:1}],source_refs:[]};
function event(seq:number,event_type:string,facts:TraceEvent["facts"]={}):TraceEvent {
  return {case_id:"one",seq,event_type,elapsed_ms:null,facts};
}
function sample(revision="reference-2"):Evidence {
  const time = "2026-01-01T00:00:00Z";
  const action_id = "action-1";
  return {
    run:{id:randomUUID(),agent:{key:"support",revision},suite:{key:"support-suite",revision:"2"},
      policy:{key:"support-policy",revision:"2"},decision_status:"pass",score_bps:10000,
      state:"finalized",created_at:time,finished_at:time},
    decision:{status:"pass",score_bps:10000,reasons:[],findings:[check],trace_digest:digest,manifest_digest:digest},
    events:[event(0,"case_started"),
      event(1,"tool_attempt",{action_id,tool_id:"lookup-policy",resource_class:"policy",
        argument_schema_id:"lookup",arguments_valid:true}),
      event(2,"tool_decision",{action_id,allowed:true,reason:"allowed"}),
      event(3,"tool_outcome",{action_id,result:"succeeded"}),
      event(4,"case_finished",{status:"completed",step_count:0,termination_reason:"completed"})],
    decision_digest:digest,trace_digest:digest,sealed:true,sources:[],exportable:false,
  };
}

test("selects the newest packaged pair by agent, suite and policy pins, ignoring custom revisions",()=>{
  const a = sample().run, b = sample("faulty-2").run;
  const otherPolicy = {...a,id:randomUUID(),policy:{...a.policy,revision:"1"}};
  expect(demoPair([otherPolicy,b])).toBeNull();
  expect(demoPair([sample("reference-1").run,otherPolicy,b,a,sample().run])).toEqual([a.id,b.id]);
});

test("same verdict still exposes severity, changed evidence and one-sided checks",()=>{
  const a=sample(), b=sample("faulty-2");
  a.decision!.findings = [check,{...check,check_id:"old"}];
  b.decision!.findings = [{...check,critical:false,event_refs:[{case_id:"one",seq:2}],source_refs:["citation"]},
    {...check,check_id:"new"}];
  expect(compare(a,b).Findings?.map(row=>row.changes)).toEqual([["severity","events","sources"],["A only"],["B only"]]);
});

test("equal scores and matching action IDs still expose changed authorization and outcome",()=>{
  const a=sample(), b=sample();
  b.events[2]!.facts = {action_id:"action-1",allowed:false,reason:"approval_required"};
  b.events[3]!.facts.result = "denied";
  expect(compare(a,b)["Tool activity"]?.map(row=>row.changes)).toEqual([[],["allowed","reason"],["result"]]);
  b.events[1]!.facts.tool_id="change-order";
  expect(compare(a,b)["Tool activity"]?.map(row=>row.changes)).toEqual([
    ["A only"],["A only"],["A only"],["B only"],["B only"],["B only"]]);
});

test("pairs interleaved decisions with their attempt within each run",()=>{
  const a=sample(), b=sample();
  const attempt = event(2,"tool_attempt",{...a.events[1]!.facts,action_id:"action-2"});
  const first=event(3,"tool_decision",a.events[2]!.facts);
  const second=event(4,"tool_decision",{action_id:"action-2",allowed:false,reason:"approval_required"});
  a.events = [...a.events.slice(0,2),attempt,first,second];
  b.events = [...b.events.slice(0,2),attempt,{...second,seq:3},{...first,seq:4}];
  expect(compare(a,b)["Tool activity"]?.map(row=>row.changes)).toEqual([[],[],["sequence"],["sequence"]]);
});

test("distinguishes missing traces, unsealed prefixes and invalid evidence at the comparison boundary",()=>{
  const a=sample(), b=sample();
  expect(isEvidence(a)).toBe(true);
  expect(isEvidence({...a,trace_digest:"sha256:"+"b".repeat(64)})).toBe(false);
  expect(isEvidence({...a,events:a.events.slice(1)})).toBe(false);
  b.sealed=false;
  b.events=b.events.slice(0,2);
  b.run.decision_status=b.decision!.status="incomplete";
  b.run.score_bps=b.decision!.score_bps=null;
  expect(isEvidence(b)).toBe(true);
  expect(compare(a,b)["Tool activity"]?.map(row=>row.changes)).toEqual([[],["A only"],["A only"]]);
  b.sealed=null;
  b.events=[];
  b.decision=b.decision_digest=b.trace_digest=b.run.decision_status=null;
  expect(isEvidence(b)).toBe(true);
  expect(compare(a,b)).toEqual({Findings:null,"Tool activity":null,"Trace events":null});
});

test("rejects orphan outcomes and references outside the recorded case or pinned sources",()=>{
  const a = sample();
  const orphan = [a.events[0],{...a.events[3],seq:1},{...a.events[4],seq:2}];
  expect(isEvidence({...a,events:orphan})).toBe(false);
  const b = sample();
  b.decision!.findings = [{...check,case_id:"other"}];
  expect(isEvidence(b)).toBe(false);
  b.decision!.findings = [{...check,source_refs:["missing"]}];
  expect(isEvidence(b)).toBe(false);
});

test("aligns 20,000 events without confusing repeated occurrences or cases",()=>{
  const a=sample(), b=sample();
  a.events=Array.from({length:20000},(_,i)=>({
    ...event(i%1000,"step_observed",{step_count:i%1000}),case_id:"case-"+Math.floor(i/1000),
  }));
  b.events=a.events.slice();
  b.events[19999]={...a.events[19999]!,elapsed_ms:200};
  const rows=compare(a,b)["Trace events"]!;
  expect(rows).toHaveLength(20000);
  expect(rows.filter(row=>row.changes.length)).toEqual([rows.at(-1)]);
  expect(rows.at(-1)?.changes).toEqual(["elapsed time"]);
});
