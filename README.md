# AI Web DB Client MVP

This repository contains an AI-assisted web DB client MVP with:

- FastAPI backend for safe PostgreSQL and Oracle access
- React + TypeScript + Vite frontend for connection setup, SQL editing, and result browsing
- OpenAI-backed SQL drafting that inserts SQL into the editor without executing it

## Features

- Connection test and pooled session creation for `postgresql` and `oracle`
- SQLite-backed connection profile storage for reusable non-secret connection settings
- SQLite-backed favorite query storage for reusable SQL snippets
- SQLite-backed query history for executed SQL attempts, including failed executions with masked SQL string literals
- `asyncpg` pool for PostgreSQL and `python-oracledb` async pool for Oracle
- Metadata APIs for table and column lookup
- Table row preview from the metadata browser with paged reads
- Table detail metadata lookup for columns, indexes, and constraints
- Table relation lookup for incoming and outgoing foreign-key references
- Safe execution plan lookup for PostgreSQL and Oracle
- AI-assisted execution-plan analysis for PostgreSQL and Oracle explain output
- AI-assisted index recommendations based on explain output and table metadata
- AI-assisted SQL error analysis for failed query executions
- CSV export for the rows currently displayed in the result grid
- Background CSV export jobs for larger validated SELECT results
- SELECT-only SQL validation on the backend
- Dangerous SQL blocking for write, DDL, and multi-statement input
- Automatic row cap injection
  - PostgreSQL: `LIMIT 100`
  - Oracle: `FETCH FIRST 100 ROWS ONLY`
- Manual query execution with result table rendering
- AI SQL generation that always requires manual review and manual execution

## Security Notes

- Connection profile passwords are never stored in SQLite or committed files.
- `OPENAI_API_KEY` must be supplied locally through `.env` or the runtime environment and must not be committed.
- Query history now stores a masked SQL snapshot for local review. String literal values are redacted before persistence.
- Error messages returned from DB drivers, query history, and export jobs are sanitized to mask obvious passwords, tokens, API keys, and DSN credentials.
- AI requests are limited to the minimum data needed for each feature:
  - `generate-sql`: natural-language request, sanitized table/column metadata, dialect
  - `analyze-plan`: sanitized SQL text, execution plan text, DB type
  - `recommend-indexes`: sanitized SQL text, execution plan text, sanitized table/index metadata, DB type
  - `analyze-sql-error`: sanitized SQL text, sanitized error text, sanitized relevant table metadata, DB type
- Selected-table AI metadata excludes table comments, column comments, and column default values.
- Do not paste passwords, tokens, connection strings, or sample row data into AI metadata fields.
- AI output is advisory only and is never executed automatically.

## Requirements

- Python 3.12+
- Node.js 20+
- Docker Engine or Docker Desktop with Docker Compose support for container-based local deployment
- PostgreSQL and/or Oracle reachable from the machine running the API

## Docker Setup

Use the repository root `.env` file for Docker Compose. Do not commit `.env`, and do not place real DB passwords or API keys in any Dockerfile.

```powershell
Copy-Item .env.example .env
```

Review and adjust these Docker-related variables in `.env`:

- `PROFILES_SQLITE_PATH=data/connection_profiles.sqlite3`
- `EXPORT_TEMP_DIR=exports`
- `CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173`
- `VITE_API_BASE_URL=http://127.0.0.1:8000`
- `OPENAI_API_KEY=...` only if AI features should be enabled

The included `docker-compose.yml` keeps local state in named volumes:

- `sqlite_data` stores the SQLite profile, favorites, and query-history file under `/app/data`
- `export_data` stores generated export files under `/app/exports`
- The frontend container receives only `VITE_API_BASE_URL`; backend secrets such as `OPENAI_API_KEY` stay in the backend environment only

Start the stack:

```powershell
docker compose up --build
```

Open:

