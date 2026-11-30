"""Alembic migration environment for the local registry."""

import os

from alembic import context

from agentproof.persistence.database import create_sqlite_engine
from agentproof.persistence.run_models import RunRow


def run_migrations() -> None:
    url = os.environ.get("AGENTPROOF_DATABASE_URL") or context.config.get_main_option(
        "sqlalchemy.url"
    )
    if url is None:
        raise RuntimeError("A SQLite migration URL is required")
    if context.is_offline_mode():
        context.configure(
            url=url,
            target_metadata=RunRow.metadata,
            render_as_batch=True,
            literal_binds=True,
            transactional_ddl=True,
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_sqlite_engine(url)
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=RunRow.metadata,
                render_as_batch=True,
                transactional_ddl=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
