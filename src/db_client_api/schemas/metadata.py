from typing import Any

from pydantic import BaseModel, Field

from db_client_api.schemas.connection import DatabaseType


class TableListItem(BaseModel):
    schema_name: str
    table_name: str


class TableListResponse(BaseModel):
    tables: list[str] = Field(default_factory=list)
    items: list[TableListItem] = Field(default_factory=list)


class ColumnMetadata(BaseModel):
    name: str
    data_type: str
    nullable: bool


class ColumnListResponse(BaseModel):
    table_name: str
    columns: list[ColumnMetadata] = Field(default_factory=list)


class TableDetailColumnMetadata(BaseModel):
    name: str
    data_type: str
    nullable: bool
    column_default: str | None = None
    comment: str | None = None


class TablePrimaryKeyMetadata(BaseModel):
    name: str
    columns: list[str] = Field(default_factory=list)


class TableForeignKeyMetadata(BaseModel):
    name: str
    columns: list[str] = Field(default_factory=list)
    referenced_schema_name: str
    referenced_table_name: str
    referenced_columns: list[str] = Field(default_factory=list)


class TableIndexMetadata(BaseModel):
    name: str
    columns: list[str] = Field(default_factory=list)
    unique: bool
    primary: bool = False


class TableRelationMetadata(BaseModel):
    schema_name: str
    table_name: str
    constraint_name: str
    foreign_key_columns: list[str] = Field(default_factory=list)
    referenced_columns: list[str] = Field(default_factory=list)


class TablePreviewRequest(BaseModel):
    connection_id: str | None = Field(default=None, min_length=1)
    profile_id: int | None = Field(default=None, ge=1)
    db_type: DatabaseType = "postgresql"
    schema_name: str = Field(min_length=1, max_length=128)
    table_name: str = Field(min_length=1, max_length=128)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=100, ge=1, le=1000)


class TablePreviewResponse(BaseModel):
    schema_name: str
    table_name: str
    page: int
    page_size: int
    row_count: int
    columns: list[str]
    rows: list[dict[str, Any]]


class TableDetailRequest(BaseModel):
    connection_id: str | None = Field(default=None, min_length=1)
    profile_id: int | None = Field(default=None, ge=1)
    db_type: DatabaseType = "postgresql"
    schema_name: str = Field(min_length=1, max_length=128)
    table_name: str = Field(min_length=1, max_length=128)


class TableDetailResponse(BaseModel):
    schema_name: str
    table_name: str
    table_comment: str | None = None
    columns: list[TableDetailColumnMetadata] = Field(default_factory=list)
    primary_keys: list[TablePrimaryKeyMetadata] = Field(default_factory=list)
    foreign_keys: list[TableForeignKeyMetadata] = Field(default_factory=list)
    indexes: list[TableIndexMetadata] = Field(default_factory=list)


class TableRelationsRequest(BaseModel):
    connection_id: str | None = Field(default=None, min_length=1)
    profile_id: int | None = Field(default=None, ge=1)
    db_type: DatabaseType = "postgresql"
    schema_name: str = Field(min_length=1, max_length=128)
    table_name: str = Field(min_length=1, max_length=128)


class TableRelationsResponse(BaseModel):
    schema_name: str
    table_name: str
    referenced_tables: list[TableRelationMetadata] = Field(default_factory=list)
    referencing_tables: list[TableRelationMetadata] = Field(default_factory=list)
