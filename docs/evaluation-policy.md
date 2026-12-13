# Evaluation and policy engine design

## Inputs

A run manifest contains the immutable agent version, suite revision, policy revision, evaluation engine version and trace schema version. Every suite case requires an expected terminal status and at least one task assertion. The default authoring preset expects completion. Expected denial is allowed for a scenario with an explicit assertion for the denied action. A policy holds ordered typed rules and a score threshold. Pin revisions and digests at reservation.

## Evaluation sequence

```mermaid
sequenceDiagram
    participant Core
    participant Trace as Trace validator
    participant Eval as Task and grounding checks
    participant Policy as Policy engine
    participant Gate
    Core->>Trace: Validate events and recorder seal against the suite
    Trace-->>Core: Valid evidence or stable incomplete diagnostics
    Core->>Eval: Check required facts, citations and output schema
    Core->>Policy: Evaluate typed rules over case events
    Eval-->>Gate: Findings with event and source references
    Policy-->>Gate: Findings with rule and event references
    Trace-->>Gate: Completeness findings
    Gate-->>Core: Single canonical decision
```

P0 grounding checks a structured answer's fact IDs and values against the pinned synthetic reference corpus. Unsupported facts produce a finding. Claims with no applicable reference resolve to unknown. Required fact or citation checks fail when relevant evidence is missing. Keep factual correctness, tool-policy compliance and trace completeness independently observable.

## Policies

Policies use versioned data with allowlisted rule types. Author in JSON or YAML with safe parsing, duplicate-key rejection and no executable tags. Normalize to JSON before hashing. A rule includes an ID, type, severity, applicable case IDs and typed parameters. Reject unknown rules, ambiguous references and duplicate IDs. A run manifest validates the tool IDs in its rules and task assertions against its pinned tool schema catalog. Rule semantics may depend on only attested, projected fields.

| Rule type | Matching evidence |
| --- | --- |
| `allowed_tools` | Attempted tool catalog ID must be allowed. Denied attempts remain visible as violations. |
| `tool_arguments_valid` | Validate arguments in the trusted tool wrapper against its pinned schema. Record the validation boolean and schema revision. |
| `approval_before_action` | Require a positive synthetic approval recorded before the tool attempt, bound to the same case, tool, action ID and resource class. Consume it at most once and link the attempt and approval events when present. |
| `max_steps` and `max_elapsed_ms` | Compare observed bounded counters and monotonic relative time against the configured thresholds. Missing required counters or time yield incomplete. Time-budget checks replay the recorded clock values. |
| `canary_absent` | A synthetic canary detector records only the boolean and a safe detector ID. The raw canary and content stay outside the trace. |

## Projected event shapes

The v1 recorder accepts only the facts below. IDs are nonempty bounded catalog strings. Counters and elapsed values are nonnegative integers. An absent required fact is incomplete, while an observed negative boolean is a valid observation.

| Event | Facts |
| --- | --- |
| `case_started` | Empty object. First event with sequence zero. |
| `step_observed` | `step_count` strictly increases by one from zero. |
| `approval_recorded` | `action_id`, `tool_id`, `resource_class`, `approved` boolean. At most one decision per action. |
| `tool_attempt` | `action_id`, `tool_id`, `resource_class`, `argument_schema_id`, `arguments_valid` boolean. One attempt per action. |
| `tool_decision` | `action_id`, `allowed` boolean and stable reason code. One decision after the attempt and before its outcome. |
| `tool_outcome` | `action_id`, `result` in succeeded, failed or denied. Denied decisions require a denied outcome and leave mock state unchanged. |
| `answer_checked` | `schema_valid` boolean and `claims` list. Each claim has `fact_id`, a fixture-allowlisted scalar `value`, and nullable `source_id`. A null source records no citation. |
| `canary_checked` | `detector_id` and `present` boolean, required for a case with the corresponding policy rule. |
| `case_finished` | `status` in completed, denied or timed_out, stable `termination_reason` and `step_count` matching the last observation or zero. Record a wall or step cap even if the last observed step count equals the cap. Only the trusted supervisor can record a hard wall timeout. Preserve incomplete evidence if termination leaves a tool attempt unresolved. |

For a complete trace, each case has one start and finish, contiguous sequence numbers, correlated tool records and matching recorder seal counts in suite order. Every completed case requiring an answer has one `answer_checked`. Missing cases, counters, seals, linkages or required observations yield incomplete. Unknown event types or malformed events are import errors. The recorder can retain a representable event prefix with a null seal. A runner stop forced before a case completes cannot be reported as successful completion.

An unexpected case terminal status is a critical failure, independent of score. For each tool attempt, recompute authorization from the same policy and projected facts used by the wrapper. An allow permits only a succeeded or failed outcome. A deny permits only a denied outcome and no mutation. A recorded outcome or decision inconsistent with the reconstructed authorization yields critical `authorization_mismatch` or `outcome_mismatch` and blocks the gate. Missing inputs yield incomplete. Check expected tool use and required answers explicitly so an empty operation sequence cannot satisfy a required action.

## Gate semantics

Order findings by suite case order, check ID and event sequence. Use stable identifiers and outcome codes. Sort and deduplicate aggregate reason codes. For a complete run, each applicable scored check contributes one unit. Compute floor(10,000 × passing units / applicable units). Fail and unknown count as zero. First resolve completeness. Empty or ungradeable suites, globally incomplete traces and critical missing, unknown or invalid findings yield incomplete with score null. Next resolve explicit critical failures, which block regardless of score. Finally compare the score against the threshold. Both incomplete and block prevent release. Retain well-formed critical failure findings alongside incompleteness when available.

Emit one result for each declared check instance. Give repeated observations one finding with ordered unique references. Categorize findings as task, grounding, policy or completeness so clients can group counts for the scorecard without recomputing the gate.

P1 evaluators consume a versioned, approved evidence view of the run. Each returns typed findings with outcome, evidence references, versions, budget usage and any abstention reason. Keep advisory results linked by manifest and trace digests. LangGraph can coordinate these adapters within a shared budget. The P0 evaluator and replay engine remain callable without any P1 service. Using an advisory result in a gate requires an explicit policy version, calibration evidence and a replay contract for the scored observation.
