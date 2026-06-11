from dataclasses import dataclass
import re
from typing import Any

import asyncpg
import oracledb
from fastapi.encoders import jsonable_encoder

from db_client_api.core.security import sanitize_exception_message
from db_client_api.db.pool import PoolManager, StoredPoolInfo


class MetadataLookupError(Exception):
    """Raised when metadata cannot be read from the database."""


@dataclass(slots=True)
class ColumnInfo:
    name: str
    data_type: str
    nullable: bool


@dataclass(slots=True)
class TableInfo:
    schema_name: str
    table_name: str


@dataclass(slots=True)
class TablePreviewResult:
    columns: list[str]
    rows: list[dict[str, Any]]


@dataclass(slots=True)
class TableDetailColumnInfo:
    name: str
    data_type: str
    nullable: bool
    column_default: str | None
    comment: str | None


@dataclass(slots=True)
class PrimaryKeyInfo:
    name: str
    columns: list[str]


@dataclass(slots=True)
class ForeignKeyInfo:
    name: str
    columns: list[str]
    referenced_schema_name: str
    referenced_table_name: str
    referenced_columns: list[str]


@dataclass(slots=True)
class IndexInfo:
    name: str
    columns: list[str]
    unique: bool
    primary: bool


@dataclass(slots=True)
class TableDetailResult:
    table_comment: str | None
    columns: list[TableDetailColumnInfo]
    primary_keys: list[PrimaryKeyInfo]
    foreign_keys: list[ForeignKeyInfo]
    indexes: list[IndexInfo]


@dataclass(slots=True)
class TableRelationInfo:
    schema_name: str
    table_name: str
    constraint_name: str
    foreign_key_columns: list[str]
    referenced_columns: list[str]


@dataclass(slots=True)
class TableRelationsResult:
    referenced_tables: list[TableRelationInfo]
    referencing_tables: list[TableRelationInfo]


IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_$#]*$")


def validate_identifier(identifier: str, field_name: str) -> str:
    normalized = identifier.strip()
    if not normalized:
        raise MetadataLookupError(f"{field_name} must not be empty.")
    if not IDENTIFIER_PATTERN.fullmatch(normalized):
        raise MetadataLookupError(
            f"Invalid {field_name}. Use a simple SQL identifier with letters, numbers, underscores, dollar signs, or hash signs."
        )
    return normalized


def _quote_identifier(identifier: str) -> str:
    return f'"{identifier}"'


def _qualified_table_name(schema_name: str, table_name: str) -> str:
    safe_schema = validate_identifier(schema_name, "schema_name")
    safe_table = validate_identifier(table_name, "table_name")
    return f"{_quote_identifier(safe_schema)}.{_quote_identifier(safe_table)}"


def _normalize_optional_text(value: Any) -> str | None:
    if value is None:
        return None

    normalized = str(value).strip()
    return normalized or None


async def list_tables(pool_manager: PoolManager, connection_id: str) -> list[TableInfo]:
    stored_pool = pool_manager.get_pool_info(connection_id)
    if stored_pool.db_type == "oracle":
        return await _list_oracle_tables(stored_pool.pool)
    return await _list_postgresql_tables(stored_pool.pool)


async def list_columns(
    pool_manager: PoolManager,
    connection_id: str,
    table_name: str,
) -> list[ColumnInfo]:
    stored_pool = pool_manager.get_pool_info(connection_id)
    if stored_pool.db_type == "oracle":
        return await _list_oracle_columns(stored_pool.pool, table_name)
    return await _list_postgresql_columns(stored_pool.pool, table_name)


async def preview_table(
    stored_pool: StoredPoolInfo,
    schema_name: str,
    table_name: str,
    page: int,
    page_size: int,
) -> TablePreviewResult:
    if stored_pool.db_type == "oracle":
        return await _preview_oracle_table(
            stored_pool.pool,
            schema_name=schema_name,
            table_name=table_name,
            page=page,
            page_size=page_size,
        )
    return await _preview_postgresql_table(
        stored_pool.pool,
        schema_name=schema_name,
        table_name=table_name,
        page=page,
        page_size=page_size,
    )


