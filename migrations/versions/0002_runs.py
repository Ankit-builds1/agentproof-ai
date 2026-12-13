"""Add durable fixture reservations and replay-compatible trace storage."""

import sqlalchemy as sa
from alembic import op

revision = "0002_runs"
down_revision = "0001_registry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "eval_run",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("request_key", sa.Uuid(), nullable=False),
        sa.Column("request_digest", sa.String(71), nullable=False),
        sa.Column(
            "agent_version_id",
            sa.Uuid(),
            sa.ForeignKey("agent_version.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "suite_revision_id",
            sa.Uuid(),
            sa.ForeignKey("suite_revision.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "policy_revision_id",
            sa.Uuid(),
            sa.ForeignKey("policy_revision.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("manifest_json", sa.Text(), nullable=False),
        sa.Column("manifest_digest", sa.String(71), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("outcome", sa.String(20)),
        sa.Column("ownership_token", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("trace_digest", sa.String(71)),
        sa.Column("seal_json", sa.Text()),
        sa.UniqueConstraint("request_key", name="uq_eval_run_request_key"),
        sa.CheckConstraint(
            """
        (state = 'running' AND finished_at IS NULL AND outcome IS NULL AND trace_digest IS NULL)
        OR (state = 'abandoned' AND finished_at IS NOT NULL AND outcome IS NULL
            AND trace_digest IS NULL)
        OR (state = 'finalized' AND finished_at IS NOT NULL AND outcome IS NOT NULL
            AND trace_digest IS NOT NULL)
        OR (state = 'execution_error' AND finished_at IS NOT NULL AND outcome IS NOT NULL
            AND outcome != 'completed' AND trace_digest IS NULL)
        """,
            name="ck_eval_run_state",
        ),
        sa.CheckConstraint(
            """
        outcome IS NULL OR outcome IN (
          'completed','timed_out','cancelled','fixture_error','invalid_stream','limit_exceeded'
        )
        """,
            name="ck_eval_run_outcome",
        ),
        sa.CheckConstraint("length(manifest_json) <= 262144", name="ck_eval_manifest_size"),
    )
    op.create_index("ix_eval_run_created", "eval_run", ["created_at"])
    op.create_index("ix_eval_run_agent_created", "eval_run", ["agent_version_id", "created_at"])
    op.create_table(
        "run_slot",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("eval_run.id", ondelete="RESTRICT")),
        sa.Column("ownership_token", sa.Uuid()),
        sa.CheckConstraint("id = 1", name="ck_run_slot_singleton"),
        sa.CheckConstraint(
            """
        (run_id IS NULL AND ownership_token IS NULL)
        OR (run_id IS NOT NULL AND ownership_token IS NOT NULL)
        """,
            name="ck_run_slot_owner",
        ),
    )
    op.execute("INSERT INTO run_slot (id) VALUES (1)")
    op.create_table(
        "trace_event",
        sa.Column(
            "run_id", sa.Uuid(), sa.ForeignKey("eval_run.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("case_id", sa.String(64), primary_key=True),
        sa.Column("seq", sa.Integer(), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("event_json", sa.Text(), nullable=False),
        sa.UniqueConstraint("run_id", "position", name="uq_trace_event_position"),
        sa.CheckConstraint("seq BETWEEN 0 AND 999", name="ck_trace_event_seq"),
        sa.CheckConstraint("position BETWEEN 0 AND 19999", name="ck_trace_event_position"),
        sa.CheckConstraint("length(event_json) <= 65536", name="ck_trace_event_size"),
    )


def downgrade() -> None:
    op.drop_table("trace_event")
    op.drop_table("run_slot")
    op.drop_index("ix_eval_run_agent_created", table_name="eval_run")
    op.drop_index("ix_eval_run_created", table_name="eval_run")
    op.drop_table("eval_run")
