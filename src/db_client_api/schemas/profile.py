from datetime import datetime

from pydantic import BaseModel, Field

from db_client_api.schemas.connection import DatabaseType


class ConnectionProfileBase(BaseModel):
    profile_name: str = Field(min_length=1, max_length=100)
    db_type: DatabaseType = "postgresql"
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    database_name: str = Field(min_length=1, max_length=200)
    username: str = Field(min_length=1, max_length=100)
    ssl: bool = False


class ConnectionProfileCreateRequest(ConnectionProfileBase):
    pass


class ConnectionProfileUpdateRequest(ConnectionProfileBase):
    pass


class ConnectionProfileResponse(ConnectionProfileBase):
    profile_id: int
    created_at: datetime
    updated_at: datetime


class ConnectionProfileListResponse(BaseModel):
    profiles: list[ConnectionProfileResponse]
