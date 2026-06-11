import time


def postgresql_connection_payload() -> dict:
    return {
        "db_type": "postgresql",
        "name": "local",
        "host": "localhost",
        "port": 5432,
        "database": "app_db",
        "user": "postgres",
        "password": "secret",
        "ssl": False,
    }


def oracle_connection_payload() -> dict:
    return {
        "db_type": "oracle",
        "name": "oracle-local",
        "host": "localhost",
        "port": 1521,
        "database": "FREEPDB1",
        "user": "system",
        "password": "secret",
        "ssl": False,
    }


def test_connection_test_endpoint(client, fake_pool_manager) -> None:
    response = client.post("/connections/test", json=postgresql_connection_payload())

    assert response.status_code == 200
    assert response.json() == {"ok": True, "message": "Connection successful."}
    assert fake_pool_manager.tested_payload.host == "localhost"
    assert fake_pool_manager.tested_payload.db_type == "postgresql"


def test_connection_create_endpoint_returns_database_type(client, fake_pool_manager) -> None:
    response = client.post("/connections/create", json=postgresql_connection_payload())

    assert response.status_code == 201
    assert response.json()["connection_id"] == "conn-1"
    assert response.json()["profile_id"] is None
    assert response.json()["db_type"] == "postgresql"
    assert response.json()["message"] == "Connection pool created."
    assert fake_pool_manager.created_payload.database == "app_db"


def test_connection_create_endpoint_returns_profile_id_when_present(client, fake_pool_manager) -> None:
    payload = {**postgresql_connection_payload(), "profile_id": 7}
    response = client.post("/connections/create", json=payload)

    assert response.status_code == 201
    assert response.json()["profile_id"] == 7
    assert fake_pool_manager.created_payload.profile_id == 7


def test_oracle_connection_create_endpoint_uses_oracle_pool(client, fake_pool_manager) -> None:
    response = client.post("/connections/create", json=oracle_connection_payload())

    assert response.status_code == 201
    assert response.json()["connection_id"] == "oracle-1"
    assert response.json()["db_type"] == "oracle"
    assert fake_pool_manager.created_payload.database == "FREEPDB1"


def test_query_validate_endpoint_adds_default_limit_for_postgresql(client) -> None:
    response = client.post(
        "/query/validate",
        json={"sql": "SELECT id, name FROM users", "db_type": "postgresql"},
    )

    assert response.status_code == 200
    assert response.json()["is_safe"] is True
    assert response.json()["normalized_sql"] == "SELECT id, name FROM users LIMIT 100"
    assert response.json()["limit_applied"] is True


def test_query_validate_endpoint_adds_default_fetch_for_oracle(client) -> None:
    response = client.post(
        "/query/validate",
        json={"sql": "SELECT id, name FROM users", "db_type": "oracle"},
    )

    assert response.status_code == 200
    assert response.json()["is_safe"] is True
    assert response.json()["normalized_sql"] == "SELECT id, name FROM users FETCH FIRST 100 ROWS ONLY"
    assert response.json()["limit_applied"] is True


def test_query_validate_endpoint_blocks_dangerous_sql(client) -> None:
    response = client.post("/query/validate", json={"sql": "DELETE FROM users", "db_type": "postgresql"})

    assert response.status_code == 200
    assert response.json()["is_safe"] is False
    assert "Blocked SQL keyword(s): DELETE" in response.json()["errors"]


