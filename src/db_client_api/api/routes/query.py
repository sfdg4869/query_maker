import logging
from datetime import UTC, datetime
from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException, status

from db_client_api.api.dependencies import (
    get_pool_manager,
    get_query_history_store,
    get_settings,
)
from db_client_api.core.config import Settings
from db_client_api.core.security import (
    sanitize_error_message,
    sanitize_exception_message,
    sanitize_sql_for_storage,
)
from db_client_api.db.pool import ConnectionNotFoundError, PoolManager
from db_client_api.schemas.query import (
    QueryExplainRequest,
    QueryExplainResponse,
    QueryExecutionRequest,
    QueryExecutionResponse,
    QueryValidationRequest,
    QueryValidationResponse,
)
from db_client_api.services.query_service import (
    QueryExecutionError,
    QueryExecutionTimeoutError,
    execute_select_query,
    explain_select_query,
)
from db_client_api.services.query_history_store import (
    QueryHistoryStore,
    QueryHistoryWrite,
)
from db_client_api.services.sql_safety import SQLValidationError, validate_select_sql

router = APIRouter(prefix="/query", tags=["query"])
logger = logging.getLogger(__name__)


def _elapsed_ms(started_at_counter: float) -> int:
    return max(0, int(round((perf_counter() - started_at_counter) * 1000)))


async def _store_query_history_safely(
    query_history_store: QueryHistoryStore,
    entry: QueryHistoryWrite,
) -> None:
    try:
        await query_history_store.record_history(entry)
    except Exception as exc:
        logger.error(
            "Failed to store query history entry: %s",
            sanitize_exception_message(exc),
        )


@router.post("/validate", response_model=QueryValidationResponse)
async def validate_query(
    payload: QueryValidationRequest,
    settings: Settings = Depends(get_settings),
) -> QueryValidationResponse:
    try:
        validated_query = validate_select_sql(
            payload.sql,
            db_type=payload.db_type,
            default_limit=settings.default_select_limit,
            max_limit=settings.max_select_limit,
        )
    except SQLValidationError as exc:
        return QueryValidationResponse(is_safe=False, errors=exc.errors)

    return QueryValidationResponse(
        is_safe=True,
        normalized_sql=validated_query.normalized_sql,
        limit_applied=validated_query.limit_applied,
        row_limit=validated_query.row_limit,
        errors=[],
    )


@router.post("/explain", response_model=QueryExplainResponse)
async def explain_query(
    payload: QueryExplainRequest,
    pool_manager: PoolManager = Depends(get_pool_manager),
    settings: Settings = Depends(get_settings),
) -> QueryExplainResponse:
    try:
        stored_pool = pool_manager.get_pool_info(payload.connection_id)
    except ConnectionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    try:
        validated_query = validate_select_sql(
            payload.sql,
            db_type=stored_pool.db_type,
            default_limit=settings.default_select_limit,
            max_limit=settings.max_select_limit,
        )
    except SQLValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Unsafe SQL blocked.", "errors": exc.errors},
        ) from exc

    timeout_seconds = payload.timeout_seconds or (
        settings.oracle_call_timeout_seconds
        if stored_pool.db_type == "oracle"
        else settings.postgres_command_timeout_seconds
    )

    try:
        explain_result = await explain_select_query(
            pool_manager=pool_manager,
            connection_id=payload.connection_id,
            sql=validated_query.normalized_sql,
            timeout_seconds=timeout_seconds,
        )
    except QueryExecutionTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except QueryExecutionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return QueryExplainResponse(
        explained_sql=validated_query.normalized_sql,
        plan_lines=explain_result.plan_lines,
        limit_applied=validated_query.limit_applied,
    )


@router.post("/execute", response_model=QueryExecutionResponse)
async def execute_query(
    payload: QueryExecutionRequest,
    pool_manager: PoolManager = Depends(get_pool_manager),
    query_history_store: QueryHistoryStore = Depends(get_query_history_store),
    settings: Settings = Depends(get_settings),
) -> QueryExecutionResponse:
    try:
        stored_pool = pool_manager.get_pool_info(payload.connection_id)
    except ConnectionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    try:
        validated_query = validate_select_sql(
            payload.sql,
            db_type=stored_pool.db_type,
            default_limit=settings.default_select_limit,
            max_limit=settings.max_select_limit,
        )
    except SQLValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Unsafe SQL blocked.", "errors": exc.errors},
        ) from exc

    timeout_seconds = payload.timeout_seconds or (
        settings.oracle_call_timeout_seconds
        if stored_pool.db_type == "oracle"
        else settings.postgres_command_timeout_seconds
    )
    execution_started_at = datetime.now(UTC)
    execution_started_counter = perf_counter()
    history_sql = sanitize_sql_for_storage(validated_query.normalized_sql)

    try:
        query_result = await execute_select_query(
            pool_manager=pool_manager,
            connection_id=payload.connection_id,
            sql=validated_query.normalized_sql,
            timeout_seconds=timeout_seconds,
        )
    except QueryExecutionTimeoutError as exc:
        await _store_query_history_safely(
            query_history_store,
            QueryHistoryWrite(
                profile_id=stored_pool.profile_id,
                db_type=stored_pool.db_type,
                sql_text=history_sql,
                executed_at=execution_started_at,
                execution_ms=_elapsed_ms(execution_started_counter),
                success=False,
                error_message=sanitize_error_message(str(exc)),
                row_count=0,
            ),
        )
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except QueryExecutionError as exc:
        await _store_query_history_safely(
            query_history_store,
            QueryHistoryWrite(
                profile_id=stored_pool.profile_id,
                db_type=stored_pool.db_type,
                sql_text=history_sql,
                executed_at=execution_started_at,
                execution_ms=_elapsed_ms(execution_started_counter),
                success=False,
                error_message=sanitize_error_message(str(exc)),
                row_count=0,
            ),
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    await _store_query_history_safely(
        query_history_store,
        QueryHistoryWrite(
            profile_id=stored_pool.profile_id,
            db_type=stored_pool.db_type,
            sql_text=history_sql,
            executed_at=execution_started_at,
            execution_ms=_elapsed_ms(execution_started_counter),
            success=True,
            error_message=None,
            row_count=len(query_result.rows),
        ),
    )

    return QueryExecutionResponse(
        executed_sql=validated_query.normalized_sql,
        columns=query_result.columns,
        rows=query_result.rows,
        row_count=len(query_result.rows),
        limit_applied=validated_query.limit_applied,
    )
