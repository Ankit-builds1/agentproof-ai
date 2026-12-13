"""SQLite engine setup shared by the registry and Alembic."""

import sqlite3
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.pool import ConnectionPoolEntry

from agentproof.domain.errors import InvalidInput

SQLITE_SNAPSHOT_OPTION = "agentproof_sqlite_snapshot"


def create_sqlite_engine(database_url: str) -> Engine:
    try:
        url = make_url(database_url)
    except ArgumentError:
        raise InvalidInput("Expected a local SQLite database URL") from None
    if url.drivername not in {"sqlite", "sqlite+pysqlite"} or any(
        (url.query, url.username, url.password, url.host, url.port)
    ):
        raise InvalidInput("Expected a local SQLite database URL without credentials or options")
    if not url.database or url.database.startswith("file:"):
        raise InvalidInput("Expected a SQLite file path or :memory:")
    if url.database != ":memory:":
        database = Path(url.database).resolve()
        database.parent.mkdir(parents=True, exist_ok=True)
        url = url.set(database=str(database))

    engine = create_engine(
        url,
        connect_args={"autocommit": False},
        execution_options={SQLITE_SNAPSHOT_OPTION: True},
        hide_parameters=True,
    )

    @event.listens_for(engine, "connect")
    def configure_connection(connection: sqlite3.Connection, _record: ConnectionPoolEntry) -> None:
        autocommit = connection.autocommit
        connection.autocommit = True
        cursor = connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys = ON")
            cursor.execute("PRAGMA busy_timeout = 5000")
            cursor.execute("PRAGMA journal_mode = WAL")
        finally:
            cursor.close()
            connection.autocommit = autocommit

    return engine
