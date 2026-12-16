"""Persist canonical gate decisions with their finalized run."""

import sqlalchemy as sa
from alembic import op

revision = "0003_decisions"
down_revision = "0002_runs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "run_decision",
        sa.Column(
            "run_id", sa.Uuid(), sa.ForeignKey("eval_run.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("decision_digest", sa.String(71), nullable=False),
        sa.Column("decision_json", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "status IN ('pass','block','incomplete')", name="ck_run_decision_status"
        ),
        sa.CheckConstraint("length(decision_json) <= 4194304", name="ck_run_decision_size"),
    )


def downgrade() -> None:
    op.drop_table("run_decision")
