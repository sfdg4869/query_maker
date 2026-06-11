# AGENTS.md

## Project Overview

This project is an AI-powered web-based database client.

The goal is to build a lightweight browser-based DB client similar to a simplified DBeaver, with AI-assisted SQL generation and SQL analysis features.

Initial MVP scope:
- Web-based UI
- FastAPI backend
- React frontend
- PostgreSQL support first
- Oracle support later
- SELECT-only query execution
- AI-generated SQL preview
- Query result grid
- Metadata browsing for schemas, tables, and columns

This project must prioritize:
1. Safety
2. Speed
3. Clear architecture
4. Maintainability
5. Step-by-step implementation

---

## Tech Stack

Backend:
- Python 3.12+
- FastAPI
- asyncpg for PostgreSQL
- python-dotenv
- pydantic
- pytest

Frontend:
- React
- TypeScript
- Vite
- Monaco Editor for SQL editing
- AG Grid or TanStack Table for result grid

AI:
- OpenAI API or compatible LLM API
- AI must only generate SQL
- AI-generated SQL must not be executed automatically

Future DB support:
- Oracle using python-oracledb
- MySQL
- MSSQL

---

## Development Rules

Do not implement everything at once.

Work in small, reviewable steps.

For every task:
1. Explain what will be changed.
2. Modify only the necessary files.
3. Keep the code simple.
4. Add tests when possible.
5. Update README when setup or usage changes.

---

## Security Rules

This tool must be safe by default.

Initial version must allow only SELECT queries.

Block the following SQL operations:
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

AI-generated SQL must never be executed automatically.

The backend must validate SQL before execution.

Do not trust frontend validation only.

Database credentials must not be committed.

Use `.env` or runtime input for secrets.

Add a default row limit to queries that do not include a limit.

For PostgreSQL:
- Use LIMIT 100 by default.

For Oracle later:
- Use FETCH FIRST 100 ROWS ONLY by default.

---

## Performance Rules

Use connection pooling.

Do not open a new database connection for every query.

Do not fetch unlimited result sets.

Default query result size:
- 100 rows

Maximum query result size for MVP:
- 1000 rows

Metadata such as table list and column list may be cached.

Frontend grids must avoid rendering huge result sets at once.

Long-running queries must have a timeout.

---

## Backend API Guidelines

Use REST APIs for MVP.

Required APIs:
- POST /connections/test
- POST /connections/create
- GET /metadata/tables
- GET /metadata/tables/{table_name}/columns
- POST /query/validate
- POST /query/execute
- POST /ai/generate-sql

Return clear error messages.

Never return raw stack traces to the frontend.

---

## Frontend Guidelines

The UI should be simple and practical.

Required screens/components:
- DB connection form
- Schema/table tree
- SQL editor
- AI prompt input
- Query result grid
- Error message area
- Query history panel later

AI-generated SQL should be inserted into the SQL editor, not executed.

The user must click Execute manually.

---

## Testing Rules

Backend tests should cover:
- SQL safety validation
- SELECT query detection
- Dangerous SQL blocking
- Limit injection
- Metadata query functions

Frontend tests are optional in the early MVP.

---

## Coding Style

Prefer readable code over clever code.

Use type hints in Python.

Use TypeScript types in frontend.

Keep functions small.

Separate responsibilities:
- DB connection logic
- SQL validation logic
- AI prompt building
- Query execution
- API schemas

---

## Do Not Do

Do not add write-query execution in the MVP.

Do not store plain text DB passwords unless explicitly designed securely.

Do not execute AI SQL automatically.

Do not build ERD, data editing, SSH tunneling, or import/export in the first MVP.

Do not over-engineer with Kubernetes, Redis, Celery, or microservices in the first version.