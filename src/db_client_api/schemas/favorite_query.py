from datetime import datetime

from pydantic import BaseModel, Field

from db_client_api.schemas.connection import DatabaseType


class FavoriteQueryBase(BaseModel):
    profile_id: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=1, max_length=120)
    sql_text: str = Field(min_length=1)
    db_type: DatabaseType = "postgresql"


class FavoriteQueryCreateRequest(FavoriteQueryBase):
    pass


class FavoriteQueryUpdateRequest(FavoriteQueryBase):
    pass


class FavoriteQueryResponse(FavoriteQueryBase):
    id: int
    created_at: datetime
    updated_at: datetime


class FavoriteQueryListResponse(BaseModel):
    favorites: list[FavoriteQueryResponse]
