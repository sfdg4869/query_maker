import sqlite3


def favorite_payload() -> dict:
    return {
        "profile_id": 101,
        "title": "Recent customers",
        "sql_text": "SELECT id, email FROM customers ORDER BY created_at DESC",
        "db_type": "postgresql",
    }


def test_favorite_queries_crud_endpoints(client) -> None:
    create_response = client.post("/favorite-queries", json=favorite_payload())

    assert create_response.status_code == 201
    created_favorite = create_response.json()
    assert created_favorite["profile_id"] == 101
    assert created_favorite["title"] == "Recent customers"
    assert created_favorite["sql_text"] == "SELECT id, email FROM customers ORDER BY created_at DESC"
    assert created_favorite["db_type"] == "postgresql"

    list_response = client.get("/favorite-queries")

    assert list_response.status_code == 200
    assert list_response.json()["favorites"] == [created_favorite]

    update_response = client.put(
        f"/favorite-queries/{created_favorite['id']}",
        json={
            "profile_id": 202,
            "title": "Oracle revenue snapshot",
            "sql_text": "SELECT order_id, total_amount FROM orders FETCH FIRST 20 ROWS ONLY",
            "db_type": "oracle",
        },
    )

    assert update_response.status_code == 200
    updated_favorite = update_response.json()
    assert updated_favorite["id"] == created_favorite["id"]
    assert updated_favorite["profile_id"] == 202
    assert updated_favorite["title"] == "Oracle revenue snapshot"
    assert updated_favorite["db_type"] == "oracle"
    assert updated_favorite["sql_text"] == "SELECT order_id, total_amount FROM orders FETCH FIRST 20 ROWS ONLY"

    delete_response = client.delete(f"/favorite-queries/{created_favorite['id']}")

    assert delete_response.status_code == 204
    assert client.get("/favorite-queries").json() == {"favorites": []}


def test_favorite_queries_allow_null_profile_id(client) -> None:
    response = client.post(
        "/favorite-queries",
        json={
            "profile_id": None,
            "title": "Ad hoc review",
            "sql_text": "SELECT table_name FROM user_tables",
            "db_type": "oracle",
        },
    )

    assert response.status_code == 201
    assert response.json()["profile_id"] is None


def test_favorite_queries_storage_schema(client) -> None:
    client.post("/favorite-queries", json=favorite_payload())

    database_path = client.app.state.favorite_query_store.database_path
    with sqlite3.connect(database_path) as connection:
        columns = [
            row[1]
            for row in connection.execute("PRAGMA table_info(favorite_queries)").fetchall()
        ]

    assert columns == [
        "id",
        "profile_id",
        "title",
        "sql_text",
        "db_type",
        "created_at",
        "updated_at",
    ]


def test_favorite_query_update_endpoint_returns_404_for_unknown_id(client) -> None:
    response = client.put(
        "/favorite-queries/9999",
        json=favorite_payload(),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Unknown favorite_id: 9999"


def test_favorite_query_delete_endpoint_returns_404_for_unknown_id(client) -> None:
    response = client.delete("/favorite-queries/9999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Unknown favorite_id: 9999"