- Frontend: `http://127.0.0.1:4173`
- Backend API: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`

Stop the stack:

```powershell
docker compose down
```

Remove containers and the persisted local volumes:

```powershell
docker compose down -v
```

## Backend Setup

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

If `py` is not available, use `python` instead.

The Oracle path uses `python-oracledb` Thin mode by default, so standard host/port/service-name connections do not require Oracle Client libraries.

Optional backend environment variables:

- `DEFAULT_SELECT_LIMIT=100`
- `MAX_SELECT_LIMIT=1000`
- `POSTGRES_CONNECT_TIMEOUT_SECONDS=5`
- `POSTGRES_COMMAND_TIMEOUT_SECONDS=10`
- `ORACLE_CONNECT_TIMEOUT_SECONDS=5`
- `ORACLE_CALL_TIMEOUT_SECONDS=10`
- `POOL_MIN_SIZE=1`
- `POOL_MAX_SIZE=5`
- `PROFILES_SQLITE_PATH=data/connection_profiles.sqlite3`
- `EXPORT_MAX_ROWS=100000`
- `EXPORT_RETENTION_SECONDS=3600`
- `EXPORT_TEMP_DIR=exports`
- `CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173`
- `VITE_API_BASE_URL=http://127.0.0.1:8000` for Docker frontend runtime injection
- `OPENAI_API_KEY=...`
- `OPENAI_MODEL=gpt-5-mini`
- `OPENAI_TIMEOUT_SECONDS=30`
- `OPENAI_BASE_URL=` for OpenAI-compatible endpoints

Security review document:

- [docs/security-review.md](docs/security-review.md)

## Run the Backend API

```powershell
python -m uvicorn db_client_api.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for Swagger UI.

## Backend Tests

```powershell
python -m pytest
```

## Frontend Setup

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npx playwright install chromium
```

Set `frontend/.env`:

- `VITE_API_BASE_URL=http://127.0.0.1:8000`

The `frontend/.env` file is for local Vite development only. Docker Compose uses the repository root `.env` file instead.

## QA Test Scenarios

- Full QA scenario document: [docs/test-scenarios.md](docs/test-scenarios.md)

## Run the Frontend

```powershell
cd frontend
npm run dev
```

Open `http://127.0.0.1:5173`.

## Frontend E2E Tests

Playwright E2E tests live under:

- `frontend/tests/e2e/mock`: mock-based tests that run without a real DB
- `frontend/tests/e2e/live`: live DB smoke tests gated by environment variables

Run the mock E2E suite:

```powershell
cd frontend
npm run test:e2e
```

Run the mock E2E suite with a visible browser:

```powershell
cd frontend
npm run test:e2e:headed
```

Open Playwright UI mode:

```powershell
cd frontend
npm run test:e2e:ui
```

Show the last Playwright HTML report:

```powershell
cd frontend
npm run test:e2e:report
```

The mock E2E suite intercepts frontend API calls and does not require:

- a running backend
- a real PostgreSQL instance
- a real Oracle instance

The live DB smoke suite requires:

- the frontend test server started by Playwright
- a backend API running at `http://127.0.0.1:8000`
- non-production test DB credentials passed through environment variables

Live DB environment variables:

- `PLAYWRIGHT_LIVE_DB_TYPE`
- `PLAYWRIGHT_LIVE_DB_HOST`
- `PLAYWRIGHT_LIVE_DB_PORT`
- `PLAYWRIGHT_LIVE_DB_NAME`
- `PLAYWRIGHT_LIVE_DB_USER`
- `PLAYWRIGHT_LIVE_DB_PASSWORD`

Run the live DB smoke suite:

```powershell
cd frontend
$env:PLAYWRIGHT_LIVE_DB_TYPE="postgresql"
$env:PLAYWRIGHT_LIVE_DB_HOST="127.0.0.1"
$env:PLAYWRIGHT_LIVE_DB_PORT="5432"
$env:PLAYWRIGHT_LIVE_DB_NAME="postgres"
$env:PLAYWRIGHT_LIVE_DB_USER="postgres"
$env:PLAYWRIGHT_LIVE_DB_PASSWORD="your-test-password"
npm run test:e2e:live
```

Do not use production DB credentials for E2E tests. Do not hard-code passwords or connection secrets in test files.

## Connection Payload Notes

