def test_query_execute_success_stores_query_history(client) -> None:
    response = client.post(
        "/query/execute",
        json={"connection_id": "conn-1", "sql": "SELECT id, name FROM users"},
    )

    assert response.status_code == 200

    history_response = client.get("/query-history")
    assert history_response.status_code == 200

    history = history_response.json()["history"]
    assert len(history) == 1
    assert history[0]["profile_id"] == 101
    assert history[0]["db_type"] == "postgresql"
    assert history[0]["sql_text"] == "SELECT id, name FROM users LIMIT 100"
    assert history[0]["success"] is True
    assert history[0]["error_message"] is None
    assert history[0]["row_count"] == 1
    assert history[0]["execution_ms"] >= 0


def test_query_execute_failure_stores_query_history(client) -> None:
    response = client.post(
        "/query/execute",
        json={"connection_id": "conn-1", "sql": "SELECT force_error FROM users"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "database is unavailable"

    history_response = client.get("/query-history")
    history = history_response.json()["history"]
    assert len(history) == 1
    assert history[0]["success"] is False
    assert history[0]["sql_text"] == "SELECT force_error FROM users LIMIT 100"
    assert history[0]["error_message"] == "database is unavailable"
    assert history[0]["row_count"] == 0


def test_query_execute_unsafe_sql_does_not_store_query_history(client) -> None:
    response = client.post(
        "/query/execute",
        json={"connection_id": "conn-1", "sql": "DELETE FROM users"},
    )

    assert response.status_code == 400
    assert response.json()["detail"]["message"] == "Unsafe SQL blocked."
    assert client.get("/query-history").json() == {"history": []}


def test_ai_generate_sql_does_not_store_query_history(client) -> None:
    response = client.post(
        "/ai/generate-sql",
        json={
            "request": "Show the customer email list",
            "metadata_text": "customers(id uuid, email text, created_at timestamptz)",
        },
    )

    assert response.status_code == 200
    assert client.get("/query-history").json() == {"history": []}


def test_query_explain_does_not_store_query_history(client) -> None:
    response = client.post(
        "/query/explain",
        json={"connection_id": "conn-1", "sql": "SELECT id, name FROM users"},
    )

    assert response.status_code == 200
    assert client.get("/query-history").json() == {"history": []}


def test_metadata_table_preview_does_not_store_query_history(client) -> None:
    response = client.post(
        "/metadata/table-preview",
        json={
            "profile_id": 101,
            "db_type": "postgresql",
            "schema_name": "public",
            "table_name": "customers",
            "page": 1,
            "page_size": 100,
        },
    )

    assert response.status_code == 200
    assert client.get("/query-history").json() == {"history": []}


def test_query_history_detail_and_delete_endpoints(client) -> None:
    client.post(
        "/query/execute",
        json={"connection_id": "oracle-1", "sql": "SELECT id, name FROM users"},
    )

    list_response = client.get("/query-history")
    history_id = list_response.json()["history"][0]["id"]

    detail_response = client.get(f"/query-history/{history_id}")
    assert detail_response.status_code == 200
    assert detail_response.json()["id"] == history_id
    assert detail_response.json()["profile_id"] == 202
    assert detail_response.json()["db_type"] == "oracle"

    delete_response = client.delete(f"/query-history/{history_id}")
    assert delete_response.status_code == 204
    assert client.get("/query-history").json() == {"history": []}


def test_query_history_endpoints_return_404_for_unknown_id(client) -> None:
    detail_response = client.get("/query-history/9999")
    assert detail_response.status_code == 404
    assert detail_response.json()["detail"] == "Unknown history_id: 9999"

    delete_response = client.delete("/query-history/9999")
    assert delete_response.status_code == 404
    assert delete_response.json()["detail"] == "Unknown history_id: 9999"
