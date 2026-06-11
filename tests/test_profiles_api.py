import sqlite3


def profile_payload() -> dict:
    return {
        "profile_name": "Local Analytics",
        "db_type": "postgresql",
        "host": "127.0.0.1",
        "port": 5432,
        "database_name": "analytics",
        "username": "reporter",
        "ssl": True,
    }


def test_profiles_crud_endpoints(client) -> None:
    create_response = client.post("/profiles", json=profile_payload())

    assert create_response.status_code == 201
    created_profile = create_response.json()
    assert created_profile["profile_name"] == "Local Analytics"
    assert created_profile["db_type"] == "postgresql"
    assert created_profile["database_name"] == "analytics"
    assert created_profile["username"] == "reporter"
    assert created_profile["ssl"] is True
    assert "password" not in created_profile

    list_response = client.get("/profiles")

    assert list_response.status_code == 200
    assert list_response.json()["profiles"] == [created_profile]

    update_response = client.put(
        f"/profiles/{created_profile['profile_id']}",
        json={
            "profile_name": "Oracle Reporting",
            "db_type": "oracle",
            "host": "db.internal",
            "port": 1521,
            "database_name": "FREEPDB1",
            "username": "system",
            "ssl": False,
        },
    )

    assert update_response.status_code == 200
    updated_profile = update_response.json()
    assert updated_profile["profile_id"] == created_profile["profile_id"]
    assert updated_profile["profile_name"] == "Oracle Reporting"
    assert updated_profile["db_type"] == "oracle"
    assert updated_profile["database_name"] == "FREEPDB1"
    assert updated_profile["username"] == "system"
    assert updated_profile["ssl"] is False

    delete_response = client.delete(f"/profiles/{created_profile['profile_id']}")

    assert delete_response.status_code == 204
    assert client.get("/profiles").json() == {"profiles": []}


def test_profiles_storage_schema_does_not_include_password_column(client) -> None:
    client.post("/profiles", json=profile_payload())

    database_path = client.app.state.profile_store.database_path
    with sqlite3.connect(database_path) as connection:
        columns = [
            row[1]
            for row in connection.execute("PRAGMA table_info(connection_profiles)").fetchall()
        ]

    assert "password" not in columns


def test_profile_update_endpoint_returns_404_for_unknown_profile(client) -> None:
    response = client.put(
        "/profiles/9999",
        json=profile_payload(),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Unknown profile_id: 9999"


def test_profile_delete_endpoint_returns_404_for_unknown_profile(client) -> None:
    response = client.delete("/profiles/9999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Unknown profile_id: 9999"
