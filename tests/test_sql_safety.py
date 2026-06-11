import pytest

from db_client_api.services.sql_safety import SQLValidationError, validate_select_sql


@pytest.mark.parametrize(
    ("sql", "expected_keyword"),
    [
        ("INSERT INTO customers(id) VALUES (1)", "INSERT"),
        ("UPDATE customers SET email = 'x@example.com'", "UPDATE"),
        ("DELETE FROM customers", "DELETE"),
        ("DROP TABLE customers", "DROP"),
        ("ALTER TABLE customers ADD COLUMN active boolean", "ALTER"),
        ("TRUNCATE TABLE customers", "TRUNCATE"),
        ("CREATE TABLE customers(id int)", "CREATE"),
        ("GRANT SELECT ON customers TO analyst", "GRANT"),
        ("REVOKE SELECT ON customers FROM analyst", "REVOKE"),
        ("MERGE INTO customers c USING incoming i ON c.id = i.id", "MERGE"),
        ("CALL refresh_customer_cache()", "CALL"),
        ("EXEC refresh_customer_cache", "EXEC"),
        ("EXECUTE refresh_customer_cache", "EXECUTE"),
    ],
)
@pytest.mark.parametrize("db_type", ["postgresql", "oracle"])
def test_validate_select_sql_blocks_requested_dangerous_keywords(
    sql: str,
    expected_keyword: str,
    db_type: str,
) -> None:
    with pytest.raises(SQLValidationError) as exc_info:
        validate_select_sql(sql, db_type=db_type)

    assert f"Blocked SQL keyword(s): {expected_keyword}" in exc_info.value.errors


def test_validate_select_sql_adds_default_limit_for_postgresql() -> None:
    validated = validate_select_sql("SELECT * FROM customers", db_type="postgresql")

    assert validated.normalized_sql == "SELECT * FROM customers LIMIT 100"
    assert validated.limit_applied is True
    assert validated.row_limit == 100


def test_validate_select_sql_adds_default_fetch_for_oracle() -> None:
    validated = validate_select_sql("SELECT * FROM customers", db_type="oracle")

    assert validated.normalized_sql == "SELECT * FROM customers FETCH FIRST 100 ROWS ONLY"
    assert validated.limit_applied is True
    assert validated.row_limit == 100


def test_validate_select_sql_inserts_limit_before_offset_for_postgresql() -> None:
    validated = validate_select_sql("SELECT * FROM customers OFFSET 20", db_type="postgresql")

    assert validated.normalized_sql == "SELECT * FROM customers LIMIT 100 OFFSET 20"
    assert validated.limit_applied is True


def test_validate_select_sql_preserves_existing_limit_for_postgresql() -> None:
    validated = validate_select_sql("SELECT * FROM customers LIMIT 25", db_type="postgresql")

    assert validated.normalized_sql == "SELECT * FROM customers LIMIT 25"
    assert validated.limit_applied is False
    assert validated.row_limit == 25


def test_validate_select_sql_preserves_existing_fetch_for_oracle() -> None:
    validated = validate_select_sql(
        "SELECT * FROM customers FETCH FIRST 25 ROWS ONLY",
        db_type="oracle",
    )

    assert validated.normalized_sql == "SELECT * FROM customers FETCH FIRST 25 ROWS ONLY"
    assert validated.limit_applied is False
    assert validated.row_limit == 25


def test_validate_select_sql_rejects_high_limit_for_postgresql() -> None:
    with pytest.raises(SQLValidationError) as exc_info:
        validate_select_sql("SELECT * FROM customers LIMIT 5000", db_type="postgresql")

    assert exc_info.value.errors == ["LIMIT must be less than or equal to 1000."]


def test_validate_select_sql_rejects_high_fetch_for_oracle() -> None:
    with pytest.raises(SQLValidationError) as exc_info:
        validate_select_sql(
            "SELECT * FROM customers FETCH FIRST 5000 ROWS ONLY",
            db_type="oracle",
        )

    assert exc_info.value.errors == ["FETCH size must be less than or equal to 1000."]


def test_validate_select_sql_rejects_limit_for_oracle() -> None:
    with pytest.raises(SQLValidationError) as exc_info:
        validate_select_sql("SELECT * FROM customers LIMIT 10", db_type="oracle")

    assert exc_info.value.errors == [
        "Oracle queries must use FETCH FIRST <n> ROWS ONLY instead of LIMIT."
    ]


def test_validate_select_sql_blocks_dangerous_cte() -> None:
    with pytest.raises(SQLValidationError) as exc_info:
        validate_select_sql(
            "WITH deleted AS (DELETE FROM customers RETURNING id) SELECT * FROM deleted",
            db_type="postgresql",
        )

    assert "Blocked SQL keyword(s): DELETE" in exc_info.value.errors


def test_validate_select_sql_blocks_select_into() -> None:
    with pytest.raises(SQLValidationError) as exc_info:
        validate_select_sql("SELECT * INTO backup_customers FROM customers", db_type="postgresql")

    assert "SELECT INTO is not allowed." in exc_info.value.errors


@pytest.mark.parametrize("db_type", ["postgresql", "oracle"])
def test_validate_select_sql_blocks_multiple_statements(db_type: str) -> None:
    with pytest.raises(SQLValidationError) as exc_info:
        validate_select_sql("SELECT * FROM customers; SELECT * FROM orders", db_type=db_type)

    assert exc_info.value.errors == ["Multiple SQL statements are not allowed."]


@pytest.mark.parametrize(
    ("db_type", "expected_suffix"),
    [("postgresql", "LIMIT 100"), ("oracle", "FETCH FIRST 100 ROWS ONLY")],
)
def test_validate_select_sql_allows_single_statement_with_trailing_semicolon(
    db_type: str,
    expected_suffix: str,
) -> None:
    validated = validate_select_sql("SELECT * FROM customers;", db_type=db_type)

    assert validated.normalized_sql.endswith(expected_suffix)
    assert validated.limit_applied is True


@pytest.mark.parametrize("db_type", ["postgresql", "oracle"])
def test_validate_select_sql_ignores_keywords_in_comments_and_string_literals(db_type: str) -> None:
    validated = validate_select_sql(
        "SELECT 'drop table customers' AS note FROM customers -- delete should not trigger",
        db_type=db_type,
    )

    assert validated.limit_applied is True


def test_validate_select_sql_blocks_lock_analyze_and_vacuum() -> None:
    for sql, keyword in [
        ("LOCK TABLE customers IN ACCESS EXCLUSIVE MODE", "LOCK"),
        ("ANALYZE customers", "ANALYZE"),
        ("VACUUM customers", "VACUUM"),
    ]:
        with pytest.raises(SQLValidationError) as exc_info:
            validate_select_sql(sql, db_type="postgresql")

        assert f"Blocked SQL keyword(s): {keyword}" in exc_info.value.errors
