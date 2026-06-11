import asyncio
import csv
import json
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import asyncpg
import oracledb

from db_client_api.core.config import Settings
from db_client_api.core.security import sanitize_error_message, sanitize_exception_message
from db_client_api.db.pool import ConnectionNotFoundError, PoolManager
from db_client_api.schemas.export import ExportJobResponse, ExportJobStatus
from db_client_api.services.sql_safety import SQLValidationError, validate_select_sql


EXPORT_BATCH_SIZE = 1000


def _extract_oracle_columns(description: object) -> list[str]:
    if not description:
        return []

    columns: list[str] = []
    for column in description:
        if hasattr(column, "name"):
            columns.append(column.name)
        else:
            columns.append(column[0])
    return columns


def _format_csv_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


@dataclass(slots=True)
class ExportJobRecord:
    export_id: str
    status: ExportJobStatus
    connection_id: str
    normalized_sql: str
    row_limit: int
    limit_applied: bool
    file_name: str
    file_path: Path
    row_count: int
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class ExportJobError(Exception):
    """Base exception for export job failures."""


class ExportJobNotFoundError(ExportJobError):
    """Raised when an export job cannot be found."""


class ExportJobDownloadNotReadyError(ExportJobError):
    """Raised when a download is requested before completion."""


class ExportJobManager:
    def __init__(self, settings: Settings, pool_manager: PoolManager) -> None:
        self._settings = settings
        self._pool_manager = pool_manager
        self._temp_dir = settings.export_temp_dir
        self._jobs: dict[str, ExportJobRecord] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._lock = asyncio.Lock()

    async def create_job(
        self,
        connection_id: str,
        sql: str,
        timeout_seconds: float | None = None,
    ) -> ExportJobResponse:
        await self.cleanup_expired_jobs()
        stored_pool = self._pool_manager.get_pool_info(connection_id)

        validated_query = validate_select_sql(
            sql,
            db_type=stored_pool.db_type,
            default_limit=self._settings.export_max_rows,
            max_limit=self._settings.export_max_rows,
        )

        created_at = datetime.now(UTC)
        export_id = uuid4().hex
        file_name = f"query_export_{created_at.strftime('%Y%m%d_%H%M%S')}_{export_id[:8]}.csv"
        file_path = self._temp_dir / file_name
        record = ExportJobRecord(
            export_id=export_id,
            status="pending",
            connection_id=connection_id,
            normalized_sql=validated_query.normalized_sql,
            row_limit=validated_query.row_limit,
            limit_applied=validated_query.limit_applied,
            file_name=file_name,
            file_path=file_path,
            row_count=0,
            error_message=None,
            created_at=created_at,
            updated_at=created_at,
            completed_at=None,
        )

        async with self._lock:
            self._jobs[export_id] = record
            self._tasks[export_id] = asyncio.create_task(
                self._run_export_job(
                    export_id=export_id,
                    timeout_seconds=timeout_seconds,
                )
            )

        return self._to_response(record)

    async def get_job(self, export_id: str) -> ExportJobResponse:
        await self.cleanup_expired_jobs()
        async with self._lock:
            record = self._jobs.get(export_id)
            if record is None:
                raise ExportJobNotFoundError(f"Unknown export_id: {export_id}")
            return self._to_response(record)

    async def get_download_path(self, export_id: str) -> tuple[Path, str]:
        await self.cleanup_expired_jobs()
        async with self._lock:
            record = self._jobs.get(export_id)
            if record is None:
                raise ExportJobNotFoundError(f"Unknown export_id: {export_id}")
            if record.status != "completed":
                raise ExportJobDownloadNotReadyError(
                    f"Export {export_id} is not ready for download. Current status: {record.status}."
                )
            if not record.file_path.exists():
                raise ExportJobNotFoundError(f"Export file for {export_id} is no longer available.")
            return record.file_path, record.file_name

    async def cleanup_expired_jobs(self) -> None:
        cutoff = datetime.now(UTC) - timedelta(seconds=self._settings.export_retention_seconds)
        async with self._lock:
            expired_ids = [
                export_id
                for export_id, record in self._jobs.items()
                if record.status in {"completed", "failed"}
                and (record.completed_at or record.updated_at) < cutoff
            ]

            for export_id in expired_ids:
                record = self._jobs.pop(export_id)
                task = self._tasks.pop(export_id, None)
                if task and not task.done():
                    task.cancel()
                if record.file_path.exists():
                    record.file_path.unlink(missing_ok=True)

        await asyncio.to_thread(self._cleanup_stale_files, cutoff)

    def _cleanup_stale_files(self, cutoff: datetime) -> None:
        if not self._temp_dir.exists():
            return

        cutoff_timestamp = cutoff.timestamp()
        for path in self._temp_dir.glob("query_export_*.csv"):
            try:
                if path.stat().st_mtime < cutoff_timestamp:
                    path.unlink(missing_ok=True)
            except OSError:
                continue

    async def close(self) -> None:
        async with self._lock:
            tasks = list(self._tasks.values())
            self._tasks.clear()
            records = list(self._jobs.values())
            self._jobs.clear()

        for task in tasks:
            task.cancel()

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        for record in records:
            if record.file_path.exists():
                record.file_path.unlink(missing_ok=True)

    async def _run_export_job(
        self,
        export_id: str,
        timeout_seconds: float | None,
    ) -> None:
        record = await self._update_record_status(export_id, status="running", error_message=None)
        effective_timeout = timeout_seconds or (
            self._settings.oracle_call_timeout_seconds
            if self._pool_manager.get_pool_info(record.connection_id).db_type == "oracle"
            else self._settings.postgres_command_timeout_seconds
        )

        try:
            await asyncio.to_thread(record.file_path.parent.mkdir, parents=True, exist_ok=True)
            row_count = await self._write_export_file(record, effective_timeout)
        except ConnectionNotFoundError as exc:
            await self._mark_failed(export_id, str(exc))
            return
        except SQLValidationError as exc:
            await self._mark_failed(export_id, "; ".join(exc.errors))
            return
        except asyncio.CancelledError:
            await self._mark_failed(export_id, "Export job was cancelled.")
            raise
        except Exception as exc:
            await self._mark_failed(export_id, sanitize_exception_message(exc))
            return

        await self._complete_job(export_id, row_count)

    async def _write_export_file(self, record: ExportJobRecord, timeout_seconds: float) -> int:
        stored_pool = self._pool_manager.get_pool_info(record.connection_id)
        if stored_pool.db_type == "oracle":
            return await self._write_oracle_export_file(stored_pool.pool, record, timeout_seconds)
        return await self._write_postgresql_export_file(stored_pool.pool, record, timeout_seconds)

    async def _write_postgresql_export_file(
        self,
        pool: asyncpg.Pool,
        record: ExportJobRecord,
        timeout_seconds: float,
    ) -> int:
        row_count = 0
        header_written = False

        with record.file_path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            async with pool.acquire() as connection:
                async with connection.transaction():
                    async for row in connection.cursor(
                        record.normalized_sql,
                        prefetch=EXPORT_BATCH_SIZE,
                        timeout=timeout_seconds,
                    ):
                        if not header_written:
                            writer.writerow(list(row.keys()))
                            header_written = True
                        writer.writerow([_format_csv_value(row[column]) for column in row.keys()])
                        row_count += 1

            if not header_written:
                writer.writerow([])

        return row_count

    async def _write_oracle_export_file(
        self,
        pool: oracledb.AsyncConnectionPool,
        record: ExportJobRecord,
        timeout_seconds: float,
    ) -> int:
        row_count = 0

        with record.file_path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            async with pool.acquire() as connection:
                connection.call_timeout = int(timeout_seconds * 1000)
                async with connection.cursor() as cursor:
                    await cursor.execute(record.normalized_sql)
                    columns = _extract_oracle_columns(cursor.description)
                    writer.writerow(columns)

                    while True:
                        rows = await cursor.fetchmany(EXPORT_BATCH_SIZE)
                        if not rows:
                            break
                        for row in rows:
                            writer.writerow([_format_csv_value(value) for value in row])
                            row_count += 1

        return row_count

    async def _update_record_status(
        self,
        export_id: str,
        *,
        status: ExportJobStatus,
        error_message: str | None,
    ) -> ExportJobRecord:
        now = datetime.now(UTC)
        async with self._lock:
            record = self._jobs.get(export_id)
            if record is None:
                raise ExportJobNotFoundError(f"Unknown export_id: {export_id}")
            updated = replace(
                record,
                status=status,
                error_message=error_message,
                updated_at=now,
            )
            self._jobs[export_id] = updated
            return updated

    async def _complete_job(self, export_id: str, row_count: int) -> None:
        completed_at = datetime.now(UTC)
        async with self._lock:
            record = self._jobs.get(export_id)
            if record is None:
                return
            self._jobs[export_id] = replace(
                record,
                status="completed",
                row_count=row_count,
                updated_at=completed_at,
                completed_at=completed_at,
                error_message=None,
            )

    async def _mark_failed(self, export_id: str, error_message: str) -> None:
        completed_at = datetime.now(UTC)
        safe_error_message = sanitize_error_message(error_message)
        async with self._lock:
            record = self._jobs.get(export_id)
            if record is None:
                return
            if record.file_path.exists():
                record.file_path.unlink(missing_ok=True)
            self._jobs[export_id] = replace(
                record,
                status="failed",
                error_message=safe_error_message,
                updated_at=completed_at,
                completed_at=completed_at,
            )

    def _to_response(self, record: ExportJobRecord) -> ExportJobResponse:
        return ExportJobResponse(
            export_id=record.export_id,
            status=record.status,
            row_count=record.row_count,
            row_limit=record.row_limit,
            limit_applied=record.limit_applied,
            file_name=record.file_name if record.status == "completed" else None,
            error_message=record.error_message,
            created_at=record.created_at,
            updated_at=record.updated_at,
            completed_at=record.completed_at,
            download_url=(
                f"/exports/{record.export_id}/download" if record.status == "completed" else None
            ),
        )
