from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from db_client_api.api.dependencies import get_export_job_manager
from db_client_api.db.pool import ConnectionNotFoundError
from db_client_api.schemas.export import ExportCreateRequest, ExportJobResponse
from db_client_api.services.export_job_manager import (
    ExportJobDownloadNotReadyError,
    ExportJobManager,
    ExportJobNotFoundError,
)
from db_client_api.services.sql_safety import SQLValidationError

router = APIRouter(prefix="/exports", tags=["exports"])


@router.post("", response_model=ExportJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_export_job(
    payload: ExportCreateRequest,
    export_job_manager: ExportJobManager = Depends(get_export_job_manager),
) -> ExportJobResponse:
    try:
        return await export_job_manager.create_job(
            connection_id=payload.connection_id,
            sql=payload.sql,
            timeout_seconds=payload.timeout_seconds,
        )
    except ConnectionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except SQLValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Unsafe SQL blocked.", "errors": exc.errors},
        ) from exc


@router.get("/{export_id}", response_model=ExportJobResponse)
async def get_export_job(
    export_id: str,
    export_job_manager: ExportJobManager = Depends(get_export_job_manager),
) -> ExportJobResponse:
    try:
        return await export_job_manager.get_job(export_id)
    except ExportJobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{export_id}/download")
async def download_export_file(
    export_id: str,
    export_job_manager: ExportJobManager = Depends(get_export_job_manager),
) -> FileResponse:
    try:
        file_path, file_name = await export_job_manager.get_download_path(export_id)
    except ExportJobDownloadNotReadyError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ExportJobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return FileResponse(
        path=file_path,
        filename=file_name,
        media_type="text/csv; charset=utf-8",
    )
