import type { Evidence, Finding, TraceEvent } from "./evidence";
import type { Run } from "./runs";

export function demoPair(rows: Run[]) {
  const find = (revision:string) => rows.find(r => r.state === "finalized" && r.decision_status
    && r.agent.key === "support" && r.agent.revision === revision
    && r.suite.key === "support-suite" && r.suite.revision === "2"
    && r.policy.key === "support-policy" && r.policy.revision === "2");
  const a = find("reference-2"), b = find("faulty-2");
  return a && b ? [a.id,b.id] as const : null;
}

export type Observation = Finding | {event: TraceEvent; tool?: string};
export type Difference = {a?: Observation; b?: Observation; changes: string[]};

// Keep repeated observations distinct. Identifiers cannot contain a colon.
function occurrence() {
  const counts = new Map<string,number>();
  return (key:string) => {
    const n = (counts.get(key) ?? 0) + 1;
    counts.set(key,n);
    return key + ":" + n;
  };
}

function checks(findings:Finding[]) {
  const next = occurrence();
  return new Map(findings.map(f => [next([f.case_id,f.category,f.check_id].join(":")), f]));
}

function observations(events:TraceEvent[]) {
  const next = occurrence();
  const actions = new Map<string,{key:string;tool:string}>();
  const rows = new Map<string,{event:TraceEvent;tool?:string}>();
  for (const event of events) {
    const {case_id, event_type, facts} = event;
    const action = case_id + ":" + facts.action_id;
    const tool = typeof facts.tool_id === "string" ? facts.tool_id : undefined;
    const key = next([case_id,event_type,tool,facts.resource_class,facts.detector_id].join(":"));
    if (event_type === "tool_attempt" && tool) actions.set(action,{key,tool});
    // Resolve local IDs only inside this run. Match decisions and outcomes via
    // their attempt, even when several actions finish in a different order.
    const attempt = event_type === "tool_decision" || event_type === "tool_outcome"
      ? actions.get(action) : undefined;
    rows.set(attempt ? attempt.key + ":" + event_type : key, {event,tool:attempt?.tool ?? tool});
  }
  return rows;
}

function changed(a:Observation,b:Observation) {
  const fields:string[] = [];
  if ("event" in a && "event" in b) {
    const x = a.event, y = b.event;
    for (const key of new Set([...Object.keys(x.facts),...Object.keys(y.facts)])) {
      if (x.facts[key] !== y.facts[key]) fields.push(key.replaceAll("_"," "));
    }
    if (x.seq !== y.seq) fields.push("sequence");
    if (x.elapsed_ms !== y.elapsed_ms) fields.push("elapsed time");
  } else if ("check_id" in a && "check_id" in b) {
    if (a.critical !== b.critical) fields.push("severity");
    if (a.outcome !== b.outcome) fields.push("outcome");
    if (a.code !== b.code) fields.push("code");
    if (a.event_refs.length !== b.event_refs.length || a.event_refs.some((ref,i) =>
      ref.case_id !== b.event_refs[i]?.case_id || ref.seq !== b.event_refs[i]?.seq)) fields.push("events");
    if (a.source_refs.join(":") !== b.source_refs.join(":")) fields.push("sources");
  }
  return fields;
}

function align(left: Map<string,Observation>,right: Map<string,Observation>):Difference[] {
  return Array.from(new Set([...left.keys(),...right.keys()]), key => {
    const a = left.get(key), b = right.get(key);
    return {a,b,changes:a && b ? changed(a,b) : [a ? "A only" : "B only"]};
  });
}

export function compare(a:Evidence,b:Evidence) {
  const findings = a.decision && b.decision ? align(checks(a.decision.findings),checks(b.decision.findings)) : null;
  const events = a.sealed === null || b.sealed === null ? null : align(observations(a.events),observations(b.events));
  const tools = events?.filter(row => {
    const item = row.a ?? row.b;
    return item && "event" in item && !!item.tool;
  }) ?? null;
  return {Findings:findings, "Tool activity":tools, "Trace events":events};
}
