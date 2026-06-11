import asyncio
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from db_client_api.schemas.connection import DatabaseType
from db_client_api.schemas.query_history import QueryHistoryEntryResponse


class QueryHistoryStoreError(Exception):
    """Base exception for query history storage errors."""


class QueryHistoryNotFoundError(QueryHistoryStoreError):
    """Raised when a query history entry ID does not exist."""


@dataclass(slots=True)
class QueryHistoryWrite:
    profile_id: int | None
    db_type: DatabaseType
    sql_text: str
    executed_at: datetime
    execution_ms: int
    success: bool
    error_message: str | None
    row_count: int


class QueryHistoryStore:
    def __init__(self, database_path: Path) -> None:
        self._database_path = database_path

    @property
    def database_path(self) -> Path:
        return self._database_path

    async def initialize(self) -> None:
        await asyncio.to_thread(self._initialize_sync)

    async def record_history(
        self,
        entry: QueryHistoryWrite,
    ) -> QueryHistoryEntryResponse:
        return await asyncio.to_thread(self._record_history_sync, entry)

    async def list_history(self) -> list[QueryHistoryEntryResponse]:
        return await asyncio.to_thread(self._list_history_sync)

    async def get_history(self, history_id: int) -> QueryHistoryEntryResponse:
        return await asyncio.to_thread(self._get_history_sync, history_id)

    async def delete_history(self, history_id: int) -> None:
        await asyncio.to_thread(self._delete_history_sync, history_id)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize_sync(self) -> None:
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS query_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id INTEGER NULL,
                    db_type TEXT NOT NULL CHECK (db_type IN ('postgresql', 'oracle')),
                    sql_text TEXT NOT NULL,
                    executed_at TEXT NOT NULL,
                    execution_ms INTEGER NOT NULL CHECK (execution_ms >= 0),
                    success INTEGER NOT NULL,
                    error_message TEXT NULL,
                    row_count INTEGER NOT NULL CHECK (row_count >= 0)
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_query_history_executed_at
                ON query_history(executed_at DESC, id DESC)
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_query_history_profile_id
                ON query_history(profile_id)
                """
            )
            connection.commit()

    def _record_history_sync(
        self,
        entry: QueryHistoryWrite,
    ) -> QueryHistoryEntryResponse:
        executed_at = entry.executed_at.astimezone(UTC).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO query_history (
                    profile_id,
                    db_type,
                    sql_text,
                    executed_at,
                    execution_ms,
                    success,
                    error_message,
                    row_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.profile_id,
                    entry.db_type,
                    entry.sql_text,
                    executed_at,
                    entry.execution_ms,
                    int(entry.success),
                    entry.error_message,
                    entry.row_count,
                ),
            )
            connection.commit()
            history_id = int(cursor.lastrowid)

        return self._get_history_sync(history_id)

    def _list_history_sync(self) -> list[QueryHistoryEntryResponse]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    id,
                    profile_id,
                    db_type,
                    sql_text,
                    executed_at,
                    execution_ms,
                    success,
                    error_message,
                    row_count
                FROM query_history
                ORDER BY executed_at DESC, id DESC
                """
            ).fetchall()

        return [self._row_to_history(row) for row in rows]

    def _get_history_sync(self, history_id: int) -> QueryHistoryEntryResponse:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT
                    id,
                    profile_id,
                    db_type,
                    sql_text,
                    executed_at,
                    execution_ms,
                    success,
                    error_message,
                    row_count
                FROM query_history
                WHERE id = ?
                """,
                (history_id,),
            ).fetchone()

        if row is None:
            raise QueryHistoryNotFoundError(f"Unknown history_id: {history_id}")

        return self._row_to_history(row)

    def _delete_history_sync(self, history_id: int) -> None:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM query_history WHERE id = ?",
                (history_id,),
            )
            connection.commit()

        if cursor.rowcount == 0:
            raise QueryHistoryNotFoundError(f"Unknown history_id: {history_id}")

    def _row_to_history(self, row: sqlite3.Row) -> QueryHistoryEntryResponse:
        return QueryHistoryEntryResponse(
            id=row["id"],
            profile_id=row["profile_id"],
            db_type=row["db_type"],
            sql_text=row["sql_text"],
            executed_at=datetime.fromisoformat(row["executed_at"]),
            execution_ms=row["execution_ms"],
            success=bool(row["success"]),
            error_message=row["error_message"],
            row_count=row["row_count"],
        )
