import asyncio
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import asyncpg
import oracledb
from fastapi.encoders import jsonable_encoder

from db_client_api.core.security import sanitize_exception_message
from db_client_api.db.pool import PoolManager


class QueryExecutionError(Exception):
    """Raised when a SQL query cannot be executed."""


class QueryExecutionTimeoutError(QueryExecutionError):
    """Raised when a SQL query exceeds the configured timeout."""


@dataclass(slots=True)
class QueryResult:
    columns: list[str]
    rows: list[dict[str, Any]]


@dataclass(slots=True)
class ExplainPlanResult:
    plan_lines: list[str]


def _is_oracle_timeout(exc: oracledb.Error) -> bool:
    message = sanitize_exception_message(exc).upper()
    return any(code in message for code in ("DPI-1067", "DPI-1080", "ORA-01013"))


def _extract_oracle_columns(description: Any) -> list[str]:
    if not description:
        return []
    columns: list[str] = []
    for column in description:
        if hasattr(column, "name"):
            columns.append(column.name)
        else:
            columns.append(column[0])
    return columns


async def execute_select_query(
    pool_manager: PoolManager,
    connection_id: str,
    sql: str,
    timeout_seconds: float,
) -> QueryResult:
    stored_pool = pool_manager.get_pool_info(connection_id)
    if stored_pool.db_type == "oracle":
        return await _execute_oracle_select_query(stored_pool.pool, sql, timeout_seconds)
    return await _execute_postgresql_select_query(stored_pool.pool, sql, timeout_seconds)


async def explain_select_query(
    pool_manager: PoolManager,
    connection_id: str,
    sql: str,
    timeout_seconds: float,
) -> ExplainPlanResult:
    stored_pool = pool_manager.get_pool_info(connection_id)
    if stored_pool.db_type == "oracle":
        return await _explain_oracle_select_query(stored_pool.pool, sql, timeout_seconds)
    return await _explain_postgresql_select_query(stored_pool.pool, sql, timeout_seconds)


async def _execute_postgresql_select_query(
    pool: asyncpg.Pool,
    sql: str,
    timeout_seconds: float,
) -> QueryResult:
    try:
        async with pool.acquire() as connection:
            records = await connection.fetch(sql, timeout=timeout_seconds)
    except asyncio.TimeoutError as exc:
        raise QueryExecutionTimeoutError("The query timed out.") from exc
    except (asyncpg.PostgresError, OSError) as exc:
        raise QueryExecutionError(sanitize_exception_message(exc)) from exc

    columns = list(records[0].keys()) if records else []
    rows = jsonable_encoder([dict(record) for record in records])

    return QueryResult(columns=columns, rows=rows)


async def _explain_postgresql_select_query(
    pool: asyncpg.Pool,
    sql: str,
    timeout_seconds: float,
) -> ExplainPlanResult:
    try:
        async with pool.acquire() as connection:
            records = await connection.fetch(f"EXPLAIN {sql}", timeout=timeout_seconds)
    except asyncio.TimeoutError as exc:
        raise QueryExecutionTimeoutError("The explain plan request timed out.") from exc
    except (asyncpg.PostgresError, OSError) as exc:
        raise QueryExecutionError(sanitize_exception_message(exc)) from exc

    plan_lines = [str(next(iter(record.values()))) for record in records]
    return ExplainPlanResult(plan_lines=plan_lines)


async def _execute_oracle_select_query(
    pool: oracledb.AsyncConnectionPool,
    sql: str,
    timeout_seconds: float,
) -> QueryResult:
    try:
        async with pool.acquire() as connection:
            connection.call_timeout = int(timeout_seconds * 1000)
            async with connection.cursor() as cursor:
                await cursor.execute(sql)
                columns = _extract_oracle_columns(cursor.description)
                fetched_rows = await cursor.fetchall()
    except oracledb.Error as exc:
        if _is_oracle_timeout(exc):
            raise QueryExecutionTimeoutError("The query timed out.") from exc
        raise QueryExecutionError(sanitize_exception_message(exc)) from exc
    except OSError as exc:
        raise QueryExecutionError(sanitize_exception_message(exc)) from exc

    rows = jsonable_encoder(
        [dict(zip(columns, row, strict=False)) for row in fetched_rows]
    )

    return QueryResult(columns=columns, rows=rows)


async def _explain_oracle_select_query(
    pool: oracledb.AsyncConnectionPool,
    sql: str,
    timeout_seconds: float,
) -> ExplainPlanResult:
    statement_id = f"query_maker_{uuid4().hex}"

    try:
        async with pool.acquire() as connection:
            connection.call_timeout = int(timeout_seconds * 1000)
            async with connection.cursor() as cursor:
                await cursor.execute(
                    f"EXPLAIN PLAN SET STATEMENT_ID = '{statement_id}' FOR {sql}"
                )
            async with connection.cursor() as cursor:
                await cursor.execute(
                    "SELECT plan_table_output FROM TABLE(DBMS_XPLAN.DISPLAY(NULL, :statement_id, 'TYPICAL'))",
                    {"statement_id": statement_id},
                )
                rows = await cursor.fetchall()
    except oracledb.Error as exc:
        if _is_oracle_timeout(exc):
            raise QueryExecutionTimeoutError("The explain plan request timed out.") from exc
        raise QueryExecutionError(sanitize_exception_message(exc)) from exc
    except OSError as exc:
        if "ORA-01013" in sanitize_exception_message(exc).upper():
            raise QueryExecutionTimeoutError("The explain plan request timed out.") from exc
        raise QueryExecutionError(sanitize_exception_message(exc)) from exc

    return ExplainPlanResult(plan_lines=[str(row[0]) for row in rows])