async def get_table_detail(
    stored_pool: StoredPoolInfo,
    schema_name: str,
    table_name: str,
) -> TableDetailResult:
    validate_identifier(schema_name, "schema_name")
    validate_identifier(table_name, "table_name")

    if stored_pool.db_type == "oracle":
        return await _get_oracle_table_detail(
            stored_pool.pool,
            schema_name=schema_name,
            table_name=table_name,
        )

    return await _get_postgresql_table_detail(
        stored_pool.pool,
        schema_name=schema_name,
        table_name=table_name,
    )


async def get_table_relations(
    stored_pool: StoredPoolInfo,
    schema_name: str,
    table_name: str,
) -> TableRelationsResult:
    validate_identifier(schema_name, "schema_name")
    validate_identifier(table_name, "table_name")

    if stored_pool.db_type == "oracle":
        return await _get_oracle_table_relations(
            stored_pool.pool,
            schema_name=schema_name,
            table_name=table_name,
        )

    return await _get_postgresql_table_relations(
        stored_pool.pool,
        schema_name=schema_name,
        table_name=table_name,
    )


async def _list_postgresql_tables(pool: asyncpg.Pool) -> list[TableInfo]:
    sql = """
        SELECT current_schema() AS schema_name, table_name
        FROM information_schema.tables
        WHERE table_schema = current_schema()
          AND table_type = 'BASE TABLE'
        ORDER BY table_name
    """
    try:
        async with pool.acquire() as connection:
            rows = await connection.fetch(sql)
    except (asyncpg.PostgresError, OSError) as exc:
            raise MetadataLookupError(sanitize_exception_message(exc)) from exc
    return [
        TableInfo(schema_name=row["schema_name"], table_name=row["table_name"])
        for row in rows
    ]


async def _list_postgresql_columns(pool: asyncpg.Pool, table_name: str) -> list[ColumnInfo]:
    sql = """
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = $1
        ORDER BY ordinal_position
    """
    try:
        async with pool.acquire() as connection:
            rows = await connection.fetch(sql, table_name)
    except (asyncpg.PostgresError, OSError) as exc:
            raise MetadataLookupError(sanitize_exception_message(exc)) from exc

    return [
        ColumnInfo(
            name=row["column_name"],
            data_type=row["data_type"],
            nullable=row["is_nullable"] == "YES",
        )
        for row in rows
    ]


async def _list_oracle_tables(pool: oracledb.AsyncConnectionPool) -> list[TableInfo]:
    sql = """
        SELECT SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') AS schema_name, table_name
        FROM user_tables
        ORDER BY table_name
    """
    try:
        async with pool.acquire() as connection:
            async with connection.cursor() as cursor:
                await cursor.execute(sql)
                rows = await cursor.fetchall()
    except (oracledb.Error, OSError) as exc:
            raise MetadataLookupError(sanitize_exception_message(exc)) from exc
    return [TableInfo(schema_name=row[0], table_name=row[1]) for row in rows]


async def _list_oracle_columns(
    pool: oracledb.AsyncConnectionPool,
    table_name: str,
) -> list[ColumnInfo]:
    sql = """
        SELECT column_name, data_type, nullable
        FROM user_tab_columns
        WHERE table_name = :table_name
        ORDER BY column_id
    """
    try:
        async with pool.acquire() as connection:
            async with connection.cursor() as cursor:
                await cursor.execute(sql, {"table_name": table_name.upper()})
                rows = await cursor.fetchall()
    except (oracledb.Error, OSError) as exc:
            raise MetadataLookupError(sanitize_exception_message(exc)) from exc

    return [
        ColumnInfo(name=row[0], data_type=row[1], nullable=row[2] == "Y")
        for row in rows
    ]


