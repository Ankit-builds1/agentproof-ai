import "server-only";
import { isDecision } from "../evidence";
import { isInspection, isReplay } from "../reports";
import { object } from "../runs";

// Project fields only after AP-05 has verified these exact bytes. Never return
// the manifest, trace, configuration, claims, or arbitrary uploaded fields.
export function describe(report:unknown, verified:unknown) {
  if (!object(report) || !object(report.payload) || !object(verified)
    || verified.schema_version !== 1 || verified.trace_schema_version !== 1
    || report.schema_version !== verified.schema_version || report.payload_digest !== verified.payload_digest) return;
  const {manifest,trace,expected_decision:d} = report.payload;
  if (!object(manifest) || !object(manifest.agent) || !object(manifest.policy) || !object(manifest.suite)
    || manifest.engine_version !== verified.engine_version || manifest.trace_schema_version !== 1
    || !object(trace) || !(trace.seal === null || Array.isArray(trace.seal)) || !Array.isArray(trace.events)
    || !isDecision(d) || d.status !== verified.status || d.score_bps !== verified.score_bps
    || d.manifest_digest !== verified.manifest_digest || d.trace_digest !== verified.trace_digest
    || d.findings.length !== verified.finding_count) return;
  const summary = {
    schema_version:1, trace_schema_version:1, engine_version:verified.engine_version,
    payload_digest:verified.payload_digest, decision_digest:verified.decision_digest,
    agent:{key:manifest.agent.key,revision:manifest.agent.version},
    suite:{key:manifest.suite.key,revision:manifest.suite.revision},
    policy:{key:manifest.policy.key,revision:manifest.policy.revision},
    sealed:trace.seal !== null, event_count:trace.events.length, original:d,
  };
  return isInspection(summary) ? summary : undefined;
}

export function reproduction(data:unknown) {
  if (!object(data) || data.schema_version !== 1 || data.trace_schema_version !== 1 || !isReplay(data)) return;
  const {payload_digest,original_decision_digest,reproduced_decision_digest,decision} = data;
  return {payload_digest,original_decision_digest,reproduced_decision_digest,decision};
}
