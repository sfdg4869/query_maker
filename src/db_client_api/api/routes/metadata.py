from fastapi import APIRouter, Depends, HTTPException, Query, status

from db_client_api.api.dependencies import get_pool_manager
from db_client_api.db.pool import ConnectionNotFoundError, PoolManager, StoredPoolInfo
from db_client_api.schemas.metadata import (
    ColumnListResponse,
    ColumnMetadata,
    TableDetailColumnMetadata,
    TableDetailRequest,
    TableDetailResponse,
    TableForeignKeyMetadata,
    TableIndexMetadata,
    TablePrimaryKeyMetadata,
    TableRelationMetadata,
    TableRelationsRequest,
    TableRelationsResponse,
    TableListItem,
    TableListResponse,
    TablePreviewRequest,
    TablePreviewResponse,
)
from db_client_api.services.metadata_service import (
    MetadataLookupError,
    get_table_relations,
    get_table_detail,
    list_columns,
    list_tables,
    preview_table,
)

router = APIRouter(prefix="/metadata", tags=["metadata"])


def _resolve_metadata_pool(
    pool_manager: PoolManager,
    payload: TablePreviewRequest | TableDetailRequest | TableRelationsRequest,
) -> StoredPoolInfo:
    if payload.connection_id:
        stored_pool = pool_manager.get_pool_info(payload.connection_id)
    elif payload.profile_id is not None:
        stored_pool = pool_manager.get_pool_info_by_profile(payload.profile_id, payload.db_type)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide connection_id or profile_id for table metadata lookup.",
        )

    if stored_pool.db_type != payload.db_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The requested db_type does not match the active pooled connection.",
        )

    if payload.profile_id is not None and stored_pool.profile_id != payload.profile_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The requested profile_id does not match the active pooled connection.",
        )

    return stored_pool


@router.get("/tables", response_model=TableListResponse)
async def get_tables(
    connection_id: str = Query(min_length=1),
    pool_manager: PoolManager = Depends(get_pool_manager),
) -> TableListResponse:
    try:
        tables = await list_tables(pool_manager, connection_id)
    except ConnectionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except MetadataLookupError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return TableListResponse(
        tables=[table.table_name for table in tables],
        items=[
            TableListItem(schema_name=table.schema_name, table_name=table.table_name)
            for table in tables
        ],
    )


@router.get("/tables/{table_name}/columns", response_model=ColumnListResponse)
async def get_columns(
    table_name: str,
    connection_id: str = Query(min_length=1),
    pool_manager: PoolManager = Depends(get_pool_manager),
) -> ColumnListResponse:
    try:
        columns = await list_columns(pool_manager, connection_id, table_name)
    except ConnectionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except MetadataLookupError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return ColumnListResponse(
        table_name=table_name,
        columns=[
            ColumnMetadata(name=column.name, data_type=column.data_type, nullable=column.nullable)
            for column in columns
        ],
    )


@router.post("/table-preview", response_model=TablePreviewResponse)
async def preview_table_data(
    payload: TablePreviewRequest,
    pool_manager: PoolManager = Depends(get_pool_manager),
) -> TablePreviewResponse:
    try:
        stored_pool = _resolve_metadata_pool(pool_manager, payload)
    except ConnectionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    try:
        preview_result = await preview_table(
            stored_pool=stored_pool,
            schema_name=payload.schema_name,
            table_name=payload.table_name,
            page=payload.page,
            page_size=payload.page_size,
        )
    except MetadataLookupError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return TablePreviewResponse(
        schema_name=payload.schema_name,
        table_name=payload.table_name,
        page=payload.page,
        page_size=payload.page_size,
        row_count=len(preview_result.rows),
        columns=preview_result.columns,
        rows=preview_result.rows,
    )


@router.post("/table-detail", response_model=TableDetailResponse)
async def get_table_detail_metadata(
    payload: TableDetailRequest,
    pool_manager: PoolManager = Depends(get_pool_manager),
) -> TableDetailResponse:
    try:
        stored_pool = _resolve_metadata_pool(pool_manager, payload)
    except ConnectionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    try:
        detail_result = await get_table_detail(
            stored_pool=stored_pool,
            schema_name=payload.schema_name,
            table_name=payload.table_name,
        )
    except MetadataLookupError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return TableDetailResponse(
        schema_name=payload.schema_name,
        table_name=payload.table_name,
        table_comment=detail_result.table_comment,
        columns=[
            TableDetailColumnMetadata(
                name=column.name,
                data_type=column.data_type,
                nullable=column.nullable,
                column_default=column.column_default,
                comment=column.comment,
            )
            for column in detail_result.columns
        ],
        primary_keys=[
            TablePrimaryKeyMetadata(name=primary_key.name, columns=primary_key.columns)
            for primary_key in detail_result.primary_keys
        ],
        foreign_keys=[
            TableForeignKeyMetadata(
                name=foreign_key.name,
                columns=foreign_key.columns,
                referenced_schema_name=foreign_key.referenced_schema_name,
                referenced_table_name=foreign_key.referenced_table_name,
                referenced_columns=foreign_key.referenced_columns,
            )
            for foreign_key in detail_result.foreign_keys
        ],
        indexes=[
            TableIndexMetadata(
                name=index.name,
                columns=index.columns,
                unique=index.unique,
                primary=index.primary,
            )
            for index in detail_result.indexes
        ],
    )


@router.post("/table-relations", response_model=TableRelationsResponse)
async def get_table_relations_metadata(
    payload: TableRelationsRequest,
    pool_manager: PoolManager = Depends(get_pool_manager),
) -> TableRelationsResponse:
    try:
        stored_pool = _resolve_metadata_pool(pool_manager, payload)
    except ConnectionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    try:
        relations_result = await get_table_relations(
            stored_pool=stored_pool,
            schema_name=payload.schema_name,
            table_name=payload.table_name,
        )
    except MetadataLookupError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return TableRelationsResponse(
        schema_name=payload.schema_name,
        table_name=payload.table_name,
        referenced_tables=[
            TableRelationMetadata(
                schema_name=relation.schema_name,
                table_name=relation.table_name,
                constraint_name=relation.constraint_name,
                foreign_key_columns=relation.foreign_key_columns,
                referenced_columns=relation.referenced_columns,
            )
            for relation in relations_result.referenced_tables
        ],
        referencing_tables=[
            TableRelationMetadata(
                schema_name=relation.schema_name,
                table_name=relation.table_name,
                constraint_name=relation.constraint_name,
                foreign_key_columns=relation.foreign_key_columns,
                referenced_columns=relation.referenced_columns,
            )
            for relation in relations_result.referencing_tables
        ],
    )
