import asyncio
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from db_client_api.core.config import get_settings
from db_client_api.db.pool import ConnectionNotFoundError, StoredPoolInfo
from db_client_api.main import create_app
from db_client_api.services.export_job_manager import ExportJobManager
from db_client_api.schemas.ai import (
    AnalyzePlanResponse,
    AnalyzeSQLErrorResponse,
    GenerateSQLResponse,
    RecommendIndexesResponse,
)


class DummyAcquireContext:
    def __init__(self, connection) -> None:
        self._connection = connection

    async def __aenter__(self):
        return self._connection

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False


class DummyAsyncIterator:
    def __init__(self, items) -> None:
        self._items = items
        self._index = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._index >= len(self._items):
            raise StopAsyncIteration
        item = self._items[self._index]
        self._index += 1
        return item


class DummyPostgresConnection:
    def __init__(self, rows: list[dict] | None = None) -> None:
        self.rows = rows or [{"id": 1, "name": "alice"}]
        self.executed_sql: str | None = None
        self.explained_sql: str | None = None
        self.preview_sql: str | None = None
        self.timeout_seconds: float | None = None
        self.parameters: tuple | None = None

    def transaction(self):
        return DummyAcquireContext(None)

    def cursor(self, sql: str, prefetch: int | None = None, timeout: float | None = None):
        self.timeout_seconds = timeout
        self.executed_sql = sql
        return DummyAsyncIterator(
            [
                {"id": 1, "name": "alice"},
                {"id": 2, "name": "bob"},
                {"id": 3, "name": "charlie"},
            ]
        )

    async def fetch(self, sql: str, *args, timeout: float | None = None) -> list[dict]:
        self.timeout_seconds = timeout
        self.parameters = args

        if sql.startswith("EXPLAIN "):
            self.explained_sql = sql
            return [
                {"QUERY PLAN": "Seq Scan on users  (cost=0.00..12.00 rows=100 width=40)"},
                {"QUERY PLAN": "  Filter: (id IS NOT NULL)"},
            ]

        if 'FROM "public"."customers"' in sql or 'FROM "public"."orders"' in sql:
            self.preview_sql = sql
            return [
                {"id": 1, "email": "alice@example.com"},
                {"id": 2, "email": "bob@example.com"},
            ]

        if "pg_catalog.pg_description" in sql and "information_schema.columns AS c" in sql:
            if args[1] == "orders":
                return [
                    {
                        "column_name": "id",
                        "data_type": "uuid",
                        "is_nullable": "NO",
                        "column_default": "gen_random_uuid()",
                        "comment": "Order identifier",
                    },
                    {
                        "column_name": "customer_id",
                        "data_type": "uuid",
                        "is_nullable": "NO",
                        "column_default": None,
                        "comment": "Owning customer",
                    },
                    {
                        "column_name": "total_amount",
                        "data_type": "numeric",
                        "is_nullable": "YES",
                        "column_default": "0",
                        "comment": "Total amount",
                    },
                ]
            return [
                {
                    "column_name": "id",
                    "data_type": "uuid",
                    "is_nullable": "NO",
                    "column_default": "gen_random_uuid()",
                    "comment": "Customer identifier",
                },
                {
                    "column_name": "email",
                    "data_type": "text",
                    "is_nullable": "YES",
                    "column_default": None,
                    "comment": "Customer email",
                },
            ]

        if "SELECT d.description AS table_comment" in sql:
            return [{"table_comment": "Orders placed by customers"}] if args[1] == "orders" else [{"table_comment": "Customer accounts"}]

        if "constraint_type = 'PRIMARY KEY'" in sql:
            if args[1] == "orders":
                return [{"constraint_name": "orders_pkey", "column_name": "id"}]
            return [{"constraint_name": "customers_pkey", "column_name": "id"}]

        if "ccu.table_schema AS related_schema_name" in sql:
            if args[1] == "orders":
                return [
                    {
                        "constraint_name": "orders_customer_id_fkey",
                        "related_schema_name": "public",
                        "related_table_name": "customers",
                        "foreign_key_column": "customer_id",
                        "referenced_column": "id",
                    }
                ]
            return []

        if "kcu.table_schema AS related_schema_name" in sql:
            if args[1] == "customers":
                return [
                    {
                        "constraint_name": "orders_customer_id_fkey",
                        "related_schema_name": "public",
                        "related_table_name": "orders",
                        "foreign_key_column": "customer_id",
                        "referenced_column": "id",
                    }
                ]
            return []

        if "constraint_type = 'FOREIGN KEY'" in sql:
            if args[1] == "orders":
                return [
                    {
                        "constraint_name": "orders_customer_id_fkey",
                        "column_name": "customer_id",
                        "referenced_schema_name": "public",
                        "referenced_table_name": "customers",
                        "referenced_column_name": "id",
                    }
                ]
            return []

        if "ind.indisunique AS is_unique" in sql:
            if args[1] == "orders":
                return [
                    {
                        "index_name": "orders_customer_id_idx",
                        "is_unique": False,
                        "is_primary": False,
                        "column_name": "customer_id",
                    },
                    {
                        "index_name": "orders_pkey",
                        "is_unique": True,
                        "is_primary": True,
                        "column_name": "id",
                    },
                ]
            return [
                {
                    "index_name": "customers_email_idx",
                    "is_unique": True,
                    "is_primary": False,
                    "column_name": "email",
                },
                {
                    "index_name": "customers_pkey",
                    "is_unique": True,
                    "is_primary": True,
                    "column_name": "id",
                },
            ]

        self.executed_sql = sql

        if "force_timeout" in sql.lower():
            raise asyncio.TimeoutError
        if "force_error" in sql.lower():
            raise OSError("database is unavailable")
        if "information_schema.tables" in sql:
            return [
                {"schema_name": "public", "table_name": "customers"},
                {"schema_name": "public", "table_name": "orders"},
            ]
        if "information_schema.columns" in sql:
            return [
                {"column_name": "id", "data_type": "uuid", "is_nullable": "NO"},
                {"column_name": "email", "data_type": "text", "is_nullable": "YES"},
            ]
        return self.rows


