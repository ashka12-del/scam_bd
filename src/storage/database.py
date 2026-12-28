"""Small SQLite connection and explicit transaction boundary."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3

from src.storage.schema import SCHEMA, SCHEMA_VERSION


def open_database(path: str | Path) -> sqlite3.Connection:
    """Open a caller-chosen local file or :memory: and enforce foreign keys."""
    connection = sqlite3.connect(path, isolation_level=None)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            connection.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + f"\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;")
        elif version != SCHEMA_VERSION:
            raise ValueError("Unsupported evidence database schema version.")
    except BaseException:
        connection.close()
        raise
    return connection


@contextmanager
def write_transaction(connection: sqlite3.Connection):
    """Commit a complete write or roll it back on any failure."""
    if connection.in_transaction:
        raise ValueError("Open a separate transaction for this evidence operation.")
    if not connection.execute("PRAGMA foreign_keys").fetchone()[0]:
        raise ValueError("Open the evidence database with foreign keys enabled.")
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
