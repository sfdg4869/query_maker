import { startTransition, useEffect, useState } from "react";

import { api, ApiError } from "./lib/api";
import { AiPromptPanel } from "./components/AiPromptPanel";
import { ConnectionPanel } from "./components/ConnectionPanel";
import { ExplainPlanPanel } from "./components/ExplainPlanPanel";
import { FavoriteQueriesPanel } from "./components/FavoriteQueriesPanel";
import { IndexRecommendationPanel } from "./components/IndexRecommendationPanel";
import { PlanAnalysisPanel } from "./components/PlanAnalysisPanel";
import { QueryHistoryPanel } from "./components/QueryHistoryPanel";
import { QueryResultsTable } from "./components/QueryResultsTable";
import { SqlErrorAnalysisPanel } from "./components/SqlErrorAnalysisPanel";
import { SqlEditorPanel } from "./components/SqlEditorPanel";
import { TableBrowserPanel } from "./components/TableBrowserPanel";
import type {
  AnalyzePlanResponse,
  AnalyzeSqlErrorResponse,
  ConnectionCreateResponse,
  ConnectionProfile,
  ConnectionProfilePayload,
  DatabaseConnectionPayload,
  DatabaseType,
  ExportJobResponse,
  FavoriteQuery,
  FavoriteQueryPayload,
  GenerateSqlResponse,
  QueryExplainResponse,
  QueryHistoryEntry,
  QueryExecutionResponse,
  RecommendIndexesResponse,
  TableDetailResponse,
  TableListItem,
  TablePreviewResponse,
  TableRelationsResponse,
} from "./types/api";

type FeedbackTone = "success" | "error" | "info";

interface FeedbackState {
  tone: FeedbackTone;
  text: string;
}

interface ConnectionFormState {
  dbType: DatabaseType;
  name: string;
  host: string;
  port: string;
  database: string;
  user: string;
  password: string;
  ssl: boolean;
}

interface QueryErrorContext {
  dbType: DatabaseType;
  sqlText: string;
  errorMessage: string;
}

const defaultAiPrompt = "Show the 20 most recent orders with customer email and total amount.";

function getConnectionDefaults(dbType: DatabaseType) {
  if (dbType === "oracle") {
    return {
      name: "Local Oracle",
      port: "1521",
      database: "FREEPDB1",
      user: "system",
    };
  }

  return {
    name: "Local Postgres",
    port: "5432",
    database: "postgres",
    user: "postgres",
  };
}

function buildConnectionForm(dbType: DatabaseType = "postgresql"): ConnectionFormState {
  const defaults = getConnectionDefaults(dbType);
  return {
    dbType,
    name: defaults.name,
    host: "127.0.0.1",
    port: defaults.port,
    database: defaults.database,
    user: defaults.user,
    password: "",
    ssl: false,
  };
}

function getDefaultSql(dbType: DatabaseType): string {
  if (dbType === "oracle") {
    return `SELECT table_name
FROM user_tables
ORDER BY table_name`;
  }

  return `SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name`;
}

function getDefaultMetadataText(dbType: DatabaseType): string {
  if (dbType === "oracle") {
    return `CUSTOMERS(CUSTOMER_ID NUMBER, EMAIL VARCHAR2, CREATED_AT TIMESTAMP)
ORDERS(ORDER_ID NUMBER, CUSTOMER_ID NUMBER, TOTAL_AMOUNT NUMBER, CREATED_AT TIMESTAMP)`;
  }

  return `customers(id uuid, email text, created_at timestamptz)
orders(id uuid, customer_id uuid, total_amount numeric, created_at timestamptz)`;
}

function getDialectLabel(dbType: DatabaseType): string {
  return dbType === "oracle" ? "Oracle" : "PostgreSQL";
}

function getDefaultLimitLabel(dbType: DatabaseType): string {
  return dbType === "oracle" ? "FETCH FIRST 100 ROWS ONLY" : "LIMIT 100";
}

function toPayload(
  form: ConnectionFormState,
  profileId: number | null,
): DatabaseConnectionPayload {
  return {
    profile_id: profileId ?? undefined,
    db_type: form.dbType,
    name: form.name.trim() || undefined,
    host: form.host.trim(),
    port: Number(form.port),
    database: form.database.trim(),
    user: form.user.trim(),
    password: form.password,
    ssl: form.ssl,
  };
}

function toProfilePayload(form: ConnectionFormState): ConnectionProfilePayload {
  return {
    profile_name: form.name.trim(),
    db_type: form.dbType,
    host: form.host.trim(),
    port: Number(form.port),
    database_name: form.database.trim(),
    username: form.user.trim(),
    ssl: form.ssl,
  };
}

function buildConnectionFormFromProfile(profile: ConnectionProfile): ConnectionFormState {
  return {
    dbType: profile.db_type,
    name: profile.profile_name,
    host: profile.host,
    port: String(profile.port),
    database: profile.database_name,
    user: profile.username,
    password: "",
    ssl: profile.ssl,
  };
}

function sortProfiles(profiles: ConnectionProfile[]): ConnectionProfile[] {
  return [...profiles].sort(
    (left, right) =>
      left.profile_name.localeCompare(right.profile_name) || left.profile_id - right.profile_id,
  );
}

function sortFavoriteQueries(favorites: FavoriteQuery[]): FavoriteQuery[] {
  return [...favorites].sort((left, right) => {
    const timeDelta =
      new Date(right.updated_at).getTime() - new Date(left.updated_at).getTime();
    if (timeDelta !== 0) {
      return timeDelta;
    }

    return right.id - left.id;
  });
}

function validateProfileForm(form: ConnectionFormState): string | null {
  if (!form.name.trim()) {
    return "Enter a profile name before saving.";
  }
  if (!form.host.trim()) {
    return "Enter a host before saving a profile.";
  }
  if (!form.database.trim()) {
    return form.dbType === "oracle"
      ? "Enter a service name before saving a profile."
      : "Enter a database name before saving a profile.";
  }
  if (!form.user.trim()) {
    return "Enter a username before saving a profile.";
  }

  const port = Number(form.port);
  if (!form.port.trim() || Number.isNaN(port) || port < 1 || port > 65535) {
    return "Enter a valid port before saving a profile.";
  }

  return null;
}