class DummyPostgresPool:
    def __init__(self, connection: DummyPostgresConnection) -> None:
        self._connection = connection

    def acquire(self) -> DummyAcquireContext:
        return DummyAcquireContext(self._connection)

    async def close(self) -> None:
        return None


class DummyOracleDescription:
    def __init__(self, name: str) -> None:
        self.name = name


class DummyOracleCursor:
    def __init__(self, connection) -> None:
        self._connection = connection
        self.description: list[DummyOracleDescription] | None = None
        self._rows: list[tuple] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False

    async def execute(self, sql: str, parameters=None) -> None:
        self._connection.parameters = parameters

        if "FORCE_TIMEOUT" in sql.upper():
            raise OSError("ORA-01013: user requested cancel of current operation")
        if "FORCE_ERROR" in sql.upper():
            raise OSError("oracle database is unavailable")
        if sql.upper().startswith("EXPLAIN PLAN"):
            self._connection.explained_sql = sql
            self.description = None
            self._rows = []
            return
        if "DBMS_XPLAN.DISPLAY" in sql.upper():
            self.description = [DummyOracleDescription("PLAN_TABLE_OUTPUT")]
            self._rows = [
                ("Plan hash value: 123456789",),
                ("TABLE ACCESS FULL USERS",),
            ]
            return

        if "FROM ALL_TAB_COLUMNS" in sql.upper():
            if parameters["table_name"] == "ORDERS":
                self.description = None
                self._rows = [
                    ("ORDER_ID", "NUMBER", "N", None, "Order identifier"),
                    ("CUSTOMER_ID", "NUMBER", "N", None, "Owning customer"),
                    ("TOTAL_AMOUNT", "NUMBER", "Y", "0", "Total amount"),
                ]
                return
            self.description = None
            self._rows = [
                ("CUSTOMER_ID", "NUMBER", "N", None, "Customer identifier"),
                ("EMAIL", "VARCHAR2", "Y", None, "Customer email"),
            ]
            return

        if "FROM ALL_TAB_COMMENTS" in sql.upper():
            self.description = None
            self._rows = [("Orders placed by customers",)] if parameters["table_name"] == "ORDERS" else [("Customer accounts",)]
            return

        if "FROM ALL_INDEXES IDX" in sql.upper():
            self.description = None
            self._rows = (
                [
                    ("ORDERS_CUSTOMER_ID_IX", 0, 0, "CUSTOMER_ID"),
                    ("ORDERS_PK", 1, 1, "ORDER_ID"),
                ]
                if parameters["table_name"] == "ORDERS"
                else [
                    ("CUSTOMERS_EMAIL_IX", 1, 0, "EMAIL"),
                    ("CUSTOMERS_PK", 1, 1, "CUSTOMER_ID"),
                ]
            )
            return

        if "CONS.CONSTRAINT_TYPE = 'P'" in sql.upper():
            self.description = None
            self._rows = [("ORDERS_PK", "ORDER_ID")] if parameters["table_name"] == "ORDERS" else [("CUSTOMERS_PK", "CUSTOMER_ID")]
            return

        if "RELATED_SCHEMA_NAME" in sql.upper() and "WHERE CONS.OWNER = :SCHEMA_NAME" in sql.upper():
            self.description = None
            self._rows = (
                [("ORDERS_CUSTOMER_FK", "SYSTEM", "CUSTOMERS", "CUSTOMER_ID", "CUSTOMER_ID")]
                if parameters["table_name"] == "ORDERS"
                else []
            )
            return

        if "RELATED_SCHEMA_NAME" in sql.upper() and "WHERE REF.OWNER = :SCHEMA_NAME" in sql.upper():
            self.description = None
            self._rows = (
                [("ORDERS_CUSTOMER_FK", "SYSTEM", "ORDERS", "CUSTOMER_ID", "CUSTOMER_ID")]
                if parameters["table_name"] == "CUSTOMERS"
                else []
            )
            return

        if "CONS.CONSTRAINT_TYPE = 'R'" in sql.upper():
            self.description = None
            self._rows = (
                [("ORDERS_CUSTOMER_FK", "CUSTOMER_ID", "SYSTEM", "CUSTOMERS", "CUSTOMER_ID")]
                if parameters["table_name"] == "ORDERS"
                else []
            )
            return

        if "FETCH NEXT :PAGE_SIZE ROWS ONLY" in sql.upper():
            self._connection.preview_sql = sql
            self.description = [DummyOracleDescription("ID"), DummyOracleDescription("NAME")]
            self._rows = [(1, "alice"), (2, "bob")]
            return

        if sql.strip().upper().startswith("SELECT") and "FETCH FIRST 100000 ROWS ONLY" in sql.upper():
            self.description = [DummyOracleDescription("ID"), DummyOracleDescription("NAME")]
            self._rows = [(1, "alice"), (2, "bob"), (3, "charlie")]
            return

        self._connection.executed_sql = sql
        if "FROM user_tables" in sql:
            self.description = [
                DummyOracleDescription("SCHEMA_NAME"),
                DummyOracleDescription("TABLE_NAME"),
            ]
            self._rows = [("SYSTEM", "CUSTOMERS"), ("SYSTEM", "ORDERS")]
            return

        if "FROM user_tab_columns" in sql:
            self.description = [
                DummyOracleDescription("COLUMN_NAME"),
                DummyOracleDescription("DATA_TYPE"),
                DummyOracleDescription("NULLABLE"),
            ]
            self._rows = [
                ("CUSTOMER_ID", "NUMBER", "N"),
                ("EMAIL", "VARCHAR2", "Y"),
            ]
            return

        self.description = [DummyOracleDescription("ID"), DummyOracleDescription("NAME")]
        self._rows = [(1, "alice")]

    async def fetchall(self) -> list[tuple]:
        return self._rows

    async def fetchmany(self, size: int) -> list[tuple]:
        if not self._rows:
            return []
        batch = self._rows[:size]
        self._rows = self._rows[size:]
        return batch


