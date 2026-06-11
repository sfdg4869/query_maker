export type DatabaseType = "postgresql" | "oracle";

export interface DatabaseConnectionPayload {
  profile_id?: number;
  db_type: DatabaseType;
  name?: string;
  host: string;
  port: number;
  database: string;
  user: string;
  password: string;
  ssl: boolean;
}

export interface ConnectionTestResponse {
  ok: boolean;
  message: string;
}

export interface ConnectionCreateResponse {
  connection_id: string;
  profile_id: number | null;
  db_type: DatabaseType;
  name: string;
  host: string;
  port: number;
  database: string;
  user: string;
  message: string;
}

export interface ConnectionProfilePayload {
  profile_name: string;
  db_type: DatabaseType;
  host: string;
  port: number;
  database_name: string;
  username: string;
  ssl: boolean;
}

export interface ConnectionProfile {
  profile_id: number;
  profile_name: string;
  db_type: DatabaseType;
  host: string;
  port: number;
  database_name: string;
  username: string;
  ssl: boolean;
  created_at: string;
  updated_at: string;
}

export interface ConnectionProfileListResponse {
  profiles: ConnectionProfile[];
}

export interface FavoriteQueryPayload {
  profile_id?: number | null;
  title: string;
  sql_text: string;
  db_type: DatabaseType;
}

export interface FavoriteQuery {
  id: number;
  profile_id: number | null;
  title: string;
  sql_text: string;
  db_type: DatabaseType;
  created_at: string;
  updated_at: string;
}

export interface FavoriteQueryListResponse {
  favorites: FavoriteQuery[];
}

export interface TableListItem {
  schema_name: string;
  table_name: string;
}

export interface TableListResponse {
  tables: string[];
  items: TableListItem[];
}

export interface TablePreviewPayload {
  connection_id?: string;
  profile_id?: number;
  db_type: DatabaseType;
  schema_name: string;
  table_name: string;
  page?: number;
  page_size?: number;
}

export interface TablePreviewResponse {
  schema_name: string;
  table_name: string;
  page: number;
  page_size: number;
  row_count: number;
  columns: string[];
  rows: Array<Record<string, unknown>>;
}

export interface TableDetailPayload {
  connection_id?: string;
  profile_id?: number;
  db_type: DatabaseType;
  schema_name: string;
  table_name: string;
}

export interface TableRelationsPayload {
  connection_id?: string;
  profile_id?: number;
  db_type: DatabaseType;
  schema_name: string;
  table_name: string;
}

export interface TableDetailColumn {
  name: string;
  data_type: string;
  nullable: boolean;
  column_default: string | null;
  comment: string | null;
}

export interface TablePrimaryKey {
  name: string;
  columns: string[];
}

export interface TableForeignKey {
  name: string;
  columns: string[];
  referenced_schema_name: string;
  referenced_table_name: string;
  referenced_columns: string[];
}

export interface TableIndex {
  name: string;
  columns: string[];
  unique: boolean;
  primary: boolean;
}

export interface TableDetailResponse {
  schema_name: string;
  table_name: string;
  table_comment: string | null;
  columns: TableDetailColumn[];
  primary_keys: TablePrimaryKey[];
  foreign_keys: TableForeignKey[];
  indexes: TableIndex[];
}

export interface TableRelation {
  schema_name: string;
  table_name: string;
  constraint_name: string;
  foreign_key_columns: string[];
  referenced_columns: string[];
}

export interface TableRelationsResponse {
  schema_name: string;
  table_name: string;
  referenced_tables: TableRelation[];
  referencing_tables: TableRelation[];
}

export interface QueryExecutionPayload {
  connection_id: string;
  sql: string;
  timeout_seconds?: number;
}

export interface QueryExecutionResponse {
  executed_sql: string;
  columns: string[];
  rows: Array<Record<string, unknown>>;
  row_count: number;
  limit_applied: boolean;
}

export interface QueryExplainPayload {
  connection_id: string;
  sql: string;
  timeout_seconds?: number;
}

export interface QueryExplainResponse {
  explained_sql: string;
  plan_lines: string[];
  limit_applied: boolean;
}

export type ExportJobStatus = "pending" | "running" | "completed" | "failed";

export interface ExportCreatePayload {
  connection_id: string;
  sql: string;
  timeout_seconds?: number;
}

export interface ExportJobResponse {
  export_id: string;
  status: ExportJobStatus;
  row_count: number;
  row_limit: number;
  limit_applied: boolean;
  file_name: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  download_url: string | null;
}

export interface AnalyzePlanPayload {
  db_type: DatabaseType;
  original_sql: string;
  explain_plan_text: string;
}

export interface AnalyzePlanResponse {
  summary: string;
  detected_issues: string[];
  tuning_suggestions: string[];
  caution: string;
}

export interface RecommendIndexesPayload {
  db_type: DatabaseType;
  original_sql: string;
  explain_plan_text: string;
  table_metadata: string;
  existing_indexes: string;
}

export interface RecommendIndexesResponse {
  summary: string;
  recommended_indexes: string[];
  reason: string;
  expected_benefit: string[];
  risks: string[];
  caution: string;
}

export interface AnalyzeSqlErrorPayload {
  db_type: DatabaseType;
  sql_text: string;
  error_message: string;
  relevant_table_metadata?: string;
}

export interface AnalyzeSqlErrorResponse {
  summary: string;
  possible_causes: string[];
  suggested_fixes: string[];
  fixed_sql: string | null;
  caution: string;
}

export interface QueryHistoryEntry {
  id: number;
  profile_id: number | null;
  db_type: DatabaseType;
  sql_text: string;
  executed_at: string;
  execution_ms: number;
  success: boolean;
  error_message: string | null;
  row_count: number;
}

export interface QueryHistoryListResponse {
  history: QueryHistoryEntry[];
}

export interface GenerateSqlPayload {
  request: string;
  metadata_text: string;
  database_type?: DatabaseType;
  dialect?: string;
  additional_instructions?: string;
}

export interface GenerateSqlResponse {
  sql: string;
  explanation: string;
  assumptions: string[];
}
