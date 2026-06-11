from db_client_api.schemas.ai import (
    AnalyzePlanRequest,
    AnalyzeSQLErrorRequest,
    GenerateSQLRequest,
    RecommendIndexesRequest,
)
from db_client_api.core.security import (
    sanitize_ai_metadata_text,
    sanitize_ai_text_block,
    sanitize_sql_for_ai,
    sanitize_text_for_ai,
)


def _dialect_hint(payload: GenerateSQLRequest) -> str:
    if payload.database_type == "oracle":
        return "- Use Oracle SQL syntax. Do not use LIMIT; use FETCH FIRST <n> ROWS ONLY when an explicit row cap is needed."
    return "- Use PostgreSQL SQL syntax. Use LIMIT <n> when an explicit row cap is needed."


def build_ai_sql_system_prompt(payload: GenerateSQLRequest) -> str:
    return f"""You generate SQL for a browser-based database client.

Rules:
- Return exactly one {payload.dialect} SELECT query.
- Only generate safe read-only SQL.
- Never generate INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, CREATE, GRANT, REVOKE, MERGE, CALL, EXEC, EXECUTE, COPY, LOCK, ANALYZE, or VACUUM.
- Never generate multiple statements.
- Never wrap SQL in markdown fences.
{_dialect_hint(payload)}
- Use only the provided table and column metadata. If the request is underspecified, make conservative assumptions and list them.
- The SQL will be reviewed by a human before execution.
- Output must match the JSON schema with the keys: sql, explanation, assumptions.
"""


def build_ai_sql_messages(payload: GenerateSQLRequest) -> list[dict[str, str]]:
    additional_instructions = (
        sanitize_text_for_ai(payload.additional_instructions, max_length=1500)
        if payload.additional_instructions
        else "None."
    )
    metadata_text = sanitize_ai_metadata_text(payload.metadata_text)
    request_text = sanitize_text_for_ai(payload.request, max_length=3000)

    user_prompt = f"""Database type: {payload.database_type}
SQL dialect: {payload.dialect}

Natural language request:
{request_text}

Relevant table and column metadata:
{metadata_text}

Additional instructions:
{additional_instructions}
"""

    return [
        {"role": "system", "content": build_ai_sql_system_prompt(payload)},
        {"role": "user", "content": user_prompt},
    ]


def build_ai_plan_analysis_system_prompt(payload: AnalyzePlanRequest) -> str:
    return f"""You analyze database execution plans for a browser-based database client.

Rules:
- Treat the result as advisory only.
- Never claim that a tuning action is guaranteed to help.
- Do not provide executable SQL, DDL, or migration commands.
- Do not output CREATE INDEX, ALTER TABLE, or any other command that a user could run directly.
- Explain possible performance risks in concise plain language.
- If the plan looks acceptable, say so clearly instead of inventing problems.
- Output must match the JSON schema with the keys: summary, detected_issues, tuning_suggestions, caution.
- The database type is {payload.db_type}.
"""


def build_ai_plan_analysis_messages(payload: AnalyzePlanRequest) -> list[dict[str, str]]:
    original_sql = sanitize_sql_for_ai(payload.original_sql)
    explain_plan_text = sanitize_ai_text_block(
        [payload.explain_plan_text],
        max_length=16000,
    )

    user_prompt = f"""Database type: {payload.db_type}

SQL reviewed by the user:
{original_sql}

Execution plan text:
{explain_plan_text}

Provide a brief analysis of likely bottlenecks, practical tuning ideas in prose, and a caution that this is reference-only guidance.
"""

    return [
        {"role": "system", "content": build_ai_plan_analysis_system_prompt(payload)},
        {"role": "user", "content": user_prompt},
    ]


