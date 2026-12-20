"""Compact browser projections. Never return trace, request or configuration data."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from agentproof.domain.contracts import DecisionStatus, Identifier, Key, Nonnegative, ScoreBps
from agentproof.persistence.runs import RunRecord, RunState
from agentproof.sdk.models import WireModel


class Pin(WireModel):
    key: Key
    revision: Identifier


class DashboardRun(WireModel):
    id: UUID
    created_at: datetime
    finished_at: datetime | None
    state: RunState
    decision_status: DecisionStatus | None
    score_bps: ScoreBps | None
    agent: Pin
    suite: Pin
    policy: Pin


class DashboardPage(WireModel):
    items: list[DashboardRun]
    next_cursor: str | None
    total: Nonnegative
    verdicts: dict[Literal["pass", "block", "incomplete", "undecided"], Nonnegative] | None


def dashboard_run(record: RunRecord) -> DashboardRun:
    manifest = record.manifest
    return DashboardRun(
        id=record.id,
        created_at=record.created_at,
        finished_at=record.finished_at,
        state=record.state,
        decision_status=record.decision.status if record.decision else None,
        score_bps=record.decision.score_bps if record.decision else None,
        agent=Pin(key=manifest.agent.key, revision=manifest.agent.version),
        suite=Pin(key=manifest.suite.key, revision=manifest.suite.revision),
        policy=Pin(key=manifest.policy.key, revision=manifest.policy.revision),
    )