class DummyOracleConnection:
    def __init__(self) -> None:
        self.executed_sql: str | None = None
        self.explained_sql: str | None = None
        self.preview_sql: str | None = None
        self.parameters = None
        self.call_timeout: int | None = None

    def cursor(self) -> DummyOracleCursor:
        return DummyOracleCursor(self)


class DummyOraclePool:
    def __init__(self, connection: DummyOracleConnection) -> None:
        self._connection = connection

    def acquire(self) -> DummyAcquireContext:
        return DummyAcquireContext(self._connection)

    async def close(self) -> None:
        return None


class FakePoolManager:
    def __init__(self) -> None:
        self.tested_payload = None
        self.created_payload = None
        self.postgres_connection = DummyPostgresConnection()
        self.oracle_connection = DummyOracleConnection()
        self.postgres_pool = DummyPostgresPool(self.postgres_connection)
        self.oracle_pool = DummyOraclePool(self.oracle_connection)

    async def test_connection(self, payload) -> None:
        self.tested_payload = payload

    async def create_pool(self, payload) -> StoredPoolInfo:
        self.created_payload = payload
        if payload.db_type == "oracle":
            return StoredPoolInfo(
                connection_id="oracle-1",
                profile_id=payload.profile_id,
                db_type="oracle",
                name=payload.name or "local-oracle",
                host=payload.host,
                port=payload.port,
                database=payload.database,
                user=payload.user,
                pool=self.oracle_pool,
            )

        return StoredPoolInfo(
            connection_id="conn-1",
            profile_id=payload.profile_id,
            db_type="postgresql",
            name=payload.name or "local-postgres",
            host=payload.host,
            port=payload.port,
            database=payload.database,
            user=payload.user,
            pool=self.postgres_pool,
        )

    def get_pool_info(self, connection_id: str) -> StoredPoolInfo:
        if connection_id == "conn-1":
            return StoredPoolInfo(
                connection_id="conn-1",
                profile_id=101,
                db_type="postgresql",
                name="local-postgres",
                host="localhost",
                port=5432,
                database="app_db",
                user="postgres",
                pool=self.postgres_pool,
            )
        if connection_id == "oracle-1":
            return StoredPoolInfo(
                connection_id="oracle-1",
                profile_id=202,
                db_type="oracle",
                name="local-oracle",
                host="localhost",
                port=1521,
                database="FREEPDB1",
                user="system",
                pool=self.oracle_pool,
            )
        raise ConnectionNotFoundError(f"Unknown connection_id: {connection_id}")

    def get_pool(self, connection_id: str):
        return self.get_pool_info(connection_id).pool

    def get_pool_info_by_profile(self, profile_id: int, db_type: str) -> StoredPoolInfo:
        if profile_id == 101 and db_type == "postgresql":
            return self.get_pool_info("conn-1")
        if profile_id == 202 and db_type == "oracle":
            return self.get_pool_info("oracle-1")
        raise ConnectionNotFoundError(
            f"Unknown active connection for profile_id: {profile_id} and db_type: {db_type}"
        )

    async def close_all(self) -> None:
        return None