- Set `db_type` to `postgresql` or `oracle`.
- For PostgreSQL, `database` means the database name.
- For Oracle, `database` means the service name such as `FREEPDB1`.
- Oracle default port is typically `1521`.
- Connection profiles store `profile_name`, `db_type`, `host`, `port`, `database_name`, `username`, and `ssl`.
- Favorite queries store `id`, `profile_id`, `title`, `sql_text`, `db_type`, `created_at`, and `updated_at`.
- Query history stores `id`, `profile_id`, `db_type`, `sql_text`, `executed_at`, `execution_ms`, `success`, `error_message`, and `row_count`.
- Connection profile passwords are never stored in SQLite or written to local files.
- Query history stores a masked SQL snapshot. String literal values are redacted before persistence.
- Query history error messages are sanitized before persistence and before API responses.
- Query history does not store passwords, hosts, usernames, database names, or other connection secrets.
- The same SQLite file is used for saved connection profiles, favorite queries, and query history.

Example PostgreSQL connection payload:

```json
{
  "db_type": "postgresql",
  "host": "127.0.0.1",
  "port": 5432,
  "database": "postgres",
  "user": "postgres",
  "password": "secret",
  "ssl": false
}
```

Example Oracle connection payload:

```json
{
  "db_type": "oracle",
  "host": "127.0.0.1",
  "port": 1521,
  "database": "FREEPDB1",
  "user": "system",
  "password": "secret",
  "ssl": false
}
```

## Main Endpoints

- `POST /connections/test`
- `POST /connections/create`
- `GET /profiles`
- `POST /profiles`
- `PUT /profiles/{profile_id}`
- `DELETE /profiles/{profile_id}`
- `GET /favorite-queries`
- `POST /favorite-queries`
- `PUT /favorite-queries/{favorite_id}`
- `DELETE /favorite-queries/{favorite_id}`
- `GET /query-history`
- `GET /query-history/{history_id}`
- `DELETE /query-history/{history_id}`
- `POST /exports`
- `GET /exports/{export_id}`
- `GET /exports/{export_id}/download`
- `GET /metadata/tables?connection_id=...`
- `GET /metadata/tables/{table_name}/columns?connection_id=...`
- `POST /metadata/table-preview`
- `POST /metadata/table-detail`
- `POST /metadata/table-relations`
- `POST /query/validate`
- `POST /query/explain`
- `POST /query/execute`
- `POST /ai/generate-sql`
- `POST /ai/analyze-plan`
- `POST /ai/recommend-indexes`
- `POST /ai/analyze-sql-error`

## Safety Rules

- Only `SELECT` and `WITH ... SELECT` are allowed.
- `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE`, `GRANT`, `REVOKE`, `MERGE`, `CALL`, `EXEC`, and `EXECUTE` are blocked.
- Multiple SQL statements are blocked.
- AI-generated SQL is validated before being returned and is never executed automatically.
- Table preview is read-only and does not allow INSERT, UPDATE, DELETE, or other write operations.
- Table detail metadata lookup is read-only and does not allow schema changes or DDL execution.
- Table relation lookup is read-only and does not allow schema changes or DDL execution.
- Table preview validates `schema_name` and `table_name` as safe SQL identifiers before building the preview query.
- Table detail metadata lookup validates `schema_name` and `table_name` as safe SQL identifiers before querying system catalogs.
- Table relation lookup validates `schema_name` and `table_name` as safe SQL identifiers before querying system catalogs.
- PostgreSQL table preview uses `LIMIT` and `OFFSET`; Oracle table preview uses `OFFSET ... ROWS FETCH NEXT ... ROWS ONLY`.
- Execution plan lookup uses the same backend SQL safety validator as normal query execution.
- Background CSV export jobs also use the same backend SQL safety validator and allow only safe `SELECT` or `WITH ... SELECT` input.
- Background CSV export jobs apply a default export cap of `100000` rows and block any explicit limit above that cap.
- Export files contain query result data only and never include passwords, hosts, usernames, or other connection secrets.
- `EXPLAIN ANALYZE` is intentionally not supported in this MVP.
- AI execution-plan analysis is advisory only and never runs SQL, DDL, or index-creation statements automatically.
- AI index recommendations are advisory only, shown as text only, and never executed automatically.
- Any AI-suggested CREATE INDEX statement must be reviewed, tested, and approved manually before any non-MVP change process.
- AI SQL error analysis is advisory only and never runs SQL or bypasses the existing backend safety rules.
- Any AI-suggested replacement SQL is validated on the backend before it is returned to the UI.
- Any AI suggestion such as indexing or SQL rewrites must be reviewed and applied manually outside this MVP.
- Any AI-suggested SQL fix must be reviewed by the user and executed manually.
- Query history is written only for queries that reach the actual database execution step.
- AI-generated SQL that is inserted into the editor but never executed is not added to query history.