async def _preview_postgresql_table(
    pool: asyncpg.Pool,
    schema_name: str,
    table_name: str,
    page: int,
    page_size: int,
) -> TablePreviewResult:
    offset = (page - 1) * page_size
    qualified_table_name = _qualified_table_name(schema_name, table_name)
    sql = f"SELECT * FROM {qualified_table_name} LIMIT $1 OFFSET $2"

    try:
        async with pool.acquire() as connection:
            records = await connection.fetch(sql, page_size, offset)
    except (asyncpg.PostgresError, OSError) as exc:
            raise MetadataLookupError(sanitize_exception_message(exc)) from exc

    columns = list(records[0].keys()) if records else []
    rows = jsonable_encoder([dict(record) for record in records])
    return TablePreviewResult(columns=columns, rows=rows)


async def _preview_oracle_table(
    pool: oracledb.AsyncConnectionPool,
    schema_name: str,
    table_name: str,
    page: int,
    page_size: int,
) -> TablePreviewResult:
    offset = (page - 1) * page_size
    qualified_table_name = _qualified_table_name(schema_name, table_name)
    sql = f"""
        SELECT *
        FROM {qualified_table_name}
        OFFSET :offset ROWS FETCH NEXT :page_size ROWS ONLY
    """

    try:
        async with pool.acquire() as connection:
            async with connection.cursor() as cursor:
                await cursor.execute(sql, {"offset": offset, "page_size": page_size})
                columns = [column.name for column in cursor.description] if cursor.description else []
                fetched_rows = await cursor.fetchall()
    except (oracledb.Error, OSError) as exc:
            raise MetadataLookupError(sanitize_exception_message(exc)) from exc

    rows = jsonable_encoder(
        [dict(zip(columns, row, strict=False)) for row in fetched_rows]
    )
    return TablePreviewResult(columns=columns, rows=rows)


def _group_primary_keys(rows: list[Any]) -> list[PrimaryKeyInfo]:
    grouped: dict[str, list[str]] = {}
    for row in rows:
        grouped.setdefault(row["constraint_name"], []).append(row["column_name"])

    return [
        PrimaryKeyInfo(name=constraint_name, columns=columns)
        for constraint_name, columns in grouped.items()
    ]


def _group_foreign_keys(rows: list[Any]) -> list[ForeignKeyInfo]:
    grouped: dict[str, ForeignKeyInfo] = {}
    for row in rows:
        item = grouped.get(row["constraint_name"])
        if item is None:
            item = ForeignKeyInfo(
                name=row["constraint_name"],
                columns=[],
                referenced_schema_name=row["referenced_schema_name"],
                referenced_table_name=row["referenced_table_name"],
                referenced_columns=[],
            )
            grouped[row["constraint_name"]] = item

        item.columns.append(row["column_name"])
        item.referenced_columns.append(row["referenced_column_name"])

    return list(grouped.values())


def _group_indexes(rows: list[Any]) -> list[IndexInfo]:
    grouped: dict[str, IndexInfo] = {}
    for row in rows:
        item = grouped.get(row["index_name"])
        if item is None:
            item = IndexInfo(
                name=row["index_name"],
                columns=[],
                unique=bool(row["is_unique"]),
                primary=bool(row["is_primary"]),
            )
            grouped[row["index_name"]] = item

        if row["column_name"] is not None:
            item.columns.append(row["column_name"])

    return list(grouped.values())


def _group_relations(rows: list[Any]) -> list[TableRelationInfo]:
    grouped: dict[tuple[str, str, str], TableRelationInfo] = {}
    for row in rows:
        key = (row["related_schema_name"], row["related_table_name"], row["constraint_name"])
        item = grouped.get(key)
        if item is None:
            item = TableRelationInfo(
                schema_name=row["related_schema_name"],
                table_name=row["related_table_name"],
                constraint_name=row["constraint_name"],
                foreign_key_columns=[],
                referenced_columns=[],
            )
            grouped[key] = item

        item.foreign_key_columns.append(row["foreign_key_column"])
        item.referenced_columns.append(row["referenced_column"])

    return list(grouped.values())


