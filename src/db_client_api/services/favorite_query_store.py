import asyncio
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from db_client_api.schemas.favorite_query import (
    FavoriteQueryCreateRequest,
    FavoriteQueryResponse,
    FavoriteQueryUpdateRequest,
)


class FavoriteQueryStoreError(Exception):
    """Base exception for favorite query storage errors."""


class FavoriteQueryNotFoundError(FavoriteQueryStoreError):
    """Raised when a favorite query ID does not exist."""


class FavoriteQueryStore:
    def __init__(self, database_path: Path) -> None:
        self._database_path = database_path

    @property
    def database_path(self) -> Path:
        return self._database_path

    async def initialize(self) -> None:
        await asyncio.to_thread(self._initialize_sync)

    async def list_favorites(self) -> list[FavoriteQueryResponse]:
        return await asyncio.to_thread(self._list_favorites_sync)

    async def create_favorite(
        self,
        payload: FavoriteQueryCreateRequest,
    ) -> FavoriteQueryResponse:
        return await asyncio.to_thread(self._create_favorite_sync, payload)

    async def update_favorite(
        self,
        favorite_id: int,
        payload: FavoriteQueryUpdateRequest,
    ) -> FavoriteQueryResponse:
        return await asyncio.to_thread(self._update_favorite_sync, favorite_id, payload)

    async def delete_favorite(self, favorite_id: int) -> None:
        await asyncio.to_thread(self._delete_favorite_sync, favorite_id)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize_sync(self) -> None:
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS favorite_queries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id INTEGER NULL,
                    title TEXT NOT NULL,
                    sql_text TEXT NOT NULL,
                    db_type TEXT NOT NULL CHECK (db_type IN ('postgresql', 'oracle')),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_favorite_queries_updated_at
                ON favorite_queries(updated_at DESC, id DESC)
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_favorite_queries_profile_id
                ON favorite_queries(profile_id)
                """
            )
            connection.commit()

    def _list_favorites_sync(self) -> list[FavoriteQueryResponse]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    id,
                    profile_id,
                    title,
                    sql_text,
                    db_type,
                    created_at,
                    updated_at
                FROM favorite_queries
                ORDER BY updated_at DESC, id DESC
                """
            ).fetchall()

        return [self._row_to_favorite(row) for row in rows]

    def _create_favorite_sync(
        self,
        payload: FavoriteQueryCreateRequest,
    ) -> FavoriteQueryResponse:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO favorite_queries (
                    profile_id,
                    title,
                    sql_text,
                    db_type,
                    created_at,
                    updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.profile_id,
                    payload.title,
                    payload.sql_text,
                    payload.db_type,
                    now,
                    now,
                ),
            )
            connection.commit()
            favorite_id = int(cursor.lastrowid)

        return self._get_favorite_sync(favorite_id)

    def _update_favorite_sync(
        self,
        favorite_id: int,
        payload: FavoriteQueryUpdateRequest,
    ) -> FavoriteQueryResponse:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE favorite_queries
                SET
                    profile_id = ?,
                    title = ?,
                    sql_text = ?,
                    db_type = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    payload.profile_id,
                    payload.title,
                    payload.sql_text,
                    payload.db_type,
                    datetime.now(UTC).isoformat(),
                    favorite_id,
                ),
            )
            connection.commit()

        if cursor.rowcount == 0:
            raise FavoriteQueryNotFoundError(f"Unknown favorite_id: {favorite_id}")

        return self._get_favorite_sync(favorite_id)

    def _delete_favorite_sync(self, favorite_id: int) -> None:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM favorite_queries WHERE id = ?",
                (favorite_id,),
            )
            connection.commit()

        if cursor.rowcount == 0:
            raise FavoriteQueryNotFoundError(f"Unknown favorite_id: {favorite_id}")

    def _get_favorite_sync(self, favorite_id: int) -> FavoriteQueryResponse:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT
                    id,
                    profile_id,
                    title,
                    sql_text,
                    db_type,
                    created_at,
                    updated_at
                FROM favorite_queries
                WHERE id = ?
                """,
                (favorite_id,),
            ).fetchone()

        if row is None:
            raise FavoriteQueryNotFoundError(f"Unknown favorite_id: {favorite_id}")

        return self._row_to_favorite(row)

    def _row_to_favorite(self, row: sqlite3.Row) -> FavoriteQueryResponse:
        return FavoriteQueryResponse(
            id=row["id"],
            profile_id=row["profile_id"],
            title=row["title"],
            sql_text=row["sql_text"],
            db_type=row["db_type"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