function validateFavoriteForm(title: string, sqlText: string): string | null {
  if (!title.trim()) {
    return "Enter a favorite title before saving.";
  }
  if (!sqlText.trim()) {
    return "Enter SQL before saving it as a favorite.";
  }

  return null;
}

function toFavoritePayload(
  sqlText: string,
  title: string,
  dbType: DatabaseType,
  profileId: number | null,
): FavoriteQueryPayload {
  return {
    profile_id: profileId,
    title: title.trim(),
    sql_text: sqlText,
    db_type: dbType,
  };
}

function formatError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.details.length > 0
      ? `${error.message} (${error.details.join(", ")})`
      : error.message;
  }

  if (error instanceof Error) {
    return error.message;
  }

  return "An unexpected error occurred.";
}

function tableKey(table: TableListItem): string {
  return `${table.schema_name}.${table.table_name}`;
}

function formatTableMetadataForAi(detail: TableDetailResponse | null): string {
  if (!detail) {
    return "No selected table metadata was available for the AI request.";
  }

  const lines = [
    `Table: ${detail.schema_name}.${detail.table_name}`,
    "Columns:",
    ...detail.columns.map((column) => {
      const nullableLabel = column.nullable ? "nullable" : "not null";
      return `- ${column.name} ${column.data_type} ${nullableLabel}`;
    }),
    detail.primary_keys.length > 0 ? "Primary keys:" : "Primary keys: None",
    ...detail.primary_keys.map((key) => `- ${key.name}: ${key.columns.join(", ")}`),
    detail.foreign_keys.length > 0 ? "Foreign keys:" : "Foreign keys: None",
    ...detail.foreign_keys.map(
      (key) =>
        `- ${key.name}: ${key.columns.join(", ")} -> ${key.referenced_schema_name}.${key.referenced_table_name} (${key.referenced_columns.join(", ")})`,
    ),
  ].filter((line): line is string => line !== null);

  return lines.join("\n");
}

function formatExistingIndexesForAi(detail: TableDetailResponse | null): string {
  if (!detail || detail.indexes.length === 0) {
    return "No existing index metadata was available for the currently selected table.";
  }

  return [
    `Table: ${detail.schema_name}.${detail.table_name}`,
    "Existing indexes:",
    ...detail.indexes.map((index) => {
      const flags = [index.primary ? "primary" : null, index.unique ? "unique" : null]
        .filter((flag): flag is string => flag !== null)
        .join(", ");
      return `- ${index.name}: ${index.columns.join(", ")}${flags ? ` (${flags})` : ""}`;
    }),
  ].join("\n");
}