async def _get_postgresql_table_detail(
    pool: asyncpg.Pool,
    schema_name: str,
    table_name: str,
) -> TableDetailResult:
    columns_sql = """
        SELECT
            c.column_name,
            c.data_type,
            c.is_nullable,
            c.column_default,
            d.description AS comment
        FROM information_schema.columns AS c
        JOIN pg_catalog.pg_class AS cls
          ON cls.relname = c.table_name
        JOIN pg_catalog.pg_namespace AS ns
          ON ns.oid = cls.relnamespace
         AND ns.nspname = c.table_schema
        JOIN pg_catalog.pg_attribute AS attr
          ON attr.attrelid = cls.oid
         AND attr.attname = c.column_name
        LEFT JOIN pg_catalog.pg_description AS d
          ON d.objoid = cls.oid
         AND d.objsubid = attr.attnum
        WHERE c.table_schema = $1
          AND c.table_name = $2
        ORDER BY c.ordinal_position
    """
    table_comment_sql = """
        SELECT d.description AS table_comment
        FROM pg_catalog.pg_class AS cls
        JOIN pg_catalog.pg_namespace AS ns
          ON ns.oid = cls.relnamespace
        LEFT JOIN pg_catalog.pg_description AS d
          ON d.objoid = cls.oid
         AND d.objsubid = 0
        WHERE ns.nspname = $1
          AND cls.relname = $2
    """
    primary_keys_sql = """
        SELECT
            tc.constraint_name,
            kcu.column_name
        FROM information_schema.table_constraints AS tc
        JOIN information_schema.key_column_usage AS kcu
          ON tc.constraint_name = kcu.constraint_name
         AND tc.table_schema = kcu.table_schema
         AND tc.table_name = kcu.table_name
        WHERE tc.table_schema = $1
          AND tc.table_name = $2
          AND tc.constraint_type = 'PRIMARY KEY'
        ORDER BY tc.constraint_name, kcu.ordinal_position
    """
    foreign_keys_sql = """
        SELECT
            tc.constraint_name,
            kcu.column_name,
            ccu.table_schema AS referenced_schema_name,
            ccu.table_name AS referenced_table_name,
            ccu.column_name AS referenced_column_name
        FROM information_schema.table_constraints AS tc
        JOIN information_schema.key_column_usage AS kcu
          ON tc.constraint_name = kcu.constraint_name
         AND tc.table_schema = kcu.table_schema
         AND tc.table_name = kcu.table_name
        JOIN information_schema.referential_constraints AS rc
          ON tc.constraint_name = rc.constraint_name
         AND tc.table_schema = rc.constraint_schema
        JOIN information_schema.key_column_usage AS ccu
          ON rc.unique_constraint_name = ccu.constraint_name
         AND rc.unique_constraint_schema = ccu.constraint_schema
         AND ccu.ordinal_position = kcu.position_in_unique_constraint
        WHERE tc.table_schema = $1
          AND tc.table_name = $2
          AND tc.constraint_type = 'FOREIGN KEY'
        ORDER BY tc.constraint_name, kcu.ordinal_position
    """
    indexes_sql = """
        SELECT
            idx.index_name,
            idx.is_unique,
            idx.is_primary,
            idx.column_name
        FROM (
            SELECT
                cls_index.relname AS index_name,
                ind.indisunique AS is_unique,
                ind.indisprimary AS is_primary,
                attr.attname AS column_name,
                ord.ordinality AS column_position
            FROM pg_catalog.pg_class AS cls_table
            JOIN pg_catalog.pg_namespace AS ns
              ON ns.oid = cls_table.relnamespace
            JOIN pg_catalog.pg_index AS ind
              ON ind.indrelid = cls_table.oid
            JOIN pg_catalog.pg_class AS cls_index
              ON cls_index.oid = ind.indexrelid
            LEFT JOIN LATERAL unnest(ind.indkey) WITH ORDINALITY AS ord(attnum, ordinality)
              ON TRUE
            LEFT JOIN pg_catalog.pg_attribute AS attr
              ON attr.attrelid = cls_table.oid
             AND attr.attnum = ord.attnum
            WHERE ns.nspname = $1
              AND cls_table.relname = $2
        ) AS idx
        ORDER BY idx.index_name, idx.column_position
    """

    try:
        async with pool.acquire() as connection:
            column_rows = await connection.fetch(columns_sql, schema_name, table_name)
            table_comment_row = await connection.fetch(table_comment_sql, schema_name, table_name)
            primary_key_rows = await connection.fetch(primary_keys_sql, schema_name, table_name)
            foreign_key_rows = await connection.fetch(foreign_keys_sql, schema_name, table_name)
            index_rows = await connection.fetch(indexes_sql, schema_name, table_name)
    except (asyncpg.PostgresError, OSError) as exc:
            raise MetadataLookupError(sanitize_exception_message(exc)) from exc

    return TableDetailResult(
        table_comment=table_comment_row[0]["table_comment"] if table_comment_row else None,
        columns=[
            TableDetailColumnInfo(
                name=row["column_name"],
                data_type=row["data_type"],
                nullable=row["is_nullable"] == "YES",
                column_default=_normalize_optional_text(row["column_default"]),
                comment=_normalize_optional_text(row["comment"]),
            )
            for row in column_rows
        ],
        primary_keys=_group_primary_keys(primary_key_rows),
        foreign_keys=_group_foreign_keys(foreign_key_rows),
        indexes=_group_indexes(index_rows),
    )