## Typical Flow

1. Start the backend API.
2. Start the frontend.
3. Fill in the connection form and choose `postgresql` or `oracle`.
4. Optionally click `Save profile` to store the non-secret connection settings in SQLite.
5. Select a saved profile later to auto-fill the form, then enter the password manually for that session.
6. Test a PostgreSQL or Oracle connection.
7. Create a pooled session and keep the returned `connection_id`.
8. Generate SQL from the AI panel or write SQL manually.
9. Review the SQL in the editor.
10. Optionally save the current SQL as a favorite for later reuse; loading a favorite fills the editor only and never runs it.
11. Click a table in the Tables panel to preview its rows in the result grid, using the current page and page size.
12. Review the same table's detail tabs for columns, indexes, primary keys, foreign keys, and relations.
13. Use the `Relations` tab to inspect which tables this table references and which tables reference it.
14. Click Explain to inspect the validated execution plan without running `EXPLAIN ANALYZE`.
15. If an explain result is available, click Analyze Plan to get reference-only AI feedback.
16. If you want advisory indexing ideas, click Recommend Index to review text-only recommendations based on the current plan and any available table metadata.
17. Use `Export CSV` to download only the rows currently visible in the result grid, without running another query.
18. Use `Export All` to create a background CSV export job for the most recently executed safe query, up to the backend export cap.
19. Wait for the export status to move through `pending`, `running`, and then `completed` or `failed`.
20. Download the generated CSV only after the export job completes.
21. Click Execute manually to run the validated SELECT query.
22. If execution fails, use `Analyze Error` to get reference-only AI guidance about the returned error message and an optional validator-approved replacement SQL.
23. Review the Query History panel to reload prior SQL, inspect failures, or delete old history entries.

## Connection Profiles in the UI

- Use the `Saved profiles` dropdown to switch between stored PostgreSQL and Oracle connection settings.
- `Save profile` creates a new profile from the current form values.
- `Update profile` overwrites the selected profile with the current form values.
- `Delete profile` removes the selected profile from SQLite.
- After loading a profile, enter the password again before `Test connection` or `Create pooled session`.

## Query History in the UI

- The Query History panel lists executed SQL attempts in reverse chronological order.
- Clicking a history entry loads its SQL back into the SQL editor.
- Successful and failed executions are both recorded after backend safety validation passes and the database execution step begins.
- Unsafe SQL blocked before execution is not written to history.
- `Delete` removes a single history entry from SQLite without affecting saved connection profiles.

## Favorite Queries in the UI

- Enter a title in the SQL Editor area, then click `Save Favorite` to store the current SQL text in SQLite.
- Select an existing favorite first, then click `Update Favorite` to overwrite it with the current editor contents.
- Clicking a favorite in the Favorite Queries panel loads its SQL into the editor without executing it.
- Saved favorites still go through the existing backend SQL Safety Validator when you later click `Execute SELECT` or `Explain`.
- `Delete` removes a saved favorite from SQLite.

## Table Preview in the UI

- The Tables panel loads the current schema tables after a pooled session is created.
- Clicking a table requests a read-only preview and displays the rows in the main result grid.
- Preview requests send `profile_id`, `db_type`, `schema_name`, `table_name`, `page`, and `page_size`, and the frontend also includes the active `connection_id` for the current pooled session.
- The default preview page size is `100`, and the maximum allowed page size is `1000`.
- Preview requests are not written to Query History.

## Table Detail Metadata in the UI

- The Tables panel also loads detailed metadata for the selected table.
- Detail requests send `profile_id`, `db_type`, `schema_name`, and `table_name`, and the frontend also includes the active `connection_id` for the current pooled session.
- The detail tabs are `Columns`, `Indexes`, `Constraints`, and `Relations`.
- Column detail includes `data_type`, nullable status, optional `column_default`, and optional comments when the database exposes them.
- Constraint detail includes primary keys and foreign keys.
- Index detail is read-only metadata only; this MVP does not add any DDL action such as `CREATE INDEX`.

