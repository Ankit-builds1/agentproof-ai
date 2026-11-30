"""Relational schema for the AP-01 registry."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class AgentRow(Base):
    __tablename__ = "agent"
    __table_args__ = (
        UniqueConstraint("key", name="uq_agent_key"),
        CheckConstraint("length(key) BETWEEN 1 AND 64", name="ck_agent_key_length"),
        CheckConstraint("length(display_name) BETWEEN 1 AND 100", name="ck_agent_name_length"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64))
    display_name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AgentVersionRow(Base):
    __tablename__ = "agent_version"
    __table_args__ = (
        UniqueConstraint("agent_id", "version", name="uq_agent_version"),
        CheckConstraint("length(version) BETWEEN 1 AND 64", name="ck_agent_version_length"),
        CheckConstraint("length(digest) = 71", name="ck_agent_version_digest"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    agent_id: Mapped[UUID] = mapped_column(ForeignKey("agent.id", ondelete="RESTRICT"))
    version: Mapped[str] = mapped_column(String(64))
    adapter_id: Mapped[str] = mapped_column(String(64))
    config_json: Mapped[str] = mapped_column(Text)
    digest: Mapped[str] = mapped_column(String(71))


class SuiteRevisionRow(Base):
    __tablename__ = "suite_revision"
    __table_args__ = (
        UniqueConstraint("key", "revision", name="uq_suite_revision"),
        CheckConstraint("length(digest) = 71", name="ck_suite_revision_digest"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64))
    revision: Mapped[str] = mapped_column(String(64))
    snapshot_json: Mapped[str] = mapped_column(Text)
    digest: Mapped[str] = mapped_column(String(71))
    scenarios: Mapped[list["ScenarioRow"]] = relationship(order_by="ScenarioRow.position")


class ScenarioRow(Base):
    __tablename__ = "scenario"
    __table_args__ = (
        UniqueConstraint("suite_revision_id", "position", name="uq_scenario_position"),
        CheckConstraint("position BETWEEN 0 AND 19", name="ck_scenario_position_range"),
    )

    suite_revision_id: Mapped[UUID] = mapped_column(
        ForeignKey("suite_revision.id", ondelete="RESTRICT"), primary_key=True
    )
    case_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    position: Mapped[int]


class PolicyRevisionRow(Base):
    __tablename__ = "policy_revision"
    __table_args__ = (
        UniqueConstraint("key", "revision", name="uq_policy_revision"),
        CheckConstraint("length(digest) = 71", name="ck_policy_revision_digest"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64))
    revision: Mapped[str] = mapped_column(String(64))
    snapshot_json: Mapped[str] = mapped_column(Text)
    digest: Mapped[str] = mapped_column(String(71))
