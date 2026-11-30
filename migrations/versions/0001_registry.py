"""Create the immutable agent, suite and policy registry."""

import sqlalchemy as sa
from alembic import op

revision = "0001_registry"
down_revision = None
branch_labels = None
depends_on = None


def _create_revision_table(name: str) -> None:
    op.create_table(
        name,
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("revision", sa.String(64), nullable=False),
        sa.Column("snapshot_json", sa.Text(), nullable=False),
        sa.Column("digest", sa.String(71), nullable=False),
        sa.UniqueConstraint("key", "revision", name=f"uq_{name}"),
        sa.CheckConstraint("length(digest) = 71", name=f"ck_{name}_digest"),
    )


def upgrade() -> None:
    op.create_table(
        "agent",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("key", name="uq_agent_key"),
        sa.CheckConstraint("length(key) BETWEEN 1 AND 64", name="ck_agent_key_length"),
        sa.CheckConstraint("length(display_name) BETWEEN 1 AND 100", name="ck_agent_name_length"),
    )
    op.create_table(
        "agent_version",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "agent_id", sa.Uuid(), sa.ForeignKey("agent.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("adapter_id", sa.String(64), nullable=False),
        sa.Column("config_json", sa.Text(), nullable=False),
        sa.Column("digest", sa.String(71), nullable=False),
        sa.UniqueConstraint("agent_id", "version", name="uq_agent_version"),
        sa.CheckConstraint("length(version) BETWEEN 1 AND 64", name="ck_agent_version_length"),
        sa.CheckConstraint("length(digest) = 71", name="ck_agent_version_digest"),
    )
    _create_revision_table("suite_revision")
    _create_revision_table("policy_revision")
    op.create_table(
        "scenario",
        sa.Column(
            "suite_revision_id",
            sa.Uuid(),
            sa.ForeignKey("suite_revision.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("case_id", sa.String(64), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.UniqueConstraint("suite_revision_id", "position", name="uq_scenario_position"),
        sa.CheckConstraint("position BETWEEN 0 AND 19", name="ck_scenario_position_range"),
    )
    for name in ("agent_version", "suite_revision", "policy_revision", "scenario"):
        op.execute(
            f"CREATE TRIGGER immutable_{name} BEFORE UPDATE ON {name} "
            "BEGIN SELECT RAISE(ABORT, 'immutable registry revision'); END"
        )
    op.execute(
        "CREATE TRIGGER immutable_agent_key BEFORE UPDATE OF key ON agent "
        "WHEN NEW.key != OLD.key BEGIN SELECT RAISE(ABORT, 'immutable agent key'); END"
    )


def downgrade() -> None:
    # SQLite drops a table's triggers with the table.
    op.drop_table("scenario")
    op.drop_table("policy_revision")
    op.drop_table("suite_revision")
    op.drop_table("agent_version")
    op.drop_table("agent")
