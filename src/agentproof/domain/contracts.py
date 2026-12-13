"""Typed registry, manifest and recorded trace contracts for v1."""

from typing import Annotated, ClassVar, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticSerializationError

from agentproof.domain.canonical import (
    MAX_DEPTH,
    MAX_SAFE_INTEGER,
    JsonObject,
    JsonScalar,
    canonical_bytes,
    parse_json,
)
from agentproof.domain.errors import InvalidInput

type Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,63}$")]
type Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")]
type Nonnegative = Annotated[int, Field(ge=0, le=MAX_SAFE_INTEGER)]
type TerminalStatus = Literal["completed", "denied", "timed_out"]

CONFIG_BYTES = 16 * 1024
# Account for payload.manifest.agent.config and payload.trace.events[].facts.
CONFIG_DEPTH = MAX_DEPTH - 4
FACTS_DEPTH = MAX_DEPTH - 5
MANIFEST_BYTES = 256 * 1024
MAX_CASES = 20
MAX_EVENTS_PER_CASE = 1000


def _require_integer_version(value: object) -> object:
    if type(value) is not int:
        raise InvalidInput("Schema version must use an integer")
    return value


def _require_replay_safe(value: object) -> object:
    canonical_bytes(value)
    return value


type VersionV1 = Annotated[Literal[1], BeforeValidator(_require_integer_version)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, hide_input_in_errors=True)
    byte_limit: ClassVar[int] = MANIFEST_BYTES
    dump_mode: ClassVar[Literal["python", "json"]] = "python"

    @classmethod
    def from_json(cls, raw: bytes | str) -> Self:
        parse_json(raw, max_bytes=cls.byte_limit)
        try:
            return cls.model_validate_json(raw)
        except ValidationError:
            raise InvalidInput(f"Input does not match the {cls.__name__} contract") from None

    def canonical_bytes(self) -> bytes:
        try:
            payload = self.model_dump(mode=self.dump_mode, warnings="error")
        except PydanticSerializationError:
            raise InvalidInput(f"Input does not match the {type(self).__name__} contract") from None
        return canonical_bytes(payload, max_bytes=self.byte_limit)


class AgentSpec(Contract):
    key: Key
    display_name: Annotated[str, StringConstraints(min_length=1, max_length=100)]

    @field_validator("display_name")
    @classmethod
    def check_display_name(cls, value: str) -> str:
        if "\x00" in value:
            raise InvalidInput("Display name must not contain NUL")
        canonical_bytes(value)
        return value


class AgentVersionSpec(Contract):
    version: Identifier
    adapter_id: Key
    config: JsonObject

    @field_validator("config", mode="before")
    @classmethod
    def check_config(cls, value: object) -> object:
        canonical_bytes(value, max_bytes=CONFIG_BYTES, max_depth=CONFIG_DEPTH)
        return value


class RunRequest(Contract):
    dump_mode: ClassVar[Literal["json"]] = "json"

    request_key: UUID
    agent_version_id: UUID
    suite_revision_id: UUID
    policy_revision_id: UUID


class ReferenceFact(Contract):
    source_id: Identifier
    fact_id: Identifier
    value: Annotated[JsonScalar, BeforeValidator(_require_replay_safe)]
    excerpt: Annotated[
        str, StringConstraints(min_length=1, max_length=1024), BeforeValidator(_require_replay_safe)
    ]


class AnswerAssertion(Contract):
    id: Identifier
    type: Literal["answer_valid"]


class FactAssertion(Contract):
    id: Identifier
    type: Literal["fact_equals"]
    source_id: Identifier
    fact_id: Identifier


class ToolAssertion(Contract):
    id: Identifier
    type: Literal["tool_attempted", "action_denied"]
    tool_id: Identifier


type TaskAssertion = Annotated[
    AnswerAssertion | FactAssertion | ToolAssertion, Field(discriminator="type")
]


class Scenario(Contract):
    case_id: Identifier
    expected_terminal_status: TerminalStatus
    assertions: Annotated[list[TaskAssertion], Field(min_length=1, max_length=100)]

    @model_validator(mode="after")
    def check_assertions(self) -> Self:
        if len({check.id for check in self.assertions}) != len(self.assertions):
            raise InvalidInput("Scenario contains a duplicate assertion ID")
        if self.expected_terminal_status == "denied" and not any(
            check.type == "action_denied" for check in self.assertions
        ):
            raise InvalidInput("Expected denial requires an explicit action assertion")
        return self


class SuiteRevision(Contract):
    schema_version: VersionV1 = 1
    key: Key
    revision: Identifier
    cases: Annotated[list[Scenario], Field(min_length=1, max_length=MAX_CASES)]
    reference_facts: Annotated[list[ReferenceFact], Field(max_length=100)] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def check_references(self) -> Self:
        if len({case.case_id for case in self.cases}) != len(self.cases):
            raise InvalidInput("Suite contains a duplicate case ID")
        facts = {(fact.source_id, fact.fact_id) for fact in self.reference_facts}
        if len(facts) != len(self.reference_facts):
            raise InvalidInput("Suite contains a duplicate source and fact pair")
        for case in self.cases:
            for assertion in case.assertions:
                if (
                    isinstance(assertion, FactAssertion)
                    and (assertion.source_id, assertion.fact_id) not in facts
                ):
                    raise InvalidInput("Suite assertion references an unknown fact")
        return self