export default function App() {
  const [connectionForm, setConnectionForm] = useState<ConnectionFormState>(buildConnectionForm());
  const [profiles, setProfiles] = useState<ConnectionProfile[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<number | null>(null);
  const [activeConnection, setActiveConnection] = useState<ConnectionCreateResponse | null>(null);
  const [connectionFeedback, setConnectionFeedback] = useState<FeedbackState | null>(null);
  const [queryFeedback, setQueryFeedback] = useState<FeedbackState | null>(null);
  const [sql, setSql] = useState(getDefaultSql("postgresql"));
  const [queryResult, setQueryResult] = useState<QueryExecutionResponse | null>(null);
  const [lastExecutedQuerySql, setLastExecutedQuerySql] = useState<string | null>(null);
  const [exportJob, setExportJob] = useState<ExportJobResponse | null>(null);
  const [tablePreviewResult, setTablePreviewResult] = useState<TablePreviewResponse | null>(null);
  const [tableDetailResult, setTableDetailResult] = useState<TableDetailResponse | null>(null);
  const [tableRelationsResult, setTableRelationsResult] = useState<TableRelationsResponse | null>(
    null,
  );
  const [explainResult, setExplainResult] = useState<QueryExplainResponse | null>(null);
  const [planAnalysisResult, setPlanAnalysisResult] = useState<AnalyzePlanResponse | null>(null);
  const [indexRecommendationResult, setIndexRecommendationResult] =
    useState<RecommendIndexesResponse | null>(null);
  const [sqlErrorAnalysisResult, setSqlErrorAnalysisResult] =
    useState<AnalyzeSqlErrorResponse | null>(null);
  const [lastQueryErrorContext, setLastQueryErrorContext] =
    useState<QueryErrorContext | null>(null);
  const [aiPrompt, setAiPrompt] = useState(defaultAiPrompt);
  const [metadataText, setMetadataText] = useState(getDefaultMetadataText("postgresql"));
  const [aiFeedback, setAiFeedback] = useState<FeedbackState | null>(null);
  const [aiResult, setAiResult] = useState<GenerateSqlResponse | null>(null);
  const [tables, setTables] = useState<TableListItem[]>([]);
  const [selectedTable, setSelectedTable] = useState<TableListItem | null>(null);
  const [favoriteQueries, setFavoriteQueries] = useState<FavoriteQuery[]>([]);
  const [selectedFavoriteId, setSelectedFavoriteId] = useState<number | null>(null);
  const [favoriteTitle, setFavoriteTitle] = useState("");
  const [favoriteFeedback, setFavoriteFeedback] = useState<FeedbackState | null>(null);
  const [queryHistory, setQueryHistory] = useState<QueryHistoryEntry[]>([]);
  const [selectedHistoryId, setSelectedHistoryId] = useState<number | null>(null);
  const [historyFeedback, setHistoryFeedback] = useState<FeedbackState | null>(null);
  const [tableFeedback, setTableFeedback] = useState<FeedbackState | null>(null);
  const [tableDetailFeedback, setTableDetailFeedback] = useState<FeedbackState | null>(null);
  const [tableRelationsFeedback, setTableRelationsFeedback] = useState<FeedbackState | null>(null);
  const [exportFeedback, setExportFeedback] = useState<FeedbackState | null>(null);
  const [isLoadingProfiles, setIsLoadingProfiles] = useState(false);
  const [isSavingProfile, setIsSavingProfile] = useState(false);
  const [isUpdatingProfile, setIsUpdatingProfile] = useState(false);
  const [isDeletingProfile, setIsDeletingProfile] = useState(false);
  const [isLoadingTables, setIsLoadingTables] = useState(false);
  const [isLoadingTableDetail, setIsLoadingTableDetail] = useState(false);
  const [isLoadingTableRelations, setIsLoadingTableRelations] = useState(false);
  const [isLoadingFavorites, setIsLoadingFavorites] = useState(false);
  const [isSavingFavorite, setIsSavingFavorite] = useState(false);
  const [isUpdatingFavorite, setIsUpdatingFavorite] = useState(false);
  const [deletingFavoriteId, setDeletingFavoriteId] = useState<number | null>(null);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [deletingHistoryId, setDeletingHistoryId] = useState<number | null>(null);
  const [isTestingConnection, setIsTestingConnection] = useState(false);
  const [isCreatingConnection, setIsCreatingConnection] = useState(false);
  const [isExecutingQuery, setIsExecutingQuery] = useState(false);
  const [isCreatingExportJob, setIsCreatingExportJob] = useState(false);
  const [isLoadingTablePreview, setIsLoadingTablePreview] = useState(false);
  const [isExplainingQuery, setIsExplainingQuery] = useState(false);
  const [isAnalyzingPlan, setIsAnalyzingPlan] = useState(false);
  const [isRecommendingIndexes, setIsRecommendingIndexes] = useState(false);
  const [isAnalyzingSqlError, setIsAnalyzingSqlError] = useState(false);
  const [isGeneratingSql, setIsGeneratingSql] = useState(false);
  const [explainFeedback, setExplainFeedback] = useState<FeedbackState | null>(null);
  const [planAnalysisFeedback, setPlanAnalysisFeedback] = useState<FeedbackState | null>(null);
  const [indexRecommendationFeedback, setIndexRecommendationFeedback] =
    useState<FeedbackState | null>(null);
  const [sqlErrorAnalysisFeedback, setSqlErrorAnalysisFeedback] =
    useState<FeedbackState | null>(null);
  const [previewPage, setPreviewPage] = useState(1);
  const [previewPageSize, setPreviewPageSize] = useState(100);
  const [resultSource, setResultSource] = useState<"query" | "table-preview" | null>(null);

  const resetPlanArtifacts = () => {
    setExplainResult(null);
    setExplainFeedback(null);
    setPlanAnalysisResult(null);
    setPlanAnalysisFeedback(null);
    setIndexRecommendationResult(null);
    setIndexRecommendationFeedback(null);
  };

  const resetSqlErrorArtifacts = (clearContext: boolean = true) => {
    setSqlErrorAnalysisResult(null);
    setSqlErrorAnalysisFeedback(null);
    if (clearContext) {
      setLastQueryErrorContext(null);
    }
  };

  const resetTableBrowser = () => {
    setTables([]);
    setSelectedTable(null);
    setTableFeedback(null);
    setTableDetailFeedback(null);
    setTableRelationsFeedback(null);
    setIndexRecommendationResult(null);
    setIndexRecommendationFeedback(null);
    setPreviewPage(1);
    setPreviewPageSize(100);
    setTablePreviewResult(null);
    setTableDetailResult(null);
    setTableRelationsResult(null);
    setResultSource((current) => (current === "table-preview" ? null : current));
  };

  const updateSql = (nextSql: string) => {
    setSql(nextSql);
    resetPlanArtifacts();
    resetSqlErrorArtifacts();
  };

  const syncWorkspaceDefaults = (currentDbType: DatabaseType, nextDbType: DatabaseType) => {
    if (sql === getDefaultSql(currentDbType)) {
      setSql(getDefaultSql(nextDbType));
    }
    if (metadataText === getDefaultMetadataText(currentDbType)) {
      setMetadataText(getDefaultMetadataText(nextDbType));
    }
  };

  const loadQueryHistory = async () => {
    setIsLoadingHistory(true);

    try {
      const response = await api.listQueryHistory();
      setQueryHistory(response.history);
    } catch (error) {
      setHistoryFeedback({
        tone: "error",
        text: `Could not load query history. ${formatError(error)}`,
      });
    } finally {
      setIsLoadingHistory(false);
    }
  };

  const loadFavoriteQueries = async () => {
    setIsLoadingFavorites(true);

    try {
      const response = await api.listFavoriteQueries();
      setFavoriteQueries(sortFavoriteQueries(response.favorites));
    } catch (error) {
      setFavoriteFeedback({
        tone: "error",
        text: `Could not load favorite queries. ${formatError(error)}`,
      });
    } finally {
      setIsLoadingFavorites(false);
    }
  };

  useEffect(() => {
    const loadProfiles = async () => {
      setIsLoadingProfiles(true);

      try {
        const response = await api.listProfiles();
        setProfiles(sortProfiles(response.profiles));
      } catch (error) {
        setConnectionFeedback({
          tone: "error",
          text: `Could not load saved profiles. ${formatError(error)}`,
        });
      } finally {
        setIsLoadingProfiles(false);
      }
    };

    void loadProfiles();
    void loadFavoriteQueries();
    void loadQueryHistory();
  }, []);

  useEffect(() => {
    const loadTables = async () => {
      if (!activeConnection) {
        resetTableBrowser();
        return;
      }

      setIsLoadingTables(true);
      setTables([]);
      setSelectedTable(null);
      setTablePreviewResult(null);
      setTableDetailResult(null);
      setTableRelationsResult(null);
      setPreviewPage(1);
      setTableFeedback({
        tone: "info",
        text: `Loading tables for ${activeConnection.name}...`,
      });
      setTableDetailFeedback(null);
      setTableRelationsFeedback(null);

      try {
        const response = await api.listTables(activeConnection.connection_id);
        setTables(response.items);
        setTableFeedback({
          tone: "success",
          text:
            response.items.length > 0
              ? `Loaded ${response.items.length} table(s). Click one to preview rows.`
              : "No tables were found in the current schema.",
        });
      } catch (error) {
        setTableFeedback({
          tone: "error",
          text: `Could not load tables. ${formatError(error)}`,
        });
      } finally {
        setIsLoadingTables(false);
      }
    };

    void loadTables();
  }, [activeConnection?.connection_id]);

  useEffect(() => {
    if (!exportJob || !["pending", "running"].includes(exportJob.status)) {
      return;
    }

    let cancelled = false;
    const timer = window.setTimeout(async () => {
      try {
        const response = await api.getExportJob(exportJob.export_id);
        if (cancelled) {
          return;
        }

        setExportJob(response);
        if (response.status === "completed") {
          setExportFeedback({
            tone: "success",
            text: `Export completed with ${response.row_count} row(s). Download the CSV when ready.`,
          });
        } else if (response.status === "failed") {
          setExportFeedback({
            tone: "error",
            text: response.error_message ?? "The export job failed.",
          });
        }
      } catch (error) {
        if (cancelled) {
          return;
        }
        setExportFeedback({ tone: "error", text: formatError(error) });
      }
    }, 1000);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [exportJob]);

  const updateConnectionForm = <Key extends keyof ConnectionFormState>(
    field: Key,
    value: ConnectionFormState[Key],
  ) => {
    if (field === "dbType") {
      const nextDbType = value as DatabaseType;
      const currentDbType = connectionForm.dbType;
      const previousDefaults = getConnectionDefaults(currentDbType);
      const nextDefaults = getConnectionDefaults(nextDbType);

      setConnectionForm((current) => ({
        ...current,
        dbType: nextDbType,
        name: current.name === previousDefaults.name ? nextDefaults.name : current.name,
        port: current.port === previousDefaults.port ? nextDefaults.port : current.port,
        database: current.database === previousDefaults.database ? nextDefaults.database : current.database,
        user: current.user === previousDefaults.user ? nextDefaults.user : current.user,
        ssl: nextDbType === "oracle" ? false : current.ssl,
      }));

      syncWorkspaceDefaults(currentDbType, nextDbType);
    } else {
      setConnectionForm((current) => ({ ...current, [field]: value }));
    }

    setActiveConnection(null);
    setConnectionFeedback(null);
    resetPlanArtifacts();
    resetSqlErrorArtifacts();
    resetTableBrowser();
  };

  const handleProfileSelect = (profileId: string) => {
    if (!profileId) {
      setSelectedProfileId(null);
      setConnectionFeedback(null);
      return;
    }

    const profile = profiles.find((candidate) => candidate.profile_id === Number(profileId));
    if (!profile) {
      setConnectionFeedback({ tone: "error", text: "The selected profile could not be found." });
      return;
    }

    syncWorkspaceDefaults(connectionForm.dbType, profile.db_type);
    setConnectionForm(buildConnectionFormFromProfile(profile));
    setSelectedProfileId(profile.profile_id);
    setActiveConnection(null);
    resetPlanArtifacts();
    resetSqlErrorArtifacts();
    resetTableBrowser();
    setConnectionFeedback({
      tone: "info",
      text: `Loaded profile "${profile.profile_name}". Enter the password to test or connect.`,
    });
  };

  const handleSaveProfile = async () => {
    const validationError = validateProfileForm(connectionForm);
    if (validationError) {
      setConnectionFeedback({ tone: "error", text: validationError });
      return;
    }

    setIsSavingProfile(true);
    setConnectionFeedback({ tone: "info", text: "Saving connection profile..." });

    try {
      const profile = await api.createProfile(toProfilePayload(connectionForm));
      setProfiles((current) => sortProfiles([...current, profile]));
      setSelectedProfileId(profile.profile_id);
      setConnectionFeedback({
        tone: "success",
        text: `Saved profile "${profile.profile_name}". Password was not stored.`,
      });
    } catch (error) {
      setConnectionFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsSavingProfile(false);
    }
  };

  const handleUpdateProfile = async () => {
    if (selectedProfileId === null) {
      setConnectionFeedback({ tone: "error", text: "Select a saved profile before updating it." });
      return;
    }

    const validationError = validateProfileForm(connectionForm);
    if (validationError) {
      setConnectionFeedback({ tone: "error", text: validationError });
      return;
    }

    setIsUpdatingProfile(true);
    setConnectionFeedback({ tone: "info", text: "Updating connection profile..." });

    try {
      const profile = await api.updateProfile(selectedProfileId, toProfilePayload(connectionForm));
      setProfiles((current) =>
        sortProfiles(current.map((item) => (item.profile_id === profile.profile_id ? profile : item))),
      );
      setConnectionFeedback({
        tone: "success",
        text: `Updated profile "${profile.profile_name}". Password was not stored.`,
      });
    } catch (error) {
      setConnectionFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsUpdatingProfile(false);
    }
  };

  const handleDeleteProfile = async () => {
    if (selectedProfileId === null) {
      setConnectionFeedback({ tone: "error", text: "Select a saved profile before deleting it." });
      return;
    }

    const profile = profiles.find((candidate) => candidate.profile_id === selectedProfileId);
    setIsDeletingProfile(true);
    setConnectionFeedback({ tone: "info", text: "Deleting connection profile..." });

    try {
      await api.deleteProfile(selectedProfileId);
      setProfiles((current) => current.filter((item) => item.profile_id !== selectedProfileId));
      setSelectedProfileId(null);
      setConnectionFeedback({
        tone: "success",
        text: `Deleted profile "${profile?.profile_name ?? selectedProfileId}".`,
      });
    } catch (error) {
      setConnectionFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsDeletingProfile(false);
    }
  };

  const handleConnectionTest = async () => {
    setIsTestingConnection(true);
    setConnectionFeedback({
      tone: "info",
      text: `Testing ${getDialectLabel(connectionForm.dbType)} connectivity...`,
    });

    try {
      const response = await api.testConnection(toPayload(connectionForm, selectedProfileId));
      setConnectionFeedback({ tone: "success", text: response.message });
    } catch (error) {
      setConnectionFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsTestingConnection(false);
    }
  };

  const handleConnectionCreate = async () => {
    setIsCreatingConnection(true);
    setConnectionFeedback({ tone: "info", text: "Creating pooled connection..." });

    try {
      const response = await api.createConnection(toPayload(connectionForm, selectedProfileId));
      setActiveConnection(response);
      setConnectionFeedback({
        tone: "success",
        text: `${response.message} Active session: ${response.connection_id}`,
      });
      resetPlanArtifacts();
      resetSqlErrorArtifacts();
    } catch (error) {
      setActiveConnection(null);
      setConnectionFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsCreatingConnection(false);
    }
  };

  const handleExecuteQuery = async () => {
    if (!activeConnection) {
      setQueryFeedback({ tone: "error", text: "Create a connection pool before executing a query." });
      return;
    }

    setIsExecutingQuery(true);
    resetSqlErrorArtifacts();
    setQueryFeedback({ tone: "info", text: "Running safe SELECT query..." });

    try {
      const response = await api.executeQuery({
        connection_id: activeConnection.connection_id,
        sql,
      });
      startTransition(() => {
        setQueryResult(response);
        setLastExecutedQuerySql(sql);
        setExportJob(null);
        setExportFeedback(null);
        setResultSource("query");
        setQueryFeedback({
          tone: "success",
          text: `Query finished with ${response.row_count} row(s).`,
        });
      });
      setLastQueryErrorContext(null);
    } catch (error) {
      const errorMessage = formatError(error);
      setQueryFeedback({ tone: "error", text: errorMessage });
      setLastQueryErrorContext({
        dbType: activeConnection.db_type,
        sqlText: sql,
        errorMessage,
      });
    } finally {
      setIsExecutingQuery(false);
      await loadQueryHistory();
    }
  };

  const handleCreateExportJob = async () => {
    if (!activeConnection || !queryResult || !lastExecutedQuerySql || resultSource !== "query") {
      setExportFeedback({
        tone: "error",
        text: "Run a query successfully before starting a large CSV export.",
      });
      return;
    }

    setIsCreatingExportJob(true);
    setExportFeedback({
      tone: "info",
      text: "Creating a background export job for the most recently executed query...",
    });

    try {
      const response = await api.createExportJob({
        connection_id: activeConnection.connection_id,
        sql: lastExecutedQuerySql,
      });
      setExportJob(response);
      setExportFeedback({
        tone: "info",
        text: "Export job created. The server will generate the CSV in the background.",
      });
    } catch (error) {
      setExportFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsCreatingExportJob(false);
    }
  };

  const handleDownloadExport = (exportId: string) => {
    const link = document.createElement("a");
    link.href = api.getExportDownloadUrl(exportId);
    document.body.append(link);
    link.click();
    link.remove();
  };

  const loadTablePreview = async (
    table: TableListItem,
    nextPage: number,
    nextPageSize: number,
  ) => {
    if (!activeConnection) {
      setTableFeedback({
        tone: "error",
        text: "Create a connection pool before previewing a table.",
      });
      return;
    }

    setIsLoadingTablePreview(true);
    setTableFeedback({
      tone: "info",
      text: `Loading preview rows for ${table.schema_name}.${table.table_name}...`,
    });

    try {
      const response = await api.previewTable({
        connection_id: activeConnection.connection_id,
        profile_id: activeConnection.profile_id ?? undefined,
        db_type: activeConnection.db_type,
        schema_name: table.schema_name,
        table_name: table.table_name,
        page: nextPage,
        page_size: nextPageSize,
      });
      startTransition(() => {
        setSelectedTable(table);
        setPreviewPage(nextPage);
        setPreviewPageSize(nextPageSize);
        setTablePreviewResult(response);
        setResultSource("table-preview");
        setTableFeedback({
          tone: "success",
          text: `Previewed ${table.schema_name}.${table.table_name} page ${nextPage}.`,
        });
      });
    } catch (error) {
      setTableFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsLoadingTablePreview(false);
    }
  };

  const loadTableDetail = async (table: TableListItem) => {
    if (!activeConnection) {
      setTableDetailFeedback({
        tone: "error",
        text: "Create a connection pool before inspecting table metadata.",
      });
      return;
    }

    setIsLoadingTableDetail(true);
    setTableDetailFeedback({
      tone: "info",
      text: `Loading metadata for ${table.schema_name}.${table.table_name}...`,
    });

    try {
      const response = await api.getTableDetail({
        connection_id: activeConnection.connection_id,
        profile_id: activeConnection.profile_id ?? undefined,
        db_type: activeConnection.db_type,
        schema_name: table.schema_name,
        table_name: table.table_name,
      });
      startTransition(() => {
        setTableDetailResult(response);
        setTableDetailFeedback({
          tone: "success",
          text: `Loaded metadata for ${table.schema_name}.${table.table_name}.`,
        });
      });
    } catch (error) {
      setTableDetailFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsLoadingTableDetail(false);
    }
  };

  const loadTableRelations = async (table: TableListItem) => {
    if (!activeConnection) {
      setTableRelationsFeedback({
        tone: "error",
        text: "Create a connection pool before inspecting table relations.",
      });
      return;
    }

    setIsLoadingTableRelations(true);
    setTableRelationsFeedback({
      tone: "info",
      text: `Loading relations for ${table.schema_name}.${table.table_name}...`,
    });

    try {
      const response = await api.getTableRelations({
        connection_id: activeConnection.connection_id,
        profile_id: activeConnection.profile_id ?? undefined,
        db_type: activeConnection.db_type,
        schema_name: table.schema_name,
        table_name: table.table_name,
      });
      startTransition(() => {
        setTableRelationsResult(response);
        setTableRelationsFeedback({
          tone: "success",
          text: `Loaded relations for ${table.schema_name}.${table.table_name}.`,
        });
      });
    } catch (error) {
      setTableRelationsFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsLoadingTableRelations(false);
    }
  };

  const handleTableSelect = async (table: TableListItem) => {
    setSelectedTable(table);
    setTableDetailResult(null);
    setTableRelationsResult(null);
    setIndexRecommendationResult(null);
    setIndexRecommendationFeedback(null);
    await Promise.all([
      loadTablePreview(table, 1, previewPageSize),
      loadTableDetail(table),
      loadTableRelations(table),
    ]);
  };

  const handlePreviewPreviousPage = async () => {
    if (!selectedTable || previewPage <= 1) {
      return;
    }
    await loadTablePreview(selectedTable, previewPage - 1, previewPageSize);
  };

  const handlePreviewNextPage = async () => {
    if (!selectedTable) {
      return;
    }
    await loadTablePreview(selectedTable, previewPage + 1, previewPageSize);
  };

  const handlePreviewPageSizeChange = async (nextPageSize: number) => {
    if (!Number.isFinite(nextPageSize)) {
      return;
    }

    if (!selectedTable) {
      setPreviewPageSize(nextPageSize);
      setPreviewPage(1);
      return;
    }

    await loadTablePreview(selectedTable, 1, nextPageSize);
  };

  const handleExplainQuery = async () => {
    if (!activeConnection) {
      setExplainFeedback({
        tone: "error",
        text: "Create a connection pool before requesting an explain plan.",
      });
      return;
    }

    setIsExplainingQuery(true);
    setExplainResult(null);
    setPlanAnalysisResult(null);
    setPlanAnalysisFeedback(null);
    setIndexRecommendationResult(null);
    setIndexRecommendationFeedback(null);
    setExplainFeedback({
      tone: "info",
      text: "Fetching a safe execution plan...",
    });

    try {
      const response = await api.explainQuery({
        connection_id: activeConnection.connection_id,
        sql,
      });
      startTransition(() => {
        setExplainResult(response);
        setExplainFeedback({
          tone: "success",
          text: `Explain plan returned ${response.plan_lines.length} line(s).`,
        });
      });
    } catch (error) {
      setExplainFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsExplainingQuery(false);
    }
  };

  const handleAnalyzePlan = async () => {
    if (!explainResult) {
      setPlanAnalysisFeedback({
        tone: "error",
        text: "Run Explain before requesting AI analysis.",
      });
      return;
    }

    setIsAnalyzingPlan(true);
    setPlanAnalysisFeedback({
      tone: "info",
      text: "Analyzing the current execution plan with AI guidance...",
    });

    try {
      const response = await api.analyzePlan({
        db_type: activeConnection?.db_type ?? connectionForm.dbType,
        original_sql: explainResult.explained_sql,
        explain_plan_text: explainResult.plan_lines.join("\n"),
      });
      startTransition(() => {
        setPlanAnalysisResult(response);
        setPlanAnalysisFeedback({
          tone: "success",
          text: "AI execution-plan analysis is ready. Review it as advisory guidance only.",
        });
      });
    } catch (error) {
      setPlanAnalysisFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsAnalyzingPlan(false);
    }
  };

  const handleRecommendIndexes = async () => {
    if (!explainResult) {
      setIndexRecommendationFeedback({
        tone: "error",
        text: "Run Explain before requesting AI index recommendations.",
      });
      return;
    }

    setIsRecommendingIndexes(true);
    setIndexRecommendationFeedback({
      tone: "info",
      text: "Reviewing the current plan and metadata for advisory index ideas...",
    });

    try {
      const response = await api.recommendIndexes({
        db_type: activeConnection?.db_type ?? connectionForm.dbType,
        original_sql: explainResult.explained_sql,
        explain_plan_text: explainResult.plan_lines.join("\n"),
        table_metadata: formatTableMetadataForAi(tableDetailResult),
        existing_indexes: formatExistingIndexesForAi(tableDetailResult),
      });
      startTransition(() => {
        setIndexRecommendationResult(response);
        setIndexRecommendationFeedback({
          tone: "success",
          text: "AI index recommendations are ready. Treat them as reference-only guidance and review them manually.",
        });
      });
    } catch (error) {
      setIndexRecommendationFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsRecommendingIndexes(false);
    }
  };

  const handleAnalyzeSqlError = async () => {
    if (!lastQueryErrorContext) {
      setSqlErrorAnalysisFeedback({
        tone: "error",
        text: "Run a query and wait for a failure before requesting AI error analysis.",
      });
      return;
    }

    setIsAnalyzingSqlError(true);
    setSqlErrorAnalysisFeedback({
      tone: "info",
      text: "Analyzing the most recent query failure with AI guidance...",
    });

    try {
      const response = await api.analyzeSqlError({
        db_type: lastQueryErrorContext.dbType,
        sql_text: lastQueryErrorContext.sqlText,
        error_message: lastQueryErrorContext.errorMessage,
        relevant_table_metadata: tableDetailResult ? formatTableMetadataForAi(tableDetailResult) : undefined,
      });
      startTransition(() => {
        setSqlErrorAnalysisResult(response);
        setSqlErrorAnalysisFeedback({
          tone: "success",
          text: "AI SQL error analysis is ready. Review it as advisory guidance only.",
        });
      });
    } catch (error) {
      setSqlErrorAnalysisFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsAnalyzingSqlError(false);
    }
  };

  const handleApplySuggestedSql = (sqlText: string) => {
    updateSql(sqlText);
    setQueryFeedback({
      tone: "info",
      text: "Applied the AI-suggested SQL to the editor. Review it before executing.",
    });
  };

  const handleHistorySelect = (entry: QueryHistoryEntry) => {
    setSelectedHistoryId(entry.id);
    updateSql(entry.sql_text);
    setHistoryFeedback({
      tone: "info",
      text: `Loaded query #${entry.id} into the SQL editor.`,
    });
  };

  const handleSaveFavorite = async () => {
    const validationError = validateFavoriteForm(favoriteTitle, sql);
    if (validationError) {
      setFavoriteFeedback({ tone: "error", text: validationError });
      return;
    }

    const favoriteProfileId = activeConnection?.profile_id ?? selectedProfileId ?? null;
    const favoriteDbType = activeConnection?.db_type ?? connectionForm.dbType;

    setIsSavingFavorite(true);
    setFavoriteFeedback({ tone: "info", text: "Saving favorite query..." });

    try {
      const favorite = await api.createFavoriteQuery(
        toFavoritePayload(sql, favoriteTitle, favoriteDbType, favoriteProfileId),
      );
      setFavoriteQueries((current) => sortFavoriteQueries([...current, favorite]));
      setSelectedFavoriteId(favorite.id);
      setFavoriteTitle(favorite.title);
      setFavoriteFeedback({
        tone: "success",
        text: `Saved favorite "${favorite.title}". Loading it later will not execute SQL automatically.`,
      });
    } catch (error) {
      setFavoriteFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsSavingFavorite(false);
    }
  };

  const handleUpdateFavorite = async () => {
    if (selectedFavoriteId === null) {
      setFavoriteFeedback({
        tone: "error",
        text: "Select a saved favorite before updating it.",
      });
      return;
    }

    const validationError = validateFavoriteForm(favoriteTitle, sql);
    if (validationError) {
      setFavoriteFeedback({ tone: "error", text: validationError });
      return;
    }

    const favoriteProfileId = activeConnection?.profile_id ?? selectedProfileId ?? null;
    const favoriteDbType = activeConnection?.db_type ?? connectionForm.dbType;

    setIsUpdatingFavorite(true);
    setFavoriteFeedback({ tone: "info", text: "Updating favorite query..." });

    try {
      const favorite = await api.updateFavoriteQuery(
        selectedFavoriteId,
        toFavoritePayload(sql, favoriteTitle, favoriteDbType, favoriteProfileId),
      );
      setFavoriteQueries((current) =>
        sortFavoriteQueries(
          current.map((item) => (item.id === favorite.id ? favorite : item)),
        ),
      );
      setFavoriteTitle(favorite.title);
      setFavoriteFeedback({
        tone: "success",
        text: `Updated favorite "${favorite.title}".`,
      });
    } catch (error) {
      setFavoriteFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsUpdatingFavorite(false);
    }
  };

  const handleFavoriteSelect = (favorite: FavoriteQuery) => {
    setSelectedFavoriteId(favorite.id);
    setFavoriteTitle(favorite.title);
    updateSql(favorite.sql_text);
    setFavoriteFeedback({
      tone: "info",
      text: `Loaded favorite "${favorite.title}" into the SQL editor. Execute remains manual.`,
    });
  };

  const handleFavoriteDelete = async (favoriteId: number) => {
    setDeletingFavoriteId(favoriteId);

    try {
      await api.deleteFavoriteQuery(favoriteId);
      setFavoriteQueries((current) => current.filter((favorite) => favorite.id !== favoriteId));
      if (selectedFavoriteId === favoriteId) {
        setSelectedFavoriteId(null);
        setFavoriteTitle("");
      }
      setFavoriteFeedback({
        tone: "success",
        text: `Deleted favorite query #${favoriteId}.`,
      });
    } catch (error) {
      setFavoriteFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setDeletingFavoriteId(null);
    }
  };

  const handleHistoryDelete = async (historyId: number) => {
    setDeletingHistoryId(historyId);

    try {
      await api.deleteQueryHistory(historyId);
      setQueryHistory((current) => current.filter((entry) => entry.id !== historyId));
      if (selectedHistoryId === historyId) {
        setSelectedHistoryId(null);
      }
      setHistoryFeedback({
        tone: "success",
        text: `Deleted query history entry #${historyId}.`,
      });
    } catch (error) {
      setHistoryFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setDeletingHistoryId(null);
    }
  };

  const handleGenerateSql = async () => {
    if (!aiPrompt.trim()) {
      setAiFeedback({ tone: "error", text: "Enter a natural language request for AI SQL generation." });
      return;
    }

    if (!metadataText.trim()) {
      setAiFeedback({ tone: "error", text: "Provide relevant table and column metadata." });
      return;
    }

    const targetDbType = activeConnection?.db_type ?? connectionForm.dbType;

    setIsGeneratingSql(true);
    setAiFeedback({ tone: "info", text: "Generating SQL from the provided request and metadata..." });

    try {
      const response = await api.generateSql({
        request: aiPrompt,
        metadata_text: metadataText,
        database_type: targetDbType,
        dialect: getDialectLabel(targetDbType),
      });
      startTransition(() => {
        setAiResult(response);
        updateSql(response.sql);
        setAiFeedback({
          tone: "success",
          text: "Generated SQL was inserted into the editor. It was not executed.",
        });
      });
    } catch (error) {
      setAiFeedback({ tone: "error", text: formatError(error) });
    } finally {
      setIsGeneratingSql(false);
    }
  };

  const effectiveDbType = activeConnection?.db_type ?? connectionForm.dbType;
  const activeGridResult = resultSource === "table-preview" ? tablePreviewResult : queryResult;
  const isResultGridLoading =
    resultSource === "table-preview" ? isLoadingTablePreview : isExecutingQuery;
  const selectedTableKey = selectedTable ? tableKey(selectedTable) : null;
  const canGoPrevious = selectedTable !== null && previewPage > 1;
  const canGoNext =
    selectedTable !== null &&
    tablePreviewResult !== null &&
    tablePreviewResult.row_count >= previewPageSize;
  const selectedFavorite =
    favoriteQueries.find((favorite) => favorite.id === selectedFavoriteId) ?? null;
  const exportJobIsActive =
    exportJob?.status === "pending" || exportJob?.status === "running";
  const canExportAll =
    activeConnection !== null &&
    resultSource === "query" &&
    queryResult !== null &&
    lastExecutedQuerySql !== null;
  const canRecommendIndexes = explainResult !== null;
  const canAnalyzeSqlError = lastQueryErrorContext !== null;

  return (
    <main className="app-shell">
      <section className="hero">
        <div>
          <p className="eyebrow">AI DB Client MVP</p>
          <h1>Safe SQL workspace for PostgreSQL and Oracle</h1>
          <p className="hero-copy">
            Test a database connection, create a pooled session, and run validated SELECT
            statements without leaving the browser.
          </p>
        </div>
        <div className="hero-meta">
          <span className={`status-chip ${activeConnection ? "is-connected" : ""}`}>
            {activeConnection ? "Connection ready" : "Not connected"}
          </span>
          <p>
            Dangerous SQL is blocked on the backend. If a query has no top-level row cap, the
            backend appends <code>{getDefaultLimitLabel(effectiveDbType)}</code>.
          </p>
        </div>
      </section>

      <section className="layout-grid">
        <ConnectionPanel
          form={connectionForm}
          profiles={profiles}
          selectedProfileId={selectedProfileId}
          feedback={connectionFeedback}
          activeConnection={activeConnection}
          isLoadingProfiles={isLoadingProfiles}
          isSavingProfile={isSavingProfile}
          isUpdatingProfile={isUpdatingProfile}
          isDeletingProfile={isDeletingProfile}
          isTesting={isTestingConnection}
          isCreating={isCreatingConnection}
          onFieldChange={updateConnectionForm}
          onProfileSelect={handleProfileSelect}
          onSaveProfile={handleSaveProfile}
          onUpdateProfile={handleUpdateProfile}
          onDeleteProfile={handleDeleteProfile}
          onTest={handleConnectionTest}
          onCreate={handleConnectionCreate}
        />

        <div className="workspace-stack">
          <AiPromptPanel
            prompt={aiPrompt}
            metadataText={metadataText}
            feedback={aiFeedback}
            result={aiResult}
            isGenerating={isGeneratingSql}
            onPromptChange={setAiPrompt}
            onMetadataChange={setMetadataText}
            onGenerate={handleGenerateSql}
          />

          <SqlEditorPanel
            sql={sql}
            favoriteTitle={favoriteTitle}
            onSqlChange={updateSql}
            onFavoriteTitleChange={setFavoriteTitle}
            onSaveFavorite={handleSaveFavorite}
            onUpdateFavorite={handleUpdateFavorite}
            onExecute={handleExecuteQuery}
            onExplain={handleExplainQuery}
            isSavingFavorite={isSavingFavorite}
            isUpdatingFavorite={isUpdatingFavorite}
            isExecuting={isExecutingQuery}
            isExplaining={isExplainingQuery}
            feedback={queryFeedback}
            activeConnectionName={activeConnection?.name ?? null}
            selectedFavoriteLabel={selectedFavorite?.title ?? null}
            lastExecutedSql={queryResult?.executed_sql ?? null}
          />

          <SqlErrorAnalysisPanel
            result={sqlErrorAnalysisResult}
            feedback={sqlErrorAnalysisFeedback}
            loading={isAnalyzingSqlError}
            canAnalyze={canAnalyzeSqlError}
            onAnalyze={handleAnalyzeSqlError}
            onApplySuggestedSql={handleApplySuggestedSql}
          />

          <ExplainPlanPanel
            result={explainResult}
            feedback={explainFeedback}
            loading={isExplainingQuery}
          />

          <PlanAnalysisPanel
            result={planAnalysisResult}
            feedback={planAnalysisFeedback}
            loading={isAnalyzingPlan}
            canAnalyze={explainResult !== null}
            onAnalyze={handleAnalyzePlan}
          />

          <IndexRecommendationPanel
            result={indexRecommendationResult}
            feedback={indexRecommendationFeedback}
            loading={isRecommendingIndexes}
            canRecommend={canRecommendIndexes}
            selectedTableLabel={selectedTableKey}
            onRecommend={handleRecommendIndexes}
          />
        </div>
      </section>

      <section className="history-results-grid">
        <div className="side-panel-stack">
          <TableBrowserPanel
            tables={tables}
            selectedTable={selectedTable}
            selectedTableKey={selectedTableKey}
            feedback={tableFeedback}
            detailFeedback={tableDetailFeedback}
            relationsFeedback={tableRelationsFeedback}
            detail={tableDetailResult}
            relations={tableRelationsResult}
            activeConnectionName={activeConnection?.name ?? null}
            isLoadingTables={isLoadingTables}
            isLoadingPreview={isLoadingTablePreview}
            isLoadingDetail={isLoadingTableDetail}
            isLoadingRelations={isLoadingTableRelations}
            previewPage={previewPage}
            previewPageSize={previewPageSize}
            canGoPrevious={canGoPrevious}
            canGoNext={canGoNext}
            onSelectTable={handleTableSelect}
            onPreviousPage={handlePreviewPreviousPage}
            onNextPage={handlePreviewNextPage}
            onPageSizeChange={handlePreviewPageSizeChange}
          />

          <FavoriteQueriesPanel
            favorites={favoriteQueries}
            profiles={profiles}
            selectedFavoriteId={selectedFavoriteId}
            feedback={favoriteFeedback}
            isLoading={isLoadingFavorites}
            deletingFavoriteId={deletingFavoriteId}
            onSelect={handleFavoriteSelect}
            onDelete={handleFavoriteDelete}
          />

          <QueryHistoryPanel
            history={queryHistory}
            profiles={profiles}
            selectedHistoryId={selectedHistoryId}
            feedback={historyFeedback}
            isLoading={isLoadingHistory}
            deletingHistoryId={deletingHistoryId}
            onSelect={handleHistorySelect}
            onDelete={handleHistoryDelete}
          />
        </div>

        <QueryResultsTable
          result={activeGridResult}
          loading={isResultGridLoading}
          resultSource={resultSource}
          exportJob={exportJob}
          exportFeedback={exportFeedback}
          isCreatingExportJob={isCreatingExportJob}
          canExportAll={canExportAll}
          isExportJobActive={exportJobIsActive}
          onExportAll={handleCreateExportJob}
          onDownloadExport={handleDownloadExport}
        />
      </section>
    </main>
  );
}
