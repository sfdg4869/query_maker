import { useDeferredValue } from "react";

import { StatusMessage } from "./StatusMessage";
import type {
  ExportJobResponse,
  QueryExecutionResponse,
  TablePreviewResponse,
} from "../types/api";

interface FeedbackState {
  tone: "success" | "error" | "info";
  text: string;
}

interface QueryResultsTableProps {
  result: QueryExecutionResponse | TablePreviewResponse | null;
  loading: boolean;
  resultSource: "query" | "table-preview" | null;
  exportJob: ExportJobResponse | null;
  exportFeedback: FeedbackState | null;
  isCreatingExportJob: boolean;
  canExportAll: boolean;
  isExportJobActive: boolean;
  onExportAll: () => Promise<void>;
  onDownloadExport: (exportId: string) => void;
}

function isTablePreviewResponse(
  result: QueryExecutionResponse | TablePreviewResponse,
): result is TablePreviewResponse {
  return "schema_name" in result && "table_name" in result && "page" in result;
}

function isQueryExecutionResponse(
  result: QueryExecutionResponse | TablePreviewResponse,
): result is QueryExecutionResponse {
  return "limit_applied" in result;
}

function formatCellValue(value: unknown): string {
  if (value === null || value === undefined) {
    return "";
  }

  if (typeof value === "object") {
    return JSON.stringify(value);
  }

  return String(value);
}

function escapeCsvValue(value: string): string {
  if (/[",\n\r]/.test(value)) {
    return `"${value.replace(/"/g, '""')}"`;
  }
  return value;
}

function buildCsvContent(columns: string[], rows: Array<Record<string, unknown>>): string {
  const headerRow = columns.map(escapeCsvValue).join(",");
  const dataRows = rows.map((row) =>
    columns.map((column) => escapeCsvValue(formatCellValue(row[column]))).join(","),
  );
  return [headerRow, ...dataRows].join("\r\n");
}

function buildExportFilename(): string {
  const now = new Date();
  const pad = (value: number) => String(value).padStart(2, "0");
  const timestamp = [
    now.getFullYear(),
    pad(now.getMonth() + 1),
    pad(now.getDate()),
  ].join("") +
    "_" +
    [pad(now.getHours()), pad(now.getMinutes()), pad(now.getSeconds())].join("");

  return `query_result_${timestamp}.csv`;
}

function buildExportStatusLabel(job: ExportJobResponse): string {
  if (job.status === "completed") {
    return `completed - ${job.row_count} row(s)`;
  }
  if (job.status === "failed") {
    return "failed";
  }
  return job.status;
}

export function QueryResultsTable({
  result,
  loading,
  resultSource,
  exportJob,
  exportFeedback,
  isCreatingExportJob,
  canExportAll,
  isExportJobActive,
  onExportAll,
  onDownloadExport,
}: QueryResultsTableProps) {
  const deferredRows = useDeferredValue(result?.rows ?? []);
  const columns = result?.columns ?? [];
  const isPreviewResult = resultSource === "table-preview";
  const previewResult = result && isTablePreviewResponse(result) ? result : null;
  const queryResult = result && isQueryExecutionResponse(result) ? result : null;
  const canExport = !loading && result !== null;

  const handleExportCsv = () => {
    if (!canExport) {
      return;
    }

    const csvContent = buildCsvContent(columns, deferredRows);
    const blob = new Blob([`\uFEFF${csvContent}`], {
      type: "text/csv;charset=utf-8;",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = buildExportFilename();
    document.body.append(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  };

  return (
    <section className="card results-panel" data-testid="results-panel">
      <div className="panel-header">
        <div>
          <p className="panel-label">Results</p>
          <h2>{isPreviewResult ? "Table preview" : "Query output"}</h2>
        </div>
        <span className="panel-caption">
          {previewResult && isPreviewResult
            ? `${previewResult.schema_name}.${previewResult.table_name} - page ${previewResult.page} - ${previewResult.row_count} row(s)`
            : queryResult
            ? `${queryResult.row_count} row(s)${
                queryResult.limit_applied ? " - default row cap applied" : ""
              }`
            : "No query executed yet"}
        </span>
      </div>

      <div className="results-actions">
        <button
          type="button"
          className="button secondary"
          onClick={handleExportCsv}
          disabled={!canExport}
        >
          Export CSV
        </button>
        <button
          type="button"
          className="button secondary"
          onClick={() => void onExportAll()}
          disabled={!canExportAll || isCreatingExportJob || isExportJobActive}
        >
          {isCreatingExportJob || isExportJobActive ? "Exporting..." : "Export All"}
        </button>
        {exportJob?.status === "completed" ? (
          <button
            type="button"
            className="button secondary"
            onClick={() => onDownloadExport(exportJob.export_id)}
          >
            Download Export
          </button>
        ) : null}
      </div>

      {exportFeedback ? <StatusMessage tone={exportFeedback.tone} text={exportFeedback.text} /> : null}

      {exportJob ? (
        <div className="history-detail export-job-detail">
          <div className="history-detail-meta">
            <p className="summary-label">Large export job</p>
            <span>{buildExportStatusLabel(exportJob)}</span>
          </div>
          <code>
            {`export_id=${exportJob.export_id}
row_limit=${exportJob.row_limit}
limit_applied=${exportJob.limit_applied}${exportJob.file_name ? `
file=${exportJob.file_name}` : ""}${exportJob.error_message ? `
error=${exportJob.error_message}` : ""}`}
          </code>
        </div>
      ) : null}

      {loading ? (
        <div className="empty-state">
          {isPreviewResult
            ? "Table preview is loading. Rows will appear here."
            : "Query is running. Results will appear here."}
        </div>
      ) : null}

      {!loading && !result ? (
        <div className="empty-state">
          Connect to a database, run a safe SELECT query, or click a table to preview its rows here.
        </div>
      ) : null}

      {!loading && result ? (
        <div className="table-shell">
          <table>
            <thead>
              <tr>
                {columns.map((column) => (
                  <th key={column}>{column}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {deferredRows.length === 0 ? (
                <tr>
                  <td colSpan={Math.max(columns.length, 1)} className="empty-cell">
                    {isPreviewResult
                      ? "No rows were returned for this preview page."
                      : "Query completed successfully with no rows returned."}
                  </td>
                </tr>
              ) : (
                deferredRows.map((row, rowIndex) => (
                  <tr key={`${rowIndex}-${columns.join("-")}`}>
                    {columns.map((column) => (
                      <td key={`${rowIndex}-${column}`}>{formatCellValue(row[column])}</td>
                    ))}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}
