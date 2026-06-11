from datetime import datetime

from pydantic import BaseModel, Field

from db_client_api.schemas.connection import DatabaseType


class QueryHistoryEntryResponse(BaseModel):
    id: int
    profile_id: int | None = None
    db_type: DatabaseType
    sql_text: str
    executed_at: datetime
    execution_ms: int = Field(ge=0)
    success: bool
    error_message: str | None = None
    row_count: int = Field(ge=0)


class QueryHistoryListResponse(BaseModel):
    history: list[QueryHistoryEntryResponse]