async def _get_postgresql_table_relations(
    pool: asyncpg.Pool,
    schema_name: str,
    table_name: str,
) -> TableRelationsResult:
    referenced_tables_sql = """
        SELECT
            tc.constraint_name,
            ccu.table_schema AS related_schema_name,
            ccu.table_name AS related_table_name,
            kcu.column_name AS foreign_key_column,
            ccu.column_name AS referenced_column
        FROM information_schema.table_constraints AS tc
        JOIN information_schema.key_column_usage AS kcu
          ON tc.constraint_name = kcu.constraint_name
         AND tc.table_schema = kcu.table_schema
         AND tc.table_name = kcu.table_name
        JOIN information_schema.referential_constraints AS rc
          ON tc.constraint_name = rc.constraint_name
         AND tc.table_schema = rc.constraint_schema
        JOIN information_schema.key_column_usage AS ccu
          ON rc.unique_constraint_name = ccu.constraint_name
         AND rc.unique_constraint_schema = ccu.constraint_schema
         AND ccu.ordinal_position = kcu.position_in_unique_constraint
        WHERE tc.table_schema = $1
          AND tc.table_name = $2
          AND tc.constraint_type = 'FOREIGN KEY'
        ORDER BY tc.constraint_name, kcu.ordinal_position
    """
    referencing_tables_sql = """
        SELECT
            tc.constraint_name,
            kcu.table_schema AS related_schema_name,
            kcu.table_name AS related_table_name,
            kcu.column_name AS foreign_key_column,
            ccu.column_name AS referenced_column
        FROM information_schema.table_constraints AS tc
        JOIN information_schema.key_column_usage AS kcu
          ON tc.constraint_name = kcu.constraint_name
         AND tc.table_schema = kcu.table_schema
         AND tc.table_name = kcu.table_name
        JOIN information_schema.referential_constraints AS rc
          ON tc.constraint_name = rc.constraint_name
         AND tc.table_schema = rc.constraint_schema
        JOIN information_schema.key_column_usage AS ccu
          ON rc.unique_constraint_name = ccu.constraint_name
         AND rc.unique_constraint_schema = ccu.constraint_schema
         AND ccu.ordinal_position = kcu.position_in_unique_constraint
        WHERE ccu.table_schema = $1
          AND ccu.table_name = $2
          AND tc.constraint_type = 'FOREIGN KEY'
        ORDER BY tc.constraint_name, kcu.ordinal_position
    """

    try:
        async with pool.acquire() as connection:
            referenced_rows = await connection.fetch(referenced_tables_sql, schema_name, table_name)
            referencing_rows = await connection.fetch(
                referencing_tables_sql,
                schema_name,
                table_name,
            )
    except (asyncpg.PostgresError, OSError) as exc:
            raise MetadataLookupError(sanitize_exception_message(exc)) from exc

    return TableRelationsResult(
        referenced_tables=_group_relations(referenced_rows),
        referencing_tables=_group_relations(referencing_rows),
    )