class FakeAISQLGenerator:
    def __init__(self) -> None:
        self.payload = None
        self.response = GenerateSQLResponse(
            sql="SELECT id, email FROM customers LIMIT 100",
            explanation="Returns customer identifiers and email addresses.",
            assumptions=["The relevant customer table is named customers."],
        )

    async def generate_sql(self, payload) -> GenerateSQLResponse:
        self.payload = payload
        return self.response


class FakeAIPlanAnalyzer:
    def __init__(self) -> None:
        self.payload = None
        self.response = AnalyzePlanResponse(
            summary="The plan is dominated by a sequential scan over users.",
            detected_issues=[
                "A full table scan may become expensive as the users table grows.",
                "The filter step suggests the query is not using a narrower access path.",
            ],
            tuning_suggestions=[
                "Review whether the filter columns are selective enough to benefit from indexing.",
                "Check whether the query can narrow the scanned row set earlier.",
            ],
            caution="AI guidance is reference-only. Review changes manually and do not execute DDL automatically.",
        )

    async def analyze_plan(self, payload) -> AnalyzePlanResponse:
        self.payload = payload
        return self.response


class FakeAIIndexRecommender:
    def __init__(self) -> None:
        self.payload = None
        self.response = RecommendIndexesResponse(
            summary="The current plan suggests a filtering path that may benefit from a narrower access path.",
            recommended_indexes=[
                "CREATE INDEX idx_orders_customer_created_at ON orders (customer_id, created_at)",
                "Consider a covering index on orders(customer_id, status) if that predicate is consistently selective.",
            ],
            reason="The query filters and orders by columns that are not fully covered by the existing index set shown in the metadata.",
            expected_benefit=[
                "Reduce the number of rows scanned before sorting or joining.",
                "Lower repeated buffer reads for the most common access path.",
            ],
            risks=[
                "Additional indexes increase write overhead and storage usage.",
                "A wider composite index may not help if predicate selectivity is poor.",
            ],
            caution="AI guidance is reference-only. Do not apply index recommendations directly to a production database without testing, review, and change control.",
        )

    async def recommend_indexes(self, payload) -> RecommendIndexesResponse:
        self.payload = payload
        return self.response


