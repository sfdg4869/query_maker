from fastapi import APIRouter, Depends, HTTPException, Response, status

from db_client_api.api.dependencies import get_query_history_store
from db_client_api.schemas.query_history import (
    QueryHistoryEntryResponse,
    QueryHistoryListResponse,
)
from db_client_api.services.query_history_store import (
    QueryHistoryNotFoundError,
    QueryHistoryStore,
)

router = APIRouter(prefix="/query-history", tags=["query-history"])


@router.get("", response_model=QueryHistoryListResponse)
async def list_query_history(
    query_history_store: QueryHistoryStore = Depends(get_query_history_store),
) -> QueryHistoryListResponse:
    history = await query_history_store.list_history()
    return QueryHistoryListResponse(history=history)


@router.get("/{history_id}", response_model=QueryHistoryEntryResponse)
async def get_query_history(
    history_id: int,
    query_history_store: QueryHistoryStore = Depends(get_query_history_store),
) -> QueryHistoryEntryResponse:
    try:
        return await query_history_store.get_history(history_id)
    except QueryHistoryNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/{history_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_query_history(
    history_id: int,
    query_history_store: QueryHistoryStore = Depends(get_query_history_store),
) -> Response:
    try:
        await query_history_store.delete_history(history_id)
    except QueryHistoryNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)