async def _get_oracle_table_detail(
    pool: oracledb.AsyncConnectionPool,
    schema_name: str,
    table_name: str,
) -> TableDetailResult:
    owner = schema_name.upper()
    table = table_name.upper()
    columns_sql = """
        SELECT
            c.column_name,
            c.data_type,
            c.nullable,
            c.data_default,
            comments.comments
        FROM all_tab_columns c
        LEFT JOIN all_col_comments comments
          ON comments.owner = c.owner
         AND comments.table_name = c.table_name
         AND comments.column_name = c.column_name
        WHERE c.owner = :schema_name
          AND c.table_name = :table_name
        ORDER BY c.column_id
    """
    table_comment_sql = """
        SELECT comments
        FROM all_tab_comments
        WHERE owner = :schema_name
          AND table_name = :table_name
    """
    primary_keys_sql = """
        SELECT
            cons.constraint_name,
            cols.column_name
        FROM all_constraints cons
        JOIN all_cons_columns cols
          ON cols.owner = cons.owner
         AND cols.constraint_name = cons.constraint_name
        WHERE cons.owner = :schema_name
          AND cons.table_name = :table_name
          AND cons.constraint_type = 'P'
        ORDER BY cons.constraint_name, cols.position
    """
    foreign_keys_sql = """
        SELECT
            cons.constraint_name,
            cols.column_name,
            ref.owner AS referenced_schema_name,
            ref.table_name AS referenced_table_name,
            ref_cols.column_name AS referenced_column_name
        FROM all_constraints cons
        JOIN all_cons_columns cols
          ON cols.owner = cons.owner
         AND cols.constraint_name = cons.constraint_name
        JOIN all_constraints ref
          ON ref.owner = cons.r_owner
         AND ref.constraint_name = cons.r_constraint_name
        JOIN all_cons_columns ref_cols
          ON ref_cols.owner = ref.owner
         AND ref_cols.constraint_name = ref.constraint_name
         AND ref_cols.position = cols.position
        WHERE cons.owner = :schema_name
          AND cons.table_name = :table_name
          AND cons.constraint_type = 'R'
        ORDER BY cons.constraint_name, cols.position
    """
    indexes_sql = """
        SELECT
            idx.index_name,
            CASE WHEN idx.uniqueness = 'UNIQUE' THEN 1 ELSE 0 END AS is_unique,
            CASE WHEN cons.constraint_name IS NOT NULL THEN 1 ELSE 0 END AS is_primary,
            cols.column_name
        FROM all_indexes idx
        JOIN all_ind_columns cols
          ON cols.index_owner = idx.owner
         AND cols.index_name = idx.index_name
         AND cols.table_owner = idx.table_owner
         AND cols.table_name = idx.table_name
        LEFT JOIN all_constraints cons
          ON cons.owner = idx.table_owner
         AND cons.table_name = idx.table_name
         AND cons.constraint_type = 'P'
         AND cons.index_name = idx.index_name
        WHERE idx.table_owner = :schema_name
          AND idx.table_name = :table_name
        ORDER BY idx.index_name, cols.column_position
    """

    parameters = {"schema_name": owner, "table_name": table}
    try:
        async with pool.acquire() as connection:
            async with connection.cursor() as cursor:
                await cursor.execute(columns_sql, parameters)
                column_rows = await cursor.fetchall()

                await cursor.execute(table_comment_sql, parameters)
                table_comment_rows = await cursor.fetchall()

                await cursor.execute(primary_keys_sql, parameters)
                primary_key_rows = await cursor.fetchall()

                await cursor.execute(foreign_keys_sql, parameters)
                foreign_key_rows = await cursor.fetchall()

                await cursor.execute(indexes_sql, parameters)
                index_rows = await cursor.fetchall()
    except (oracledb.Error, OSError) as exc:
            raise MetadataLookupError(sanitize_exception_message(exc)) from exc

    primary_key_dict_rows = [
        {"constraint_name": row[0], "column_name": row[1]} for row in primary_key_rows
    ]
    foreign_key_dict_rows = [
        {
            "constraint_name": row[0],
            "column_name": row[1],
            "referenced_schema_name": row[2],
            "referenced_table_name": row[3],
            "referenced_column_name": row[4],
        }
        for row in foreign_key_rows
    ]
    index_dict_rows = [
        {
            "index_name": row[0],
            "is_unique": bool(row[1]),
            "is_primary": bool(row[2]),
            "column_name": row[3],
        }
        for row in index_rows
    ]

    return TableDetailResult(
        table_comment=_normalize_optional_text(table_comment_rows[0][0]) if table_comment_rows else None,
        columns=[
            TableDetailColumnInfo(
                name=row[0],
                data_type=row[1],
                nullable=row[2] == "Y",
                column_default=_normalize_optional_text(row[3]),
                comment=_normalize_optional_text(row[4]),
            )
            for row in column_rows
        ],
        primary_keys=_group_primary_keys(primary_key_dict_rows),
        foreign_keys=_group_foreign_keys(foreign_key_dict_rows),
        indexes=_group_indexes(index_dict_rows),
    )


