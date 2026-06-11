import asyncio
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import asyncpg
import oracledb

from db_client_api.core.config import Settings
from db_client_api.core.security import sanitize_exception_message
from db_client_api.schemas.connection import DatabaseConnectionRequest, DatabaseType


class PoolManagerError(Exception):
    """Base exception for pool manager errors."""


class DatabaseConnectionError(PoolManagerError):
    """Raised when a PostgreSQL connection or pool cannot be created."""


class ConnectionNotFoundError(PoolManagerError):
    """Raised when a requested pool ID does not exist."""


@dataclass(slots=True)
class StoredPoolInfo:
    connection_id: str
    profile_id: int | None
    db_type: DatabaseType
    name: str
    host: str
    port: int
    database: str
    user: str
    pool: Any


def _oracle_kwargs(
    payload: DatabaseConnectionRequest,
    connect_timeout_seconds: float,
) -> dict[str, Any]:
    return {
        "user": payload.user,
        "password": payload.password.get_secret_value(),
        "host": payload.host,
        "port": payload.port,
        "service_name": payload.database,
        "tcp_connect_timeout": connect_timeout_seconds,
    }


class PoolManager:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pools: dict[str, StoredPoolInfo] = {}
        self._lock = asyncio.Lock()

    async def test_connection(self, payload: DatabaseConnectionRequest) -> None:
        if payload.db_type == "oracle":
            await self._test_oracle_connection(payload)
            return

        await self._test_postgresql_connection(payload)

    async def _test_postgresql_connection(self, payload: DatabaseConnectionRequest) -> None:
        connection: asyncpg.Connection | None = None
        try:
            connection = await asyncpg.connect(
                host=payload.host,
                port=payload.port,
                database=payload.database,
                user=payload.user,
                password=payload.password.get_secret_value(),
                ssl=payload.ssl,
                timeout=payload.connect_timeout_seconds
                or self._settings.postgres_connect_timeout_seconds,
                command_timeout=payload.command_timeout_seconds
                or self._settings.postgres_command_timeout_seconds,
            )
        except (asyncpg.PostgresError, OSError, asyncio.TimeoutError) as exc:
            raise DatabaseConnectionError(sanitize_exception_message(exc)) from exc
        finally:
            if connection is not None:
                await connection.close()

    async def _test_oracle_connection(self, payload: DatabaseConnectionRequest) -> None:
        connection: oracledb.AsyncConnection | None = None
        try:
            connection = await oracledb.connect_async(
                **_oracle_kwargs(
                    payload,
                    payload.connect_timeout_seconds or self._settings.oracle_connect_timeout_seconds,
                )
            )
            connection.call_timeout = int(
                (payload.command_timeout_seconds or self._settings.oracle_call_timeout_seconds) * 1000
            )
        except (oracledb.Error, OSError, asyncio.TimeoutError) as exc:
            raise DatabaseConnectionError(sanitize_exception_message(exc)) from exc
        finally:
            if connection is not None:
                await connection.close()

    async def create_pool(self, payload: DatabaseConnectionRequest) -> StoredPoolInfo:
        if payload.db_type == "oracle":
            pool = self._create_oracle_pool(payload)
        else:
            pool = await self._create_postgresql_pool(payload)

        stored_pool = StoredPoolInfo(
            connection_id=uuid4().hex,
            profile_id=payload.profile_id,
            db_type=payload.db_type,
            name=payload.name or f"{payload.user}@{payload.host}/{payload.database}",
            host=payload.host,
            port=payload.port,
            database=payload.database,
            user=payload.user,
            pool=pool,
        )

        async with self._lock:
            self._pools[stored_pool.connection_id] = stored_pool

        return stored_pool

    async def _create_postgresql_pool(self, payload: DatabaseConnectionRequest) -> asyncpg.Pool:
        try:
            return await asyncpg.create_pool(
                host=payload.host,
                port=payload.port,
                database=payload.database,
                user=payload.user,
                password=payload.password.get_secret_value(),
                ssl=payload.ssl,
                timeout=payload.connect_timeout_seconds
                or self._settings.postgres_connect_timeout_seconds,
                command_timeout=payload.command_timeout_seconds
                or self._settings.postgres_command_timeout_seconds,
                min_size=self._settings.pool_min_size,
                max_size=self._settings.pool_max_size,
            )
        except (asyncpg.PostgresError, OSError, asyncio.TimeoutError) as exc:
            raise DatabaseConnectionError(sanitize_exception_message(exc)) from exc

    def _create_oracle_pool(self, payload: DatabaseConnectionRequest) -> oracledb.AsyncConnectionPool:
        try:
            return oracledb.create_pool_async(
                min=self._settings.pool_min_size,
                max=self._settings.pool_max_size,
                increment=1,
                **_oracle_kwargs(
                    payload,
                    payload.connect_timeout_seconds or self._settings.oracle_connect_timeout_seconds,
                ),
            )
        except (oracledb.Error, OSError, asyncio.TimeoutError) as exc:
            raise DatabaseConnectionError(sanitize_exception_message(exc)) from exc

    def get_pool_info(self, connection_id: str) -> StoredPoolInfo:
        stored_pool = self._pools.get(connection_id)
        if stored_pool is None:
            raise ConnectionNotFoundError(f"Unknown connection_id: {connection_id}")
        return stored_pool

    def get_pool_info_by_profile(self, profile_id: int, db_type: DatabaseType) -> StoredPoolInfo:
        for stored_pool in reversed(list(self._pools.values())):
            if stored_pool.profile_id == profile_id and stored_pool.db_type == db_type:
                return stored_pool

        raise ConnectionNotFoundError(
            f"Unknown active connection for profile_id: {profile_id} and db_type: {db_type}"
        )

    def get_pool(self, connection_id: str) -> Any:
        return self.get_pool_info(connection_id).pool

    async def close_all(self) -> None:
        async with self._lock:
            pools = list(self._pools.values())
            self._pools.clear()

        for stored_pool in pools:
            await stored_pool.pool.close()
