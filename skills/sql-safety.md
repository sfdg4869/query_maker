# Skill: SQL Safety

## Purpose

This skill defines how SQL validation must work in the AI DB Client project.

The MVP must allow only safe SELECT queries.

## Requirements

Allowed:
- SELECT
- WITH ... SELECT

Blocked:
- INSERT
- UPDATE
- DELETE
- DROP
- ALTER
- TRUNCATE
- CREATE
- GRANT
- REVOKE
- MERGE
- CALL
- EXEC
- EXECUTE
- COPY
- LOCK
- ANALYZE
- VACUUM

## Rules

1. SQL must be validated on the backend.
2. Frontend validation is not enough.
3. AI-generated SQL must also be validated before execution.
4. Multiple SQL statements must be blocked in MVP.
5. Semicolon-separated multiple statements must be blocked.
6. SQL comments should be handled carefully.
7. Default LIMIT 100 should be added if no LIMIT exists.
8. Maximum LIMIT should be 1000 in MVP.

## PostgreSQL Limit Rule

If the query is a SELECT query and does not contain LIMIT, append:

```sql
LIMIT 100
```
