from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


ExportJobStatus = Literal["pending", "running", "completed", "failed"]


class ExportCreateRequest(BaseModel):
    connection_id: str = Field(min_length=1)
    sql: str = Field(min_length=1)
    timeout_seconds: float | None = Field(default=None, gt=0, le=300)


class ExportJobResponse(BaseModel):
    export_id: str
    status: ExportJobStatus
    row_count: int = Field(ge=0)
    row_limit: int = Field(ge=1)
    limit_applied: bool = False
    file_name: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None
    download_url: str | None = None
