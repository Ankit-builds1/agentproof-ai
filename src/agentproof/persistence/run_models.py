"""Persistent execution reservations and projected trace rows."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentproof.persistence.models import Base

RUN_STATE_CHECK = """
(state = 'running' AND finished_at IS NULL AND outcome IS NULL AND trace_digest IS NULL)
OR (state = 'abandoned' AND finished_at IS NOT NULL AND outcome IS NULL AND trace_digest IS NULL)
OR (state = 'finalized' AND finished_at IS NOT NULL AND outcome IS NOT NULL
    AND trace_digest IS NOT NULL)
OR (state = 'execution_error' AND finished_at IS NOT NULL AND outcome IS NOT NULL
    AND outcome != 'completed' AND trace_digest IS NULL)
"""
OUTCOME_CHECK = """
outcome IS NULL OR outcome IN (
  'completed','timed_out','cancelled','fixture_error','invalid_stream','limit_exceeded'
)
"""
SLOT_CHECK = """
(run_id IS NULL AND ownership_token IS NULL)
OR (run_id IS NOT NULL AND ownership_token IS NOT NULL)
"""


class RunRow(Base):
    __tablename__ = "eval_run"
    __table_args__ = (
        UniqueConstraint("request_key", name="uq_eval_run_request_key"),
        CheckConstraint(RUN_STATE_CHECK, name="ck_eval_run_state"),
        CheckConstraint(OUTCOME_CHECK, name="ck_eval_run_outcome"),
        CheckConstraint("length(manifest_json) <= 262144", name="ck_eval_manifest_size"),
        Index("ix_eval_run_created", "created_at"),
        Index("ix_eval_run_agent_created", "agent_version_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    request_key: Mapped[UUID]
    request_digest: Mapped[str] = mapped_column(String(71))
    agent_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("agent_version.id", ondelete="RESTRICT")
    )
    suite_revision_id: Mapped[UUID] = mapped_column(
        ForeignKey("suite_revision.id", ondelete="RESTRICT")
    )
    policy_revision_id: Mapped[UUID] = mapped_column(
        ForeignKey("policy_revision.id", ondelete="RESTRICT")
    )
    manifest_json: Mapped[str] = mapped_column(Text)
    manifest_digest: Mapped[str] = mapped_column(String(71))
    state: Mapped[str] = mapped_column(String(20))
    outcome: Mapped[str | None] = mapped_column(String(20))
    ownership_token: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    trace_digest: Mapped[str | None] = mapped_column(String(71))
    seal_json: Mapped[str | None] = mapped_column(Text)


class RunSlotRow(Base):
    __tablename__ = "run_slot"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_run_slot_singleton"),
        CheckConstraint(SLOT_CHECK, name="ck_run_slot_owner"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[UUID | None] = mapped_column(ForeignKey("eval_run.id", ondelete="RESTRICT"))
    ownership_token: Mapped[UUID | None]


class RunDecisionRow(Base):
    __tablename__ = "run_decision"
    __table_args__ = (
        CheckConstraint("status IN ('pass','block','incomplete')", name="ck_run_decision_status"),
        CheckConstraint("length(decision_json) <= 4194304", name="ck_run_decision_size"),
    )

    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("eval_run.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(12))
    decision_digest: Mapped[str] = mapped_column(String(71))
    decision_json: Mapped[str] = mapped_column(Text)


class TraceEventRow(Base):
    __tablename__ = "trace_event"
    __table_args__ = (
        UniqueConstraint("run_id", "position", name="uq_trace_event_position"),
        CheckConstraint("seq BETWEEN 0 AND 999", name="ck_trace_event_seq"),
        CheckConstraint("position BETWEEN 0 AND 19999", name="ck_trace_event_position"),
        CheckConstraint("length(event_json) <= 65536", name="ck_trace_event_size"),
    )

    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("eval_run.id", ondelete="CASCADE"), primary_key=True
    )
    case_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    seq: Mapped[int] = mapped_column(primary_key=True)
    position: Mapped[int]
    event_json: Mapped[str] = mapped_column(Text)
