from pydantic import BaseModel, Field

from db_client_api.schemas.connection import DatabaseType


class GenerateSQLRequest(BaseModel):
    request: str = Field(min_length=1, max_length=4000)
    metadata_text: str = Field(min_length=1, max_length=20000)
    database_type: DatabaseType = "postgresql"
    dialect: str = Field(default="PostgreSQL", min_length=1, max_length=100)
    additional_instructions: str | None = Field(default=None, max_length=2000)


class GenerateSQLResponse(BaseModel):
    sql: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    assumptions: list[str] = Field(default_factory=list)


class AnalyzePlanRequest(BaseModel):
    db_type: DatabaseType = "postgresql"
    original_sql: str = Field(min_length=1, max_length=20000)
    explain_plan_text: str = Field(min_length=1, max_length=40000)


class AnalyzePlanResponse(BaseModel):
    summary: str = Field(min_length=1)
    detected_issues: list[str] = Field(default_factory=list)
    tuning_suggestions: list[str] = Field(default_factory=list)
    caution: str = Field(min_length=1)


class RecommendIndexesRequest(BaseModel):
    db_type: DatabaseType = "postgresql"
    original_sql: str = Field(min_length=1, max_length=20000)
    explain_plan_text: str = Field(min_length=1, max_length=40000)
    table_metadata: str = Field(min_length=1, max_length=40000)
    existing_indexes: str = Field(min_length=1, max_length=20000)


class RecommendIndexesResponse(BaseModel):
    summary: str = Field(min_length=1)
    recommended_indexes: list[str] = Field(default_factory=list)
    reason: str = Field(min_length=1)
    expected_benefit: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    caution: str = Field(min_length=1)


class AnalyzeSQLErrorRequest(BaseModel):
    db_type: DatabaseType = "postgresql"
    sql_text: str = Field(min_length=1, max_length=20000)
    error_message: str = Field(min_length=1, max_length=4000)
    relevant_table_metadata: str | None = Field(default=None, max_length=20000)


class AnalyzeSQLErrorResponse(BaseModel):
    summary: str = Field(min_length=1)
    possible_causes: list[str] = Field(default_factory=list)
    suggested_fixes: list[str] = Field(default_factory=list)
    fixed_sql: str | None = Field(default=None, max_length=20000)
    caution: str = Field(min_length=1)