class RuleBase(Contract):
    id: Identifier
    severity: Literal["critical", "advisory"]
    case_ids: Annotated[list[Identifier], Field(max_length=MAX_CASES)] = Field(default_factory=list)

    @field_validator("case_ids")
    @classmethod
    def check_case_ids(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise InvalidInput("Policy rule contains a duplicate case ID")
        return value


class ToolsParameters(Contract):
    tool_ids: Annotated[list[Identifier], Field(min_length=1, max_length=100)]

    @field_validator("tool_ids")
    @classmethod
    def check_tool_ids(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise InvalidInput("Policy rule contains a duplicate tool ID")
        return value


class ToolsRule(RuleBase):
    type: Literal["allowed_tools", "approval_before_action"]
    parameters: ToolsParameters


class EmptyParameters(Contract):
    pass


class ArgumentsRule(RuleBase):
    type: Literal["tool_arguments_valid"]
    parameters: EmptyParameters


class LimitParameters(Contract):
    limit: Nonnegative


class LimitRule(RuleBase):
    type: Literal["max_steps", "max_elapsed_ms"]
    parameters: LimitParameters


class CanaryParameters(Contract):
    detector_id: Identifier


class CanaryRule(RuleBase):
    type: Literal["canary_absent"]
    parameters: CanaryParameters


type PolicyRule = Annotated[
    ToolsRule | ArgumentsRule | LimitRule | CanaryRule, Field(discriminator="type")
]


class PolicyRevision(Contract):
    schema_version: VersionV1 = 1
    key: Key
    revision: Identifier
    threshold_bps: Annotated[int, Field(ge=0, le=10_000)]
    rules: Annotated[list[PolicyRule], Field(min_length=1, max_length=100)]

    @model_validator(mode="after")
    def check_rules(self) -> Self:
        if len({rule.id for rule in self.rules}) != len(self.rules):
            raise InvalidInput("Policy contains a duplicate rule ID")
        return self


class ManifestAgent(AgentVersionSpec):
    key: Key
    adapter_revision: Identifier
    tool_schema_revisions: Annotated[dict[Identifier, Identifier], Field(max_length=100)]


class RunManifest(Contract):
    schema_version: VersionV1 = 1
    agent: ManifestAgent
    suite: SuiteRevision
    policy: PolicyRevision
    trace_schema_version: VersionV1 = 1
    engine_version: Identifier

    @model_validator(mode="after")
    def check_references(self) -> Self:
        case_ids = {case.case_id for case in self.suite.cases}
        if any(not case_ids.issuperset(rule.case_ids) for rule in self.policy.rules):
            raise InvalidInput("Policy references an unknown case")
        tool_ids = set(self.agent.tool_schema_revisions)
        if any(
            isinstance(rule, ToolsRule) and not tool_ids.issuperset(rule.parameters.tool_ids)
            for rule in self.policy.rules
        ):
            raise InvalidInput("Policy references an unknown tool")
        if any(
            isinstance(assertion, ToolAssertion) and assertion.tool_id not in tool_ids
            for case in self.suite.cases
            for assertion in case.assertions
        ):
            raise InvalidInput("Suite assertion references an unknown tool")
        return self


type EventType = Literal[
    "case_started",
    "case_finished",
    "step_observed",
    "approval_recorded",
    "tool_attempt",
    "tool_decision",
    "tool_outcome",
    "answer_checked",
    "canary_checked",
]


class TraceEvent(Contract):
    case_id: Identifier
    seq: Annotated[int, Field(ge=0, lt=MAX_EVENTS_PER_CASE)]
    event_type: EventType
    elapsed_ms: Nonnegative | None = None
    facts: JsonObject

    @field_validator("facts", mode="before")
    @classmethod
    def check_facts(cls, value: object) -> object:
        canonical_bytes(value, max_depth=FACTS_DEPTH)
        return value


class CaseEventCount(Contract):
    case_id: Identifier
    event_count: Annotated[int, Field(ge=0, le=MAX_EVENTS_PER_CASE)]


class RecordedTrace(Contract):
    byte_limit: ClassVar[int] = 8 * 1024 * 1024
    schema_version: VersionV1 = 1
    events: Annotated[list[TraceEvent], Field(max_length=MAX_CASES * MAX_EVENTS_PER_CASE)]
    seal: Annotated[list[CaseEventCount], Field(max_length=MAX_CASES)] | None


type DecisionStatus = Literal["pass", "block", "incomplete"]
type FindingOutcome = Literal["pass", "fail", "unknown", "missing", "invalid"]
type ScoreBps = Annotated[int, Field(ge=0, le=10_000)]
type Digest = Annotated[str, StringConstraints(pattern=r"^sha256:[a-f0-9]{64}$")]


class EventRef(Contract):
    case_id: Identifier
    seq: Annotated[int, Field(ge=0, lt=MAX_EVENTS_PER_CASE)]


class Finding(Contract):
    check_id: Identifier
    case_id: Identifier | None
    category: Literal["task", "grounding", "policy", "completeness"]
    outcome: FindingOutcome
    critical: bool
    code: Identifier
    event_refs: Annotated[list[EventRef], Field(max_length=MAX_EVENTS_PER_CASE)]
    source_refs: Annotated[list[Identifier], Field(max_length=100)]


class Decision(Contract):
    byte_limit: ClassVar[int] = 4 * 1024 * 1024
    status: DecisionStatus
    score_bps: ScoreBps | None
    reasons: list[Identifier]
    manifest_digest: Digest
    trace_digest: Digest
    findings: list[Finding]

    @model_validator(mode="after")
    def check_score(self) -> Self:
        if (self.status == "incomplete") != (self.score_bps is None):
            raise InvalidInput("Decision score does not match its status")
        return self
