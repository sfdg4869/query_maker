from fastapi import APIRouter, Depends, HTTPException, status

from db_client_api.api.dependencies import get_pool_manager
from db_client_api.db.pool import DatabaseConnectionError, PoolManager
from db_client_api.schemas.connection import (
    DatabaseConnectionRequest,
    ConnectionCreateResponse,
    ConnectionTestResponse,
)

router = APIRouter(prefix="/connections", tags=["connections"])


@router.post("/test", response_model=ConnectionTestResponse)
async def test_connection(
    payload: DatabaseConnectionRequest,
    pool_manager: PoolManager = Depends(get_pool_manager),
) -> ConnectionTestResponse:
    try:
        await pool_manager.test_connection(payload)
    except DatabaseConnectionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return ConnectionTestResponse(ok=True, message="Connection successful.")


@router.post(
    "/create",
    response_model=ConnectionCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_connection(
    payload: DatabaseConnectionRequest,
    pool_manager: PoolManager = Depends(get_pool_manager),
) -> ConnectionCreateResponse:
    try:
        stored_pool = await pool_manager.create_pool(payload)
    except DatabaseConnectionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return ConnectionCreateResponse(
        connection_id=stored_pool.connection_id,
        profile_id=stored_pool.profile_id,
        db_type=stored_pool.db_type,
        name=stored_pool.name,
        host=stored_pool.host,
        port=stored_pool.port,
        database=stored_pool.database,
        user=stored_pool.user,
        message="Connection pool created.",
    )
