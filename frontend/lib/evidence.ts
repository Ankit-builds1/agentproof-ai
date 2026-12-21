import { object, isRun, type Run, type Verdict } from "./runs";

export type EventRef = {case_id:string; seq:number};
export type TraceEvent = EventRef & {
  event_type:string;
  elapsed_ms:number|null;
  facts:Record<string,string|number|boolean>;
};
export type Finding = {
  case_id:string|null; check_id:string; code:string; critical:boolean;
  category:"task"|"grounding"|"policy"|"completeness";
  outcome:"pass"|"fail"|"unknown"|"missing"|"invalid";
  event_refs:EventRef[]; source_refs:string[];
};
export type Decision = {
  status:Verdict; score_bps:number|null; reasons:string[];
  manifest_digest:string; trace_digest:string; findings:Finding[];
};
export type Evidence = {
  run:Run; events:TraceEvent[]; sealed:boolean|null; trace_digest:string|null;
  decision:Decision|null; decision_digest:string|null;
  sources:{id:string;excerpt:string}[]; exportable:boolean;
};

export function identifier(v:unknown):v is string {
  return typeof v === "string" && /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(v);
}
export function digest(v:unknown):v is string {
  return typeof v === "string" && /^sha256:[a-f0-9]{64}$/.test(v);
}
const count = (v:unknown):v is number => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
const bool = (v:unknown) => typeof v === "boolean";
const oneOf = (...values:string[]) => (v:unknown) => typeof v === "string" && values.includes(v);
const action_id = (v:unknown) => typeof v === "string" && /^action-[1-9][0-9]{0,3}$/.test(v);
const tool = {action_id,tool_id:identifier,resource_class:oneOf("order","policy")};
// Only fields projected for the dashboard. In particular, answer claims and tool arguments stay out.
const facts:Record<string,Record<string,(value:unknown)=>boolean>> = {
  case_started:{},
  step_observed:{step_count:count},
  approval_recorded:{...tool,approved:bool},
  tool_attempt:{...tool,argument_schema_id:identifier,arguments_valid:bool},
  tool_decision:{action_id,allowed:bool,reason:oneOf("allowed","invalid_arguments","tool_not_allowed","approval_required")},
  tool_outcome:{action_id,result:oneOf("succeeded","failed","denied")},
  answer_checked:{schema_valid:bool},
  canary_checked:{detector_id:identifier,present:bool},
  case_finished:{step_count:count,status:oneOf("completed","denied","timed_out"),
    termination_reason:oneOf("completed","tool_denied","step_limit","wall_timeout")},
};

function reference(v:unknown):v is EventRef {
  return object(v) && identifier(v.case_id) && count(v.seq) && v.seq < 1000;
}
function event(v:unknown):v is TraceEvent {
  if (!object(v) || Object.keys(v).length !== 5 || !identifier(v.event_type)
    || !Object.hasOwn(facts,v.event_type) || !(v.elapsed_ms === null || count(v.elapsed_ms))) return false;
  const shape = facts[v.event_type]!;
  const fields = v.facts;
  return reference(v) && object(fields) && Object.keys(fields).length === Object.keys(shape).length
    && Object.entries(shape).every(([key,validate]) => validate(fields[key]));
}
function finding(v:unknown):v is Finding {
  return object(v) && Object.keys(v).length === 8 && (v.case_id === null || identifier(v.case_id))
    && identifier(v.check_id) && identifier(v.code) && bool(v.critical)
    && oneOf("task","grounding","policy","completeness")(v.category)
    && oneOf("pass","fail","unknown","missing","invalid")(v.outcome)
    && Array.isArray(v.source_refs) && v.source_refs.length <= 100 && v.source_refs.every(identifier)
    && Array.isArray(v.event_refs) && v.event_refs.length <= 1000
    && v.event_refs.every(r=>reference(r) && Object.keys(r).length === 2);
}
export function isDecision(v:unknown):v is Decision {
  return object(v) && Object.keys(v).length === 6 && digest(v.manifest_digest) && digest(v.trace_digest)
    && Array.isArray(v.reasons) && v.reasons.every(identifier)
    && Array.isArray(v.findings) && v.findings.every(finding)
    && (v.status === "incomplete" ? v.score_bps === null :
      oneOf("pass","block")(v.status) && count(v.score_bps) && v.score_bps <= 10000);
}

export function isEvidence(v:unknown):v is Evidence {
  if (!object(v) || Object.keys(v).length !== 8 || !isRun(v.run) || !bool(v.exportable)
    || !Array.isArray(v.events) || v.events.length > 20000
    || !Array.isArray(v.sources) || !v.sources.every(s=>object(s) && Object.keys(s).length === 2
      && identifier(s.id) && typeof s.excerpt === "string")) return false;
  if (v.sealed === null ? v.trace_digest !== null || v.events.length !== 0 :
    !bool(v.sealed) || !digest(v.trace_digest) || !v.events.length || v.run.state !== "finalized") return false;
  const counts = new Map<string,number>();
  const actions = new Map<string,string>();
  let previous:TraceEvent|undefined;
  for (const item of v.events) {
    if (!event(item) || item.seq !== (counts.get(item.case_id) ?? 0)
      || (item.seq === 0) !== (item.event_type === "case_started")
      || (previous && (previous.event_type === "case_finished") !== (item.case_id !== previous.case_id))) return false;
    // Reject orphaned projections. Never reinterpret the recorded authorization or outcome.
    if (item.event_type.startsWith("tool_")) {
      const key = item.case_id+":"+item.facts.action_id;
      const expected = item.event_type === "tool_attempt" ? undefined :
        item.event_type === "tool_decision" ? "tool_attempt" : "tool_decision";
      if (actions.get(key) !== expected) return false;
      actions.set(key,item.event_type);
    }
    counts.set(item.case_id,item.seq+1);
    previous = item;
  }
  if (counts.size > 20 || (v.sealed && (previous?.event_type !== "case_finished"
    || [...actions.values()].some(step=>step!=="tool_outcome")))) return false;
  const sources = new Set(v.sources.map(source=>source.id));
  const d = v.decision;
  if (d === null) return v.run.decision_status === null && v.decision_digest === null && !v.exportable;
  return isDecision(d) && digest(v.decision_digest) && d.trace_digest === v.trace_digest
    && d.status === v.run.decision_status && d.score_bps === v.run.score_bps
    && (v.sealed === true || d.status === "incomplete") && (!v.exportable || d.status !== "pass")
    && d.findings.every(f=>f.source_refs.every(id=>sources.has(id)) && f.event_refs.every(r=>
      (f.case_id === null || f.case_id === r.case_id) && r.seq < (counts.get(r.case_id) ?? 0)));
}
