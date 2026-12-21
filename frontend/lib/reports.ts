import { digest, identifier, isDecision, type Decision } from "./evidence";
import { object, type Pin } from "./runs";

export const REPORT_LIMIT = 16 * 1024 * 1024;
export type Inspection = {
  schema_version:1; engine_version:string; trace_schema_version:1;
  payload_digest:string; decision_digest:string; original:Decision;
  agent:Pin; suite:Pin; policy:Pin; sealed:boolean; event_count:number;
};
export type Replay = {
  payload_digest:string; original_decision_digest:string; reproduced_decision_digest:string;
  decision:Decision;
};

function pin(v:unknown) {
  return object(v) && typeof v.key === "string" && /^[a-z][a-z0-9-]{0,63}$/.test(v.key) && identifier(v.revision);
}
export function isInspection(v:unknown):v is Inspection {
  return object(v) && v.schema_version === 1 && v.trace_schema_version === 1 && identifier(v.engine_version)
    && digest(v.payload_digest) && digest(v.decision_digest) && isDecision(v.original)
    && pin(v.agent) && pin(v.suite) && pin(v.policy) && typeof v.sealed === "boolean"
    && typeof v.event_count === "number" && Number.isInteger(v.event_count) && v.event_count >= 0 && v.event_count <= 20000;
}
export function isReplay(v:unknown):v is Replay {
  return object(v) && digest(v.payload_digest) && digest(v.original_decision_digest)
    && digest(v.reproduced_decision_digest) && isDecision(v.decision);
}
