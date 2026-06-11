import type {
  AnalyzePlanPayload,
  AnalyzePlanResponse,
  AnalyzeSqlErrorPayload,
  AnalyzeSqlErrorResponse,
  ConnectionCreateResponse,
  ConnectionProfile,
  ConnectionProfileListResponse,
  ConnectionProfilePayload,
  ConnectionTestResponse,
  DatabaseConnectionPayload,
  ExportCreatePayload,
  ExportJobResponse,
  FavoriteQuery,
  FavoriteQueryListResponse,
  FavoriteQueryPayload,
  GenerateSqlPayload,
  GenerateSqlResponse,
  TableDetailPayload,
  TableDetailResponse,
  TableListResponse,
  TablePreviewPayload,
  TablePreviewResponse,
  TableRelationsPayload,
  TableRelationsResponse,
  QueryHistoryEntry,
  QueryHistoryListResponse,
  QueryExecutionPayload,
  QueryExecutionResponse,
  QueryExplainPayload,
  QueryExplainResponse,
  RecommendIndexesPayload,
  RecommendIndexesResponse,
} from "../types/api";

const runtimeApiBaseUrl =
  typeof window !== "undefined" ? window.__QUERY_MAKER_CONFIG__?.VITE_API_BASE_URL : undefined;

const apiBaseUrl = (
  runtimeApiBaseUrl ??
  import.meta.env.VITE_API_BASE_URL ??
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  details: string[];

  constructor(message: string, status: number, details: string[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

function parseErrorPayload(payload: unknown): { message: string; details: string[] } {
  if (typeof payload === "string") {
    return { message: payload, details: [] };
  }

  if (payload && typeof payload === "object" && "detail" in payload) {
    const detail = (payload as { detail: unknown }).detail;

    if (typeof detail === "string") {
      return { message: detail, details: [] };
    }

    if (detail && typeof detail === "object") {
      const detailRecord = detail as { message?: unknown; errors?: unknown };
      const message =
        typeof detailRecord.message === "string"
          ? detailRecord.message
          : "The API request failed.";
      const details =
        Array.isArray(detailRecord.errors)
          ? detailRecord.errors.filter((item): item is string => typeof item === "string")
          : [];
      return { message, details };
    }
  }

  return { message: "The API request failed.", details: [] };
}

function parseJsonSafely(rawBody: string): unknown {
  if (!rawBody) {
    return null;
  }

  try {
    return JSON.parse(rawBody) as unknown;
  } catch {
    return rawBody;
  }
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      headers,
      ...init,
    });
  } catch (error) {
    throw new ApiError(
      error instanceof Error && error.message
        ? `The backend API could not be reached: ${error.message}`
        : "The backend API could not be reached.",
      0,
    );
  }

  const rawBody = await response.text();
  const payload = parseJsonSafely(rawBody);

  if (!response.ok) {
    const error = parseErrorPayload(payload);
    throw new ApiError(error.message, response.status, error.details);
  }

  return payload as T;
}

export const api = {
  getExportDownloadUrl(exportId: string) {
    return `${apiBaseUrl}/exports/${encodeURIComponent(exportId)}/download`;
  },
  testConnection(payload: DatabaseConnectionPayload) {
    return request<ConnectionTestResponse>("/connections/test", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  listProfiles() {
    return request<ConnectionProfileListResponse>("/profiles", {
      method: "GET",
    });
  },
  createProfile(payload: ConnectionProfilePayload) {
    return request<ConnectionProfile>("/profiles", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  listFavoriteQueries() {
    return request<FavoriteQueryListResponse>("/favorite-queries", {
      method: "GET",
    });
  },
  createFavoriteQuery(payload: FavoriteQueryPayload) {
    return request<FavoriteQuery>("/favorite-queries", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateFavoriteQuery(favoriteId: number, payload: FavoriteQueryPayload) {
    return request<FavoriteQuery>(`/favorite-queries/${favoriteId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },
  deleteFavoriteQuery(favoriteId: number) {
    return request<void>(`/favorite-queries/${favoriteId}`, {
      method: "DELETE",
    });
  },
  updateProfile(profileId: number, payload: ConnectionProfilePayload) {
    return request<ConnectionProfile>(`/profiles/${profileId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },
  deleteProfile(profileId: number) {
    return request<void>(`/profiles/${profileId}`, {
      method: "DELETE",
    });
  },
  listQueryHistory() {
    return request<QueryHistoryListResponse>("/query-history", {
      method: "GET",
    });
  },
  getQueryHistory(historyId: number) {
    return request<QueryHistoryEntry>(`/query-history/${historyId}`, {
      method: "GET",
    });
  },
  deleteQueryHistory(historyId: number) {
    return request<void>(`/query-history/${historyId}`, {
      method: "DELETE",
    });
  },
  listTables(connectionId: string) {
    return request<TableListResponse>(`/metadata/tables?connection_id=${encodeURIComponent(connectionId)}`, {
      method: "GET",
    });
  },
  previewTable(payload: TablePreviewPayload) {
    return request<TablePreviewResponse>("/metadata/table-preview", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  getTableDetail(payload: TableDetailPayload) {
    return request<TableDetailResponse>("/metadata/table-detail", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  getTableRelations(payload: TableRelationsPayload) {
    return request<TableRelationsResponse>("/metadata/table-relations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  createConnection(payload: DatabaseConnectionPayload) {
    return request<ConnectionCreateResponse>("/connections/create", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  createExportJob(payload: ExportCreatePayload) {
    return request<ExportJobResponse>("/exports", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  getExportJob(exportId: string) {
    return request<ExportJobResponse>(`/exports/${encodeURIComponent(exportId)}`, {
      method: "GET",
    });
  },
  executeQuery(payload: QueryExecutionPayload) {
    return request<QueryExecutionResponse>("/query/execute", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  explainQuery(payload: QueryExplainPayload) {
    return request<QueryExplainResponse>("/query/explain", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  analyzePlan(payload: AnalyzePlanPayload) {
    return request<AnalyzePlanResponse>("/ai/analyze-plan", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  recommendIndexes(payload: RecommendIndexesPayload) {
    return request<RecommendIndexesResponse>("/ai/recommend-indexes", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  analyzeSqlError(payload: AnalyzeSqlErrorPayload) {
    return request<AnalyzeSqlErrorResponse>("/ai/analyze-sql-error", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  generateSql(payload: GenerateSqlPayload) {
    return request<GenerateSqlResponse>("/ai/generate-sql", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
};