def build_ai_index_recommendation_system_prompt(payload: RecommendIndexesRequest) -> str:
    return f"""You recommend database indexes for a browser-based database client.

Rules:
- Treat the result as advisory only.
- Never claim that an index is guaranteed to help.
- You may include candidate CREATE INDEX statements in recommended_indexes, but they are text suggestions only for manual review.
- Do not suggest executing any DDL automatically.
- Do not suggest INSERT, UPDATE, DELETE, MERGE, or any other write operation.
- Focus on index ideas that match the provided SQL, execution plan, table metadata, and existing indexes.
- If the current indexes already look reasonable, say so clearly and keep recommended_indexes empty or conservative.
- The caution must clearly say not to apply recommendations directly to a production database without testing and change review.
- Output must match the JSON schema with the keys: summary, recommended_indexes, reason, expected_benefit, risks, caution.
- The database type is {payload.db_type}.
"""


def build_ai_index_recommendation_messages(
    payload: RecommendIndexesRequest,
) -> list[dict[str, str]]:
    original_sql = sanitize_sql_for_ai(payload.original_sql)
    explain_plan_text = sanitize_ai_text_block(
        [payload.explain_plan_text],
        max_length=16000,
    )
    table_metadata = sanitize_ai_metadata_text(payload.table_metadata)
    existing_indexes = sanitize_ai_metadata_text(
        payload.existing_indexes,
        max_length=3000,
        max_lines=40,
    )

    user_prompt = f"""Database type: {payload.db_type}

SQL reviewed by the user:
{original_sql}

Execution plan text:
{explain_plan_text}

Relevant table metadata:
{table_metadata}

Existing indexes:
{existing_indexes}

Recommend candidate indexes for manual review only. The UI will display text suggestions and will never execute them automatically.
"""

    return [
        {"role": "system", "content": build_ai_index_recommendation_system_prompt(payload)},
        {"role": "user", "content": user_prompt},
    ]


def build_ai_sql_error_analysis_system_prompt(payload: AnalyzeSQLErrorRequest) -> str:
    return f"""You analyze SQL execution errors for a browser-based database client.

Rules:
- Treat the result as advisory only.
- Never claim a suggested fix is guaranteed to work.
- Do not provide executable DDL, migration commands, or any instruction that bypasses safety rules.
- Do not suggest or output INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, CREATE, GRANT, REVOKE, MERGE, CALL, EXEC, EXECUTE, COPY, LOCK, ANALYZE, or VACUUM.
- If you provide fixed_sql, it must be exactly one safe read-only SELECT query or WITH ... SELECT query.
- If you cannot infer a safe read-only correction, set fixed_sql to null.
- Keep suggested fixes focused on safe debugging steps, query corrections, naming checks, and read-only SQL rewrites.
- If the error already clearly explains the issue, say so instead of inventing hidden causes.
- Output must match the JSON schema with the keys: summary, possible_causes, suggested_fixes, fixed_sql, caution.
- The database type is {payload.db_type}.
"""


def build_ai_sql_error_analysis_messages(
    payload: AnalyzeSQLErrorRequest,
) -> list[dict[str, str]]:
    metadata_text = (
        sanitize_ai_metadata_text(
            payload.relevant_table_metadata,
            max_length=4000,
            max_lines=60,
        )
        if payload.relevant_table_metadata
        else "None provided."
    )
    sql_text = sanitize_sql_for_ai(payload.sql_text)
    error_message = sanitize_text_for_ai(payload.error_message, max_length=2000)

    user_prompt = f"""Database type: {payload.db_type}

SQL that the user attempted to run:
{sql_text}

Error message returned to the user:
{error_message}

Relevant table metadata:
{metadata_text}

Explain the likely cause in plain language, offer safe debugging ideas or query fixes for manual review, include fixed_sql only when a safe read-only correction is reasonably clear, and remind the user that any fix must be reviewed and run manually.
"""

    return [
        {"role": "system", "content": build_ai_sql_error_analysis_system_prompt(payload)},
        {"role": "user", "content": user_prompt},
    ]