class FakeAISQLErrorAnalyzer:
    def __init__(self) -> None:
        self.payload = None
        self.response = AnalyzeSQLErrorResponse(
            summary="The query failed because it references a column name that the database cannot resolve.",
            possible_causes=[
                "The column name may be misspelled or use the wrong case for the target database.",
                "The referenced column may not exist in the selected table or view.",
            ],
            suggested_fixes=[
                "Check the table metadata and confirm the exact column names before rerunning the query.",
                "Update the SELECT list or predicates to use only columns that exist in the target schema.",
            ],
            fixed_sql="SELECT customer_email FROM customers LIMIT 100",
            caution="AI guidance is reference-only. Review any SQL changes manually and execute them yourself.",
        )

    async def analyze_sql_error(self, payload) -> AnalyzeSQLErrorResponse:
        self.payload = payload
        return self.response


@pytest.fixture
def fake_pool_manager() -> FakePoolManager:
    return FakePoolManager()


@pytest.fixture
def fake_ai_sql_generator() -> FakeAISQLGenerator:
    return FakeAISQLGenerator()


@pytest.fixture
def fake_ai_plan_analyzer() -> FakeAIPlanAnalyzer:
    return FakeAIPlanAnalyzer()


@pytest.fixture
def fake_ai_index_recommender() -> FakeAIIndexRecommender:
    return FakeAIIndexRecommender()


@pytest.fixture
def fake_ai_sql_error_analyzer() -> FakeAISQLErrorAnalyzer:
    return FakeAISQLErrorAnalyzer()


@pytest.fixture
def client(
    tmp_path: Path,
    fake_pool_manager: FakePoolManager,
    fake_ai_sql_generator: FakeAISQLGenerator,
    fake_ai_plan_analyzer: FakeAIPlanAnalyzer,
    fake_ai_index_recommender: FakeAIIndexRecommender,
    fake_ai_sql_error_analyzer: FakeAISQLErrorAnalyzer,
) -> TestClient:
    profiles_path = tmp_path / "profiles-test.sqlite3"
    export_temp_dir = tmp_path / "exports"
    get_settings.cache_clear()
    os.environ["PROFILES_SQLITE_PATH"] = str(profiles_path)
    os.environ["EXPORT_TEMP_DIR"] = str(export_temp_dir)
    app = create_app()
    with TestClient(app) as test_client:
        app.state.pool_manager = fake_pool_manager
        app.state.export_job_manager = ExportJobManager(app.state.settings, fake_pool_manager)
        app.state.ai_sql_generator = fake_ai_sql_generator
        app.state.ai_plan_analyzer = fake_ai_plan_analyzer
        app.state.ai_index_recommender = fake_ai_index_recommender
        app.state.ai_sql_error_analyzer = fake_ai_sql_error_analyzer
        yield test_client

    os.environ.pop("EXPORT_TEMP_DIR", None)
    os.environ.pop("PROFILES_SQLITE_PATH", None)
    get_settings.cache_clear()
