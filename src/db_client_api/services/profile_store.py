import asyncio
import sqlite3
from datetime import datetime, UTC
from pathlib import Path

from db_client_api.schemas.profile import (
    ConnectionProfileCreateRequest,
    ConnectionProfileResponse,
    ConnectionProfileUpdateRequest,
)


class ProfileStoreError(Exception):
    """Base exception for profile storage errors."""


class ProfileNotFoundError(ProfileStoreError):
    """Raised when a profile ID does not exist."""


class ProfileStore:
    def __init__(self, database_path: Path) -> None:
        self._database_path = database_path

    @property
    def database_path(self) -> Path:
        return self._database_path

    async def initialize(self) -> None:
        await asyncio.to_thread(self._initialize_sync)

    async def list_profiles(self) -> list[ConnectionProfileResponse]:
        return await asyncio.to_thread(self._list_profiles_sync)

    async def create_profile(
        self,
        payload: ConnectionProfileCreateRequest,
    ) -> ConnectionProfileResponse:
        return await asyncio.to_thread(self._create_profile_sync, payload)

    async def update_profile(
        self,
        profile_id: int,
        payload: ConnectionProfileUpdateRequest,
    ) -> ConnectionProfileResponse:
        return await asyncio.to_thread(self._update_profile_sync, profile_id, payload)

    async def delete_profile(self, profile_id: int) -> None:
        await asyncio.to_thread(self._delete_profile_sync, profile_id)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize_sync(self) -> None:
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS connection_profiles (
                    profile_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_name TEXT NOT NULL,
                    db_type TEXT NOT NULL CHECK (db_type IN ('postgresql', 'oracle')),
                    host TEXT NOT NULL,
                    port INTEGER NOT NULL CHECK (port BETWEEN 1 AND 65535),
                    database_name TEXT NOT NULL,
                    username TEXT NOT NULL,
                    ssl INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_connection_profiles_profile_name
                ON connection_profiles(profile_name)
                """
            )
            connection.commit()

    def _list_profiles_sync(self) -> list[ConnectionProfileResponse]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    profile_id,
                    profile_name,
                    db_type,
                    host,
                    port,
                    database_name,
                    username,
                    ssl,
                    created_at,
                    updated_at
                FROM connection_profiles
                ORDER BY lower(profile_name), profile_id
                """
            ).fetchall()

        return [self._row_to_profile(row) for row in rows]

    def _create_profile_sync(
        self,
        payload: ConnectionProfileCreateRequest,
    ) -> ConnectionProfileResponse:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO connection_profiles (
                    profile_name,
                    db_type,
                    host,
                    port,
                    database_name,
                    username,
                    ssl,
                    created_at,
                    updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.profile_name,
                    payload.db_type,
                    payload.host,
                    payload.port,
                    payload.database_name,
                    payload.username,
                    int(payload.ssl),
                    now,
                    now,
                ),
            )
            connection.commit()
            profile_id = int(cursor.lastrowid)

        return self._get_profile_sync(profile_id)

    def _update_profile_sync(
        self,
        profile_id: int,
        payload: ConnectionProfileUpdateRequest,
    ) -> ConnectionProfileResponse:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE connection_profiles
                SET
                    profile_name = ?,
                    db_type = ?,
                    host = ?,
                    port = ?,
                    database_name = ?,
                    username = ?,
                    ssl = ?,
                    updated_at = ?
                WHERE profile_id = ?
                """,
                (
                    payload.profile_name,
                    payload.db_type,
                    payload.host,
                    payload.port,
                    payload.database_name,
                    payload.username,
                    int(payload.ssl),
                    datetime.now(UTC).isoformat(),
                    profile_id,
                ),
            )
            connection.commit()

        if cursor.rowcount == 0:
            raise ProfileNotFoundError(f"Unknown profile_id: {profile_id}")

        return self._get_profile_sync(profile_id)

    def _delete_profile_sync(self, profile_id: int) -> None:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM connection_profiles WHERE profile_id = ?",
                (profile_id,),
            )
            connection.commit()

        if cursor.rowcount == 0:
            raise ProfileNotFoundError(f"Unknown profile_id: {profile_id}")

    def _get_profile_sync(self, profile_id: int) -> ConnectionProfileResponse:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT
                    profile_id,
                    profile_name,
                    db_type,
                    host,
                    port,
                    database_name,
                    username,
                    ssl,
                    created_at,
                    updated_at
                FROM connection_profiles
                WHERE profile_id = ?
                """,
                (profile_id,),
            ).fetchone()

        if row is None:
            raise ProfileNotFoundError(f"Unknown profile_id: {profile_id}")

        return self._row_to_profile(row)

    def _row_to_profile(self, row: sqlite3.Row) -> ConnectionProfileResponse:
        return ConnectionProfileResponse(
            profile_id=row["profile_id"],
            profile_name=row["profile_name"],
            db_type=row["db_type"],
            host=row["host"],
            port=row["port"],
            database_name=row["database_name"],
            username=row["username"],
            ssl=bool(row["ssl"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
