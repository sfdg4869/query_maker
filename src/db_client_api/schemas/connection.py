from typing import Literal

from pydantic import BaseModel, Field, SecretStr, field_validator


DatabaseType = Literal["postgresql", "oracle"]


class DatabaseConnectionRequest(BaseModel):
    profile_id: int | None = Field(default=None, ge=1)
    db_type: DatabaseType = "postgresql"
    name: str | None = Field(default=None, max_length=100)
    host: str = Field(min_length=1)
    port: int = Field(default=5432, ge=1, le=65535)
    database: str = Field(min_length=1)
    user: str = Field(min_length=1)
    password: SecretStr
    ssl: bool = False
    connect_timeout_seconds: float | None = Field(default=None, gt=0, le=60)
    command_timeout_seconds: float | None = Field(default=None, gt=0, le=120)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("password must not be empty")
        return value


class ConnectionTestResponse(BaseModel):
    ok: bool
    message: str


class ConnectionCreateResponse(BaseModel):
    connection_id: str
    profile_id: int | None = None
    db_type: DatabaseType
    name: str
    host: str
    port: int
    database: str
    user: str
    message: str
