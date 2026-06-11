from fastapi import APIRouter, Depends, HTTPException, Response, status

from db_client_api.api.dependencies import get_favorite_query_store
from db_client_api.schemas.favorite_query import (
    FavoriteQueryCreateRequest,
    FavoriteQueryListResponse,
    FavoriteQueryResponse,
    FavoriteQueryUpdateRequest,
)
from db_client_api.services.favorite_query_store import (
    FavoriteQueryNotFoundError,
    FavoriteQueryStore,
)

router = APIRouter(prefix="/favorite-queries", tags=["favorite-queries"])


@router.get("", response_model=FavoriteQueryListResponse)
async def list_favorite_queries(
    favorite_query_store: FavoriteQueryStore = Depends(get_favorite_query_store),
) -> FavoriteQueryListResponse:
    favorites = await favorite_query_store.list_favorites()
    return FavoriteQueryListResponse(favorites=favorites)


@router.post("", response_model=FavoriteQueryResponse, status_code=status.HTTP_201_CREATED)
async def create_favorite_query(
    payload: FavoriteQueryCreateRequest,
    favorite_query_store: FavoriteQueryStore = Depends(get_favorite_query_store),
) -> FavoriteQueryResponse:
    return await favorite_query_store.create_favorite(payload)


@router.put("/{favorite_id}", response_model=FavoriteQueryResponse)
async def update_favorite_query(
    favorite_id: int,
    payload: FavoriteQueryUpdateRequest,
    favorite_query_store: FavoriteQueryStore = Depends(get_favorite_query_store),
) -> FavoriteQueryResponse:
    try:
        return await favorite_query_store.update_favorite(favorite_id, payload)
    except FavoriteQueryNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/{favorite_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_favorite_query(
    favorite_id: int,
    favorite_query_store: FavoriteQueryStore = Depends(get_favorite_query_store),
) -> Response:
    try:
        await favorite_query_store.delete_favorite(favorite_id)
    except FavoriteQueryNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)
