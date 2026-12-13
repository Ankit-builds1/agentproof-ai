"""Versioned portable reports and deterministic offline replay."""

from typing import ClassVar, Final

from pydantic import ValidationError

from agentproof.domain.canonical import (
    MAX_REPORT_BYTES,
    JsonObject,
    JsonValue,
    bytes_digest,
    canonical_bytes,
    parse_json,
)
from agentproof.domain.contracts import (
    Contract,
    Decision,
    DecisionStatus,
    Digest,
    Identifier,
    Nonnegative,
    RecordedTrace,
    RunManifest,
    ScoreBps,
    VersionV1,
)
from agentproof.domain.errors import InvalidInput
from agentproof.domain.evaluation import ENGINE_VERSION, evaluate

REPORT_SCHEMA_VERSION: Final = 1
TRACE_SCHEMA_VERSION: Final = 1


class UnsupportedReportVersion(InvalidInput):
    code = "unsupported_report_version"


class UnsupportedEvaluatorVersion(InvalidInput):
    code = "unsupported_evaluator_version"


class UnsupportedTraceVersion(InvalidInput):
    code = "unsupported_trace_version"


class ReportIntegrityError(InvalidInput):
    code = "report_digest_mismatch"


class ReplayMismatch(InvalidInput):
    code = "replay_mismatch"


class ReplayResult(Contract):
    byte_limit: ClassVar[int] = Decision.byte_limit + 1024
    schema_version: VersionV1
    engine_version: Identifier
    trace_schema_version: VersionV1
    payload_digest: Digest
    original_decision_digest: Digest
    reproduced_decision_digest: Digest
    decision: Decision


class ReportInspection(Contract):
    schema_version: VersionV1
    engine_version: Identifier
    trace_schema_version: VersionV1
    status: DecisionStatus
    score_bps: ScoreBps | None
    finding_count: Nonnegative
    manifest_digest: Digest
    trace_digest: Digest
    decision_digest: Digest
    payload_digest: Digest


def inspect_result(result: ReplayResult) -> ReportInspection:
    decision = result.decision
    return ReportInspection(
        schema_version=result.schema_version,
        engine_version=result.engine_version,
        trace_schema_version=result.trace_schema_version,
        status=decision.status,
        score_bps=decision.score_bps,
        finding_count=len(decision.findings),
        manifest_digest=decision.manifest_digest,
        trace_digest=decision.trace_digest,
        decision_digest=result.reproduced_decision_digest,
        payload_digest=result.payload_digest,
    )


def _object(value: JsonValue, name: str) -> JsonObject:
    if not isinstance(value, dict):
        raise InvalidInput(f"Invalid report {name} shape")
    return value


def _snapshot[T: Contract](value: JsonObject, model: type[T], raw: bytes) -> T:
    try:
        snapshot = model.model_validate(value)
    except ValidationError:
        raise InvalidInput(f"Input does not match the {model.__name__} contract") from None
    # A complete snapshot must supply the fields that its digest attests to.
    if snapshot.canonical_bytes() != raw:
        raise InvalidInput(f"Report requires a normalized snapshot for {model.__name__}")
    return snapshot


def _trace_version(value: JsonValue) -> None:
    if type(value) is not int:
        raise InvalidInput("Report trace schema version must use an integer")
    if value != TRACE_SCHEMA_VERSION:
        raise UnsupportedTraceVersion("Unsupported trace schema version. Use a matching release.")


def replay_report(raw: bytes) -> ReplayResult:
    """Validate all digests, then recompute and compare the full normalized decision."""
    outer = _object(parse_json(raw, max_bytes=MAX_REPORT_BYTES), "envelope")
    version = outer.get("schema_version")
    if type(version) is not int:
        raise InvalidInput("Report schema version must use an integer")
    if version != REPORT_SCHEMA_VERSION:
        raise UnsupportedReportVersion("Unsupported report schema version. Use a matching release.")
    if outer.keys() != {"schema_version", "payload", "payload_digest"}:
        raise InvalidInput("Invalid report envelope shape")
    payload = _object(outer["payload"], "payload")
    if payload.keys() != {"manifest", "trace", "expected_decision"}:
        raise InvalidInput("Invalid report payload shape")

    actual_payload_digest = bytes_digest(
        canonical_bytes({"schema_version": version, "payload": payload})
    )
    if outer["payload_digest"] != actual_payload_digest:
        raise ReportIntegrityError("Report payload digest does not match")

    manifest_value = _object(payload["manifest"], "manifest")
    trace_value = _object(payload["trace"], "trace")
    decision_value = _object(payload["expected_decision"], "expected decision")
    if not isinstance(manifest_value.get("engine_version"), str):
        raise InvalidInput("Report evaluator version must use an identifier")
    if manifest_value["engine_version"] != ENGINE_VERSION:
        raise UnsupportedEvaluatorVersion("Unsupported evaluator version. Use a matching release.")
    _trace_version(manifest_value.get("trace_schema_version"))
    _trace_version(trace_value.get("schema_version"))

    original = canonical_bytes(decision_value, max_bytes=Decision.byte_limit)
    manifest_raw = canonical_bytes(manifest_value, max_bytes=RunManifest.byte_limit)
    trace_raw = canonical_bytes(trace_value, max_bytes=RecordedTrace.byte_limit)
    if decision_value.get("manifest_digest") != bytes_digest(manifest_raw):
        raise ReportIntegrityError("Report manifest digest does not match")
    if decision_value.get("trace_digest") != bytes_digest(trace_raw):
        raise ReportIntegrityError("Report trace digest does not match")
    manifest = _snapshot(manifest_value, RunManifest, manifest_raw)
    trace = _snapshot(trace_value, RecordedTrace, trace_raw)

    decision = evaluate(manifest, trace)
    reproduced = decision.canonical_bytes()
    # Equality with the typed evaluator output also validates all findings and references.
    if reproduced != original:
        raise ReplayMismatch("Report does not match the recomputed decision")
    return ReplayResult(
        schema_version=REPORT_SCHEMA_VERSION,
        engine_version=manifest.engine_version,
        trace_schema_version=manifest.trace_schema_version,
        payload_digest=actual_payload_digest,
        original_decision_digest=bytes_digest(original),
        reproduced_decision_digest=bytes_digest(reproduced),
        decision=decision,
    )


def build_report(manifest: RunManifest, trace: RecordedTrace, decision: Decision) -> bytes:
    """Encode caller-approved projected snapshots of a blocked or incomplete decision."""
    if decision.status not in {"block", "incomplete"}:
        raise InvalidInput("Portable export requires a blocked or incomplete decision")
    content: JsonObject = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "payload": {
            "manifest": parse_json(manifest.canonical_bytes()),
            "trace": parse_json(trace.canonical_bytes()),
            "expected_decision": parse_json(decision.canonical_bytes()),
        },
    }
    content["payload_digest"] = bytes_digest(canonical_bytes(content))
    raw = canonical_bytes(content)
    replay_report(raw)
    return raw