def test_query_execute_endpoint_runs_normalized_postgresql_sql(client, fake_pool_manager) -> None:
    response = client.post(
        "/query/execute",
        json={"connection_id": "conn-1", "sql": "SELECT id, name FROM users"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["executed_sql"] == "SELECT id, name FROM users LIMIT 100"
    assert body["columns"] == ["id", "name"]
    assert body["row_count"] == 1
    assert body["rows"] == [{"id": 1, "name": "alice"}]
    assert fake_pool_manager.postgres_connection.executed_sql == body["executed_sql"]


def test_query_execute_endpoint_runs_normalized_oracle_sql(client, fake_pool_manager) -> None:
    response = client.post(
        "/query/execute",
        json={"connection_id": "oracle-1", "sql": "SELECT id, name FROM users"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["executed_sql"] == "SELECT id, name FROM users FETCH FIRST 100 ROWS ONLY"
    assert body["columns"] == ["ID", "NAME"]
    assert body["rows"] == [{"ID": 1, "NAME": "alice"}]
    assert fake_pool_manager.oracle_connection.executed_sql == body["executed_sql"]
    assert fake_pool_manager.oracle_connection.call_timeout == 10000


def test_query_explain_endpoint_returns_postgresql_plan(client, fake_pool_manager) -> None:
    response = client.post(
        "/query/explain",
        json={"connection_id": "conn-1", "sql": "SELECT id, name FROM users"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["explained_sql"] == "SELECT id, name FROM users LIMIT 100"
    assert body["limit_applied"] is True
    assert body["plan_lines"] == [
        "Seq Scan on users  (cost=0.00..12.00 rows=100 width=40)",
        "  Filter: (id IS NOT NULL)",
    ]
    assert fake_pool_manager.postgres_connection.explained_sql == "EXPLAIN SELECT id, name FROM users LIMIT 100"


def test_query_explain_endpoint_returns_oracle_plan(client, fake_pool_manager) -> None:
    response = client.post(
        "/query/explain",
        json={"connection_id": "oracle-1", "sql": "SELECT id, name FROM users"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["explained_sql"] == "SELECT id, name FROM users FETCH FIRST 100 ROWS ONLY"
    assert body["limit_applied"] is True
    assert body["plan_lines"] == [
        "Plan hash value: 123456789",
        "TABLE ACCESS FULL USERS",
    ]
    assert fake_pool_manager.oracle_connection.explained_sql is not None
    assert "EXPLAIN PLAN SET STATEMENT_ID" in fake_pool_manager.oracle_connection.explained_sql


def test_query_explain_endpoint_blocks_unsafe_sql(client) -> None:
    response = client.post(
        "/query/explain",
        json={"connection_id": "conn-1", "sql": "DELETE FROM users"},
    )

    assert response.status_code == 400
    assert response.json()["detail"]["message"] == "Unsafe SQL blocked."
    assert response.json()["detail"]["errors"] == [
        "Only SELECT queries are allowed.",
        "Blocked SQL keyword(s): DELETE",
    ]


def test_query_explain_endpoint_blocks_analyze_keyword(client) -> None:
    response = client.post(
        "/query/explain",
        json={"connection_id": "conn-1", "sql": "SELECT 1 ANALYZE"},
    )

    assert response.status_code == 400
    assert response.json()["detail"]["message"] == "Unsafe SQL blocked."
    assert response.json()["detail"]["errors"] == ["Blocked SQL keyword(s): ANALYZE"]


def wait_for_export_completion(client, export_id: str) -> dict:
    for _ in range(30):
        response = client.get(f"/exports/{export_id}")
        assert response.status_code == 200
        body = response.json()
        if body["status"] in {"completed", "failed"}:
            return body
        time.sleep(0.05)

    raise AssertionError(f"Export job {export_id} did not finish in time.")


def test_exports_endpoint_creates_and_downloads_postgresql_csv(client, fake_pool_manager) -> None:
    response = client.post(
        "/exports",
        json={"connection_id": "conn-1", "sql": "SELECT id, name FROM users"},
    )

    assert response.status_code == 202
    created = response.json()
    assert created["status"] in {"pending", "running"}
    assert created["row_limit"] == 100000
    export_id = created["export_id"]

    completed = wait_for_export_completion(client, export_id)
    assert completed["status"] == "completed"
    assert completed["row_count"] == 3
    assert completed["limit_applied"] is True
    assert completed["download_url"] == f"/exports/{export_id}/download"
    assert fake_pool_manager.postgres_connection.executed_sql == "SELECT id, name FROM users LIMIT 100000"

    download = client.get(f"/exports/{export_id}/download")
    assert download.status_code == 200
    assert download.headers["content-type"].startswith("text/csv")
    csv_text = download.content.decode("utf-8-sig")
    assert csv_text.splitlines() == [
        "id,name",
        "1,alice",
        "2,bob",
        "3,charlie",
    ]


def test_exports_endpoint_creates_oracle_csv(client, fake_pool_manager) -> None:
    response = client.post(
        "/exports",
        json={"connection_id": "oracle-1", "sql": "SELECT id, name FROM users"},
    )

    assert response.status_code == 202
    export_id = response.json()["export_id"]

    completed = wait_for_export_completion(client, export_id)
    assert completed["status"] == "completed"
    assert completed["row_count"] == 3
    assert fake_pool_manager.oracle_connection.call_timeout == 10000

    download = client.get(f"/exports/{export_id}/download")
    assert download.status_code == 200
    csv_text = download.content.decode("utf-8-sig")
    assert csv_text.splitlines() == [
        "ID,NAME",
        "1,alice",
        "2,bob",
        "3,charlie",
    ]


def test_exports_endpoint_blocks_unsafe_sql(client) -> None:
    response = client.post(
        "/exports",
        json={"connection_id": "conn-1", "sql": "DELETE FROM users"},
    )

    assert response.status_code == 400
    assert response.json()["detail"]["message"] == "Unsafe SQL blocked."
    assert response.json()["detail"]["errors"] == [
        "Only SELECT queries are allowed.",
        "Blocked SQL keyword(s): DELETE",
    ]


def test_exports_endpoint_blocks_limit_over_max_rows(client) -> None:
    response = client.post(
        "/exports",
        json={"connection_id": "conn-1", "sql": "SELECT id FROM users LIMIT 100001"},
    )

    assert response.status_code == 400
    assert response.json()["detail"]["message"] == "Unsafe SQL blocked."
    assert response.json()["detail"]["errors"] == [
        "LIMIT must be less than or equal to 100000."
    ]


def test_metadata_tables_endpoint_returns_oracle_tables(client) -> None:
    response = client.get("/metadata/tables", params={"connection_id": "oracle-1"})

    assert response.status_code == 200
    assert response.json() == {
        "tables": ["CUSTOMERS", "ORDERS"],
        "items": [
            {"schema_name": "SYSTEM", "table_name": "CUSTOMERS"},
            {"schema_name": "SYSTEM", "table_name": "ORDERS"},
        ],
    }


def test_metadata_columns_endpoint_returns_oracle_columns(client, fake_pool_manager) -> None:
    response = client.get(
        "/metadata/tables/CUSTOMERS/columns",
        params={"connection_id": "oracle-1"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "table_name": "CUSTOMERS",
        "columns": [
            {"name": "CUSTOMER_ID", "data_type": "NUMBER", "nullable": False},
            {"name": "EMAIL", "data_type": "VARCHAR2", "nullable": True},
        ],
    }
    assert fake_pool_manager.oracle_connection.parameters == {"table_name": "CUSTOMERS"}


def test_metadata_table_preview_endpoint_returns_postgresql_rows(
    client,
    fake_pool_manager,
) -> None:
    response = client.post(
        "/metadata/table-preview",
        json={
            "profile_id": 101,
            "db_type": "postgresql",
            "schema_name": "public",
            "table_name": "customers",
            "page": 2,
            "page_size": 100,
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "schema_name": "public",
        "table_name": "customers",
        "page": 2,
        "page_size": 100,
        "row_count": 2,
        "columns": ["id", "email"],
        "rows": [
            {"id": 1, "email": "alice@example.com"},
            {"id": 2, "email": "bob@example.com"},
        ],
    }
    assert fake_pool_manager.postgres_connection.preview_sql == 'SELECT * FROM "public"."customers" LIMIT $1 OFFSET $2'
    assert fake_pool_manager.postgres_connection.parameters == (100, 100)


def test_metadata_table_preview_endpoint_returns_oracle_rows(
    client,
    fake_pool_manager,
) -> None:
    response = client.post(
        "/metadata/table-preview",
        json={
            "connection_id": "oracle-1",
            "profile_id": 202,
            "db_type": "oracle",
            "schema_name": "SYSTEM",
            "table_name": "CUSTOMERS",
            "page": 1,
            "page_size": 100,
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "schema_name": "SYSTEM",
        "table_name": "CUSTOMERS",
        "page": 1,
        "page_size": 100,
        "row_count": 2,
        "columns": ["ID", "NAME"],
        "rows": [
            {"ID": 1, "NAME": "alice"},
            {"ID": 2, "NAME": "bob"},
        ],
    }
    assert fake_pool_manager.oracle_connection.preview_sql is not None
    assert 'FROM "SYSTEM"."CUSTOMERS"' in fake_pool_manager.oracle_connection.preview_sql
    assert fake_pool_manager.oracle_connection.parameters == {"offset": 0, "page_size": 100}


def test_metadata_table_preview_endpoint_blocks_invalid_identifier(client) -> None:
    response = client.post(
        "/metadata/table-preview",
        json={
            "profile_id": 101,
            "db_type": "postgresql",
            "schema_name": "public",
            "table_name": "customers;drop_table",
            "page": 1,
            "page_size": 100,
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Invalid table_name. Use a simple SQL identifier with letters, numbers, underscores, dollar signs, or hash signs."
    )


def test_metadata_table_detail_endpoint_returns_postgresql_detail(client) -> None:
    response = client.post(
        "/metadata/table-detail",
        json={
            "profile_id": 101,
            "db_type": "postgresql",
            "schema_name": "public",
            "table_name": "orders",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "schema_name": "public",
        "table_name": "orders",
        "table_comment": "Orders placed by customers",
        "columns": [
            {
                "name": "id",
                "data_type": "uuid",
                "nullable": False,
                "column_default": "gen_random_uuid()",
                "comment": "Order identifier",
            },
            {
                "name": "customer_id",
                "data_type": "uuid",
                "nullable": False,
                "column_default": None,
                "comment": "Owning customer",
            },
            {
                "name": "total_amount",
                "data_type": "numeric",
                "nullable": True,
                "column_default": "0",
                "comment": "Total amount",
            },
        ],
        "primary_keys": [
            {"name": "orders_pkey", "columns": ["id"]},
        ],
        "foreign_keys": [
            {
                "name": "orders_customer_id_fkey",
                "columns": ["customer_id"],
                "referenced_schema_name": "public",
                "referenced_table_name": "customers",
                "referenced_columns": ["id"],
            }
        ],
        "indexes": [
            {
                "name": "orders_customer_id_idx",
                "columns": ["customer_id"],
                "unique": False,
                "primary": False,
            },
            {
                "name": "orders_pkey",
                "columns": ["id"],
                "unique": True,
                "primary": True,
            },
        ],
    }


def test_metadata_table_detail_endpoint_returns_oracle_detail(client) -> None:
    response = client.post(
        "/metadata/table-detail",
        json={
            "profile_id": 202,
            "db_type": "oracle",
            "schema_name": "SYSTEM",
            "table_name": "ORDERS",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "schema_name": "SYSTEM",
        "table_name": "ORDERS",
        "table_comment": "Orders placed by customers",
        "columns": [
            {
                "name": "ORDER_ID",
                "data_type": "NUMBER",
                "nullable": False,
                "column_default": None,
                "comment": "Order identifier",
            },
            {
                "name": "CUSTOMER_ID",
                "data_type": "NUMBER",
                "nullable": False,
                "column_default": None,
                "comment": "Owning customer",
            },
            {
                "name": "TOTAL_AMOUNT",
                "data_type": "NUMBER",
                "nullable": True,
                "column_default": "0",
                "comment": "Total amount",
            },
        ],
        "primary_keys": [
            {"name": "ORDERS_PK", "columns": ["ORDER_ID"]},
        ],
        "foreign_keys": [
            {
                "name": "ORDERS_CUSTOMER_FK",
                "columns": ["CUSTOMER_ID"],
                "referenced_schema_name": "SYSTEM",
                "referenced_table_name": "CUSTOMERS",
                "referenced_columns": ["CUSTOMER_ID"],
            }
        ],
        "indexes": [
            {
                "name": "ORDERS_CUSTOMER_ID_IX",
                "columns": ["CUSTOMER_ID"],
                "unique": False,
                "primary": False,
            },
            {
                "name": "ORDERS_PK",
                "columns": ["ORDER_ID"],
                "unique": True,
                "primary": True,
            },
        ],
    }


def test_metadata_table_relations_endpoint_returns_postgresql_relations(client) -> None:
    response = client.post(
        "/metadata/table-relations",
        json={
            "profile_id": 101,
            "db_type": "postgresql",
            "schema_name": "public",
            "table_name": "orders",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "schema_name": "public",
        "table_name": "orders",
        "referenced_tables": [
            {
                "schema_name": "public",
                "table_name": "customers",
                "constraint_name": "orders_customer_id_fkey",
                "foreign_key_columns": ["customer_id"],
                "referenced_columns": ["id"],
            }
        ],
        "referencing_tables": [],
    }


def test_metadata_table_relations_endpoint_returns_oracle_relations(client) -> None:
    response = client.post(
        "/metadata/table-relations",
        json={
            "profile_id": 202,
            "db_type": "oracle",
            "schema_name": "SYSTEM",
            "table_name": "CUSTOMERS",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "schema_name": "SYSTEM",
        "table_name": "CUSTOMERS",
        "referenced_tables": [],
        "referencing_tables": [
            {
                "schema_name": "SYSTEM",
                "table_name": "ORDERS",
                "constraint_name": "ORDERS_CUSTOMER_FK",
                "foreign_key_columns": ["CUSTOMER_ID"],
                "referenced_columns": ["CUSTOMER_ID"],
            }
        ],
    }


def test_metadata_table_detail_endpoint_blocks_invalid_identifier(client) -> None:
    response = client.post(
        "/metadata/table-detail",
        json={
            "profile_id": 101,
            "db_type": "postgresql",
            "schema_name": "public",
            "table_name": "orders;drop_table",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Invalid table_name. Use a simple SQL identifier with letters, numbers, underscores, dollar signs, or hash signs."
    )


def test_metadata_table_relations_endpoint_blocks_invalid_identifier(client) -> None:
    response = client.post(
        "/metadata/table-relations",
        json={
            "profile_id": 101,
            "db_type": "postgresql",
            "schema_name": "public",
            "table_name": "orders;drop_table",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Invalid table_name. Use a simple SQL identifier with letters, numbers, underscores, dollar signs, or hash signs."
    )


def test_query_execute_endpoint_returns_404_for_unknown_connection(client) -> None:
    response = client.post(
        "/query/execute",
        json={"connection_id": "missing-connection", "sql": "SELECT 1"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Unknown connection_id: missing-connection"


def test_ai_generate_sql_endpoint_returns_structured_sql(client, fake_ai_sql_generator) -> None:
    response = client.post(
        "/ai/generate-sql",
        json={
            "request": "Show the customer email list",
            "metadata_text": "customers(id uuid, email text, created_at timestamptz)",
        },
    )

    assert response.status_code == 200
    assert response.json()["sql"] == "SELECT id, email FROM customers LIMIT 100"
    assert response.json()["explanation"] == "Returns customer identifiers and email addresses."
    assert response.json()["assumptions"] == [
        "The relevant customer table is named customers."
    ]
    assert fake_ai_sql_generator.payload.request == "Show the customer email list"


def test_ai_generate_sql_endpoint_does_not_execute_query(client, fake_pool_manager) -> None:
    response = client.post(
        "/ai/generate-sql",
        json={
            "request": "Show the customer email list",
            "metadata_text": "customers(id uuid, email text, created_at timestamptz)",
        },
    )

    assert response.status_code == 200
    assert fake_pool_manager.postgres_connection.executed_sql is None
    assert fake_pool_manager.oracle_connection.executed_sql is None


def test_ai_analyze_plan_endpoint_returns_structured_analysis(
    client,
    fake_ai_plan_analyzer,
    fake_pool_manager,
) -> None:
    response = client.post(
        "/ai/analyze-plan",
        json={
            "db_type": "postgresql",
            "original_sql": "SELECT id, name FROM users LIMIT 100",
            "explain_plan_text": "Seq Scan on users  (cost=0.00..12.00 rows=100 width=40)",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "summary": "The plan is dominated by a sequential scan over users.",
        "detected_issues": [
            "A full table scan may become expensive as the users table grows.",
            "The filter step suggests the query is not using a narrower access path.",
        ],
        "tuning_suggestions": [
            "Review whether the filter columns are selective enough to benefit from indexing.",
            "Check whether the query can narrow the scanned row set earlier.",
        ],
        "caution": "AI guidance is reference-only. Review changes manually and do not execute DDL automatically.",
    }
    assert fake_ai_plan_analyzer.payload.db_type == "postgresql"
    assert fake_ai_plan_analyzer.payload.original_sql == "SELECT id, name FROM users LIMIT 100"
    assert fake_pool_manager.postgres_connection.executed_sql is None


def test_ai_recommend_indexes_endpoint_returns_structured_analysis(
    client,
    fake_ai_index_recommender,
    fake_pool_manager,
) -> None:
    response = client.post(
        "/ai/recommend-indexes",
        json={
            "db_type": "postgresql",
            "original_sql": "SELECT customer_id, created_at FROM orders WHERE customer_id = $1 ORDER BY created_at DESC LIMIT 100",
            "explain_plan_text": "Seq Scan on orders  (cost=0.00..1200.00 rows=500 width=32)",
            "table_metadata": "orders(id uuid, customer_id uuid, status text, created_at timestamptz)",
            "existing_indexes": "orders_pkey(id)\norders_customer_id_idx(customer_id)",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "summary": "The current plan suggests a filtering path that may benefit from a narrower access path.",
        "recommended_indexes": [
            "CREATE INDEX idx_orders_customer_created_at ON orders (customer_id, created_at)",
            "Consider a covering index on orders(customer_id, status) if that predicate is consistently selective.",
        ],
        "reason": "The query filters and orders by columns that are not fully covered by the existing index set shown in the metadata.",
        "expected_benefit": [
            "Reduce the number of rows scanned before sorting or joining.",
            "Lower repeated buffer reads for the most common access path.",
        ],
        "risks": [
            "Additional indexes increase write overhead and storage usage.",
            "A wider composite index may not help if predicate selectivity is poor.",
        ],
        "caution": "AI guidance is reference-only. Do not apply index recommendations directly to a production database without testing, review, and change control.",
    }
    assert fake_ai_index_recommender.payload.db_type == "postgresql"
    assert fake_ai_index_recommender.payload.original_sql.startswith("SELECT customer_id")
    assert "orders_customer_id_idx" in fake_ai_index_recommender.payload.existing_indexes
    assert fake_pool_manager.postgres_connection.executed_sql is None


def test_ai_analyze_sql_error_endpoint_returns_structured_analysis(
    client,
    fake_ai_sql_error_analyzer,
    fake_pool_manager,
) -> None:
    response = client.post(
        "/ai/analyze-sql-error",
        json={
            "db_type": "postgresql",
            "sql_text": "SELECT customer_emial FROM customers",
            "error_message": 'column "customer_emial" does not exist',
            "relevant_table_metadata": "customers(id uuid, customer_email text, created_at timestamptz)",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "summary": "The query failed because it references a column name that the database cannot resolve.",
        "possible_causes": [
            "The column name may be misspelled or use the wrong case for the target database.",
            "The referenced column may not exist in the selected table or view.",
        ],
        "suggested_fixes": [
            "Check the table metadata and confirm the exact column names before rerunning the query.",
            "Update the SELECT list or predicates to use only columns that exist in the target schema.",
        ],
        "fixed_sql": "SELECT customer_email FROM customers LIMIT 100",
        "caution": "AI guidance is reference-only. Review any SQL changes manually and execute them yourself.",
    }
    assert fake_ai_sql_error_analyzer.payload.db_type == "postgresql"
    assert fake_ai_sql_error_analyzer.payload.sql_text == "SELECT customer_emial FROM customers"
    assert fake_ai_sql_error_analyzer.payload.error_message == 'column "customer_emial" does not exist'
    assert fake_pool_manager.postgres_connection.executed_sql is None


def test_query_execute_endpoint_blocks_multiple_statements(client) -> None:
    response = client.post(
        "/query/execute",
        json={"connection_id": "conn-1", "sql": "SELECT 1; SELECT 2"},
    )

    assert response.status_code == 400
    assert response.json()["detail"]["message"] == "Unsafe SQL blocked."
    assert response.json()["detail"]["errors"] == ["Multiple SQL statements are not allowed."]
