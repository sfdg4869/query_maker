from db_client_api.ai.prompt_builder import (
    build_ai_sql_error_analysis_messages,
    build_ai_sql_messages,
)
from db_client_api.schemas.ai import AnalyzeSQLErrorRequest, GenerateSQLRequest


def test_query_history_masks_sql_literals(client) -> None:
    response = client.post(
        "/query/execute",
        json={
            "connection_id": "conn-1",
            "sql": "SELECT id FROM users WHERE email = 'alice@example.com' AND note = 'password=hunter2'",
        },
    )

    assert response.status_code == 200

    history = client.get("/query-history").json()["history"]
    assert len(history) == 1
    assert history[0]["sql_text"] == (
        "SELECT id FROM users WHERE email = '[REDACTED]' AND note = '[REDACTED]' LIMIT 100"
    )
    assert "alice@example.com" not in history[0]["sql_text"]
    assert "hunter2" not in history[0]["sql_text"]


def test_query_error_response_and_history_mask_connection_secrets(
    client,
    fake_pool_manager,
) -> None:
    async def failing_fetch(sql: str, *args, timeout: float | None = None):
        raise OSError(
            "failed to connect using postgresql://postgres:supersecret@db.internal/app_db "
            "Authorization: Bearer abc123token"
        )

    fake_pool_manager.postgres_connection.fetch = failing_fetch

    response = client.post(
        "/query/execute",
        json={"connection_id": "conn-1", "sql": "SELECT id FROM users"},
    )

    assert response.status_code == 400
    assert "supersecret" not in response.json()["detail"]
    assert "abc123token" not in response.json()["detail"]
    assert "[REDACTED]" in response.json()["detail"]

    history = client.get("/query-history").json()["history"]
    assert len(history) == 1
    assert "supersecret" not in history[0]["error_message"]
    assert "abc123token" not in history[0]["error_message"]
    assert "[REDACTED]" in history[0]["error_message"]


def test_export_job_failure_masks_secret_error_message(
    client,
    fake_pool_manager,
) -> None:
    class FailingAsyncIterator:
        def __aiter__(self):
            return self

        async def __anext__(self):
            raise OSError(
                "export failed for postgresql://postgres:supersecret@db.internal/app_db "
                "token=abc123token"
            )

    def failing_cursor(sql: str, prefetch: int | None = None, timeout: float | None = None):
        fake_pool_manager.postgres_connection.executed_sql = sql
        return FailingAsyncIterator()

    fake_pool_manager.postgres_connection.cursor = failing_cursor

    response = client.post(
        "/exports",
        json={"connection_id": "conn-1", "sql": "SELECT id FROM users"},
    )

    assert response.status_code == 202
    export_id = response.json()["export_id"]

    for _ in range(30):
        status_response = client.get(f"/exports/{export_id}")
        assert status_response.status_code == 200
        body = status_response.json()
        if body["status"] == "failed":
            assert "supersecret" not in body["error_message"]
            assert "abc123token" not in body["error_message"]
            assert "[REDACTED]" in body["error_message"]
            break
    else:
        raise AssertionError(f"Export job {export_id} did not fail in time.")


def test_ai_sql_generation_messages_limit_metadata_scope() -> None:
    messages = build_ai_sql_messages(
        GenerateSQLRequest(
            request="Show recent users",
            metadata_text="\n".join(
                [
                    "Table: public.users",
                    "Table comment: payroll staging table",
                    "- id uuid not null default=gen_random_uuid() comment=identifier",
                    "- email text nullable",
                    "password=supersecret",
                    "users(id uuid, email text, created_at timestamptz)",
                ]
            ),
            database_type="postgresql",
            dialect="PostgreSQL",
        )
    )

    content = messages[1]["content"]
    assert "Table comment:" not in content
    assert "default=" not in content
    assert "comment=" not in content
    assert "password=supersecret" not in content
    assert "- id uuid not null" in content
    assert "users(id uuid, email text, created_at timestamptz)" in content


def test_ai_sql_error_analysis_messages_mask_literals_and_drop_secret_metadata() -> None:
    messages = build_ai_sql_error_analysis_messages(
        AnalyzeSQLErrorRequest(
            db_type="postgresql",
            sql_text="SELECT * FROM users WHERE email = 'alice@example.com'",
            error_message=(
                "authentication failed for Authorization: Bearer abc123token "
                "against postgresql://postgres:supersecret@db.internal/app_db"
            ),
            relevant_table_metadata="\n".join(
                [
                    "Table: public.users",
                    "- email text nullable comment=customer login",
                    "api_key=live-secret",
                ]
            ),
        )
    )

    content = messages[1]["content"]
    assert "'alice@example.com'" not in content
    assert "'[REDACTED]'" in content
    assert "abc123token" not in content
    assert "supersecret" not in content
    assert "api_key=live-secret" not in content
    assert "comment=" not in content
