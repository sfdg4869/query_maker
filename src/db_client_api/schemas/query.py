from typing import Any

from pydantic import BaseModel, Field

from db_client_api.schemas.connection import DatabaseType


class QueryValidationRequest(BaseModel):
    sql: str = Field(min_length=1)
    db_type: DatabaseType = "postgresql"


class QueryValidationResponse(BaseModel):
    is_safe: bool
    normalized_sql: str | None = None
    limit_applied: bool = False
    row_limit: int | None = None
    errors: list[str] = Field(default_factory=list)


class QueryExecutionRequest(BaseModel):
    connection_id: str = Field(min_length=1)
    sql: str = Field(min_length=1)
    timeout_seconds: float | None = Field(default=None, gt=0, le=120)


class QueryExecutionResponse(BaseModel):
    executed_sql: str
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    limit_applied: bool


class QueryExplainRequest(BaseModel):
    connection_id: str = Field(min_length=1)
    sql: str = Field(min_length=1)
    timeout_seconds: float | None = Field(default=None, gt=0, le=120)


class QueryExplainResponse(BaseModel):
    explained_sql: str
    plan_lines: list[str]
    limit_applied: bool