async def _get_oracle_table_relations(
    pool: oracledb.AsyncConnectionPool,
    schema_name: str,
    table_name: str,
) -> TableRelationsResult:
    owner = schema_name.upper()
    table = table_name.upper()
    referenced_tables_sql = """
        SELECT
            cons.constraint_name,
            ref.owner AS related_schema_name,
            ref.table_name AS related_table_name,
            cols.column_name AS foreign_key_column,
            ref_cols.column_name AS referenced_column
        FROM all_constraints cons
        JOIN all_cons_columns cols
          ON cols.owner = cons.owner
         AND cols.constraint_name = cons.constraint_name
        JOIN all_constraints ref
          ON ref.owner = cons.r_owner
         AND ref.constraint_name = cons.r_constraint_name
        JOIN all_cons_columns ref_cols
          ON ref_cols.owner = ref.owner
         AND ref_cols.constraint_name = ref.constraint_name
         AND ref_cols.position = cols.position
        WHERE cons.owner = :schema_name
          AND cons.table_name = :table_name
          AND cons.constraint_type = 'R'
        ORDER BY cons.constraint_name, cols.position
    """
    referencing_tables_sql = """
        SELECT
            cons.constraint_name,
            cons.owner AS related_schema_name,
            cons.table_name AS related_table_name,
            cols.column_name AS foreign_key_column,
            ref_cols.column_name AS referenced_column
        FROM all_constraints cons
        JOIN all_cons_columns cols
          ON cols.owner = cons.owner
         AND cols.constraint_name = cons.constraint_name
        JOIN all_constraints ref
          ON ref.owner = cons.r_owner
         AND ref.constraint_name = cons.r_constraint_name
        JOIN all_cons_columns ref_cols
          ON ref_cols.owner = ref.owner
         AND ref_cols.constraint_name = ref.constraint_name
         AND ref_cols.position = cols.position
        WHERE ref.owner = :schema_name
          AND ref.table_name = :table_name
          AND cons.constraint_type = 'R'
        ORDER BY cons.constraint_name, cols.position
    """

    parameters = {"schema_name": owner, "table_name": table}
    try:
        async with pool.acquire() as connection:
            async with connection.cursor() as cursor:
                await cursor.execute(referenced_tables_sql, parameters)
                referenced_rows = await cursor.fetchall()

                await cursor.execute(referencing_tables_sql, parameters)
                referencing_rows = await cursor.fetchall()
    except (oracledb.Error, OSError) as exc:
            raise MetadataLookupError(sanitize_exception_message(exc)) from exc

    referenced_dict_rows = [
        {
            "constraint_name": row[0],
            "related_schema_name": row[1],
            "related_table_name": row[2],
            "foreign_key_column": row[3],
            "referenced_column": row[4],
        }
        for row in referenced_rows
    ]
    referencing_dict_rows = [
        {
            "constraint_name": row[0],
            "related_schema_name": row[1],
            "related_table_name": row[2],
            "foreign_key_column": row[3],
            "referenced_column": row[4],
        }
        for row in referencing_rows
    ]

    return TableRelationsResult(
        referenced_tables=_group_relations(referenced_dict_rows),
        referencing_tables=_group_relations(referencing_dict_rows),
    )
