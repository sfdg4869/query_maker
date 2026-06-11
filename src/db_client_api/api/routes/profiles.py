from fastapi import APIRouter, Depends, HTTPException, Response, status

from db_client_api.api.dependencies import get_profile_store
from db_client_api.schemas.profile import (
    ConnectionProfileCreateRequest,
    ConnectionProfileListResponse,
    ConnectionProfileResponse,
    ConnectionProfileUpdateRequest,
)
from db_client_api.services.profile_store import ProfileNotFoundError, ProfileStore

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("", response_model=ConnectionProfileListResponse)
async def list_profiles(
    profile_store: ProfileStore = Depends(get_profile_store),
) -> ConnectionProfileListResponse:
    profiles = await profile_store.list_profiles()
    return ConnectionProfileListResponse(profiles=profiles)


@router.post("", response_model=ConnectionProfileResponse, status_code=status.HTTP_201_CREATED)
async def create_profile(
    payload: ConnectionProfileCreateRequest,
    profile_store: ProfileStore = Depends(get_profile_store),
) -> ConnectionProfileResponse:
    return await profile_store.create_profile(payload)


@router.put("/{profile_id}", response_model=ConnectionProfileResponse)
async def update_profile(
    profile_id: int,
    payload: ConnectionProfileUpdateRequest,
    profile_store: ProfileStore = Depends(get_profile_store),
) -> ConnectionProfileResponse:
    try:
        return await profile_store.update_profile(profile_id, payload)
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(
    profile_id: int,
    profile_store: ProfileStore = Depends(get_profile_store),
) -> Response:
    try:
        await profile_store.delete_profile(profile_id)
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)