## Table Relations in the UI

- The `Relations` tab calls `POST /metadata/table-relations` for the selected table.
- Requests send `profile_id`, `db_type`, `schema_name`, and `table_name`, and the frontend also includes the active `connection_id` for the current pooled session.
- The response separates `referenced_tables` and `referencing_tables`.
- Each relation includes the related table, the constraint name, `foreign_key_columns`, and `referenced_columns`.
- The UI shows a simple graph-like layout with the selected table in the center and incoming or outgoing related tables on each side.
- Relation lookup is read-only metadata only; this MVP does not add any schema-editing or DDL action.

## CSV Export in the UI

- The result grid includes an `Export CSV` button.
- Export is generated entirely in the frontend from the rows currently displayed on screen.
- The CSV first row contains the column names.
- The download uses UTF-8 with BOM so Korean text opens cleanly in spreadsheet tools.
- The default filename format is `query_result_YYYYMMDD_HHMMSS.csv`.
- This MVP does not implement full large-result export and does not run an additional database query for export.

## Background CSV Export in the UI

- The result grid also includes an `Export All` button for the most recently executed query result.
- `Export All` sends the last successfully executed SQL to `POST /exports`, not the currently edited but unexecuted SQL text.
- The backend validates the export SQL with the same SELECT-only safety validator used for normal execution.
- Export jobs move through `pending`, `running`, `completed`, or `failed`.
- When the job completes, the UI enables `Download Export` and the backend serves the generated CSV from the server temp directory.
- Export files are generated with UTF-8 BOM for spreadsheet compatibility.
- The backend default export cap is `100000` rows, and larger explicit limits are blocked.
- Old export files are cleaned up automatically after the configured retention window.
- Export jobs are read-only and never include connection secrets in the CSV output.

## Explain Plans in the UI

- The SQL Editor toolbar includes an `Explain` button next to `Execute SELECT`.
- Explain requests pass through the same SELECT-only validator before the backend asks the database for a plan.
- PostgreSQL uses `EXPLAIN <SQL>`.
- Oracle uses `EXPLAIN PLAN FOR <SQL>` followed by `DBMS_XPLAN.DISPLAY`.
- Explain results appear in a dedicated panel and are not added to query history.

## AI Plan Analysis in the UI

- The `Analyze Plan` button is enabled only after the Explain panel has a result.
- The backend sends `db_type`, sanitized explained SQL text, and explain output to the AI model for structured analysis.
- The AI response includes `summary`, `detected_issues`, `tuning_suggestions`, and `caution`.
- The analysis panel is reference-only guidance for manual review.
- Suggested rewrites, indexes, or other tuning ideas are never executed automatically.
- `CREATE INDEX` or other DDL suggestions must not be run automatically in this MVP.

## AI Index Recommendation in the UI

- The `Recommend Index` button is enabled only after the Explain panel has a result.
- The backend sends `db_type`, sanitized explained SQL text, explain output, sanitized `table_metadata`, and sanitized `existing_indexes` to the AI model.
- When detailed table metadata is available from the Tables panel, the frontend includes the currently selected table metadata and current index list only.
- The AI response includes `summary`, `recommended_indexes`, `reason`, `expected_benefit`, `risks`, and `caution`.
- Any recommended `CREATE INDEX` statement is displayed as text only for manual review.
- The application never executes recommended indexes automatically and does not add any DDL execution feature.
- Do not apply AI index recommendations directly to a production database without testing, review, and change approval.

## AI SQL Error Analysis in the UI

- When `Execute SELECT` fails, the UI shows an `Analyze Error` action for the latest failed execution.
- The backend sends `db_type`, sanitized failed `sql_text`, sanitized `error_message`, and optional sanitized table metadata to the AI model.
- The AI response includes `summary`, `possible_causes`, `suggested_fixes`, optional validator-approved `fixed_sql`, and `caution`.
- The analysis is reference-only guidance for manual debugging.
- If a safe replacement SQL is available, `Apply Suggested SQL` copies it into the editor without executing it.
- Any `fixed_sql` returned by the backend has already passed the same SELECT-only safety validator family and will still be validated again if you later click `Execute SELECT`.
- Any AI-suggested SQL fix must be reviewed by the user and executed manually.
