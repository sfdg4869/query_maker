import { StatusMessage } from "./StatusMessage";
import type { ConnectionProfile, QueryHistoryEntry } from "../types/api";

interface FeedbackState {
  tone: "success" | "error" | "info";
  text: string;
}

interface QueryHistoryPanelProps {
  history: QueryHistoryEntry[];
  profiles: ConnectionProfile[];
  selectedHistoryId: number | null;
  feedback: FeedbackState | null;
  isLoading: boolean;
  deletingHistoryId: number | null;
  onSelect: (entry: QueryHistoryEntry) => void;
  onDelete: (historyId: number) => Promise<void>;
}

function formatExecutedAt(value: string): string {
  return new Date(value).toLocaleString();
}

function getProfileLabel(
  entry: QueryHistoryEntry,
  profiles: ConnectionProfile[],
): string {
  if (entry.profile_id === null) {
    return "Manual session";
  }

  const matchedProfile = profiles.find((profile) => profile.profile_id === entry.profile_id);
  if (matchedProfile) {
    return matchedProfile.profile_name;
  }

  return `Profile #${entry.profile_id}`;
}

function toSqlPreview(sqlText: string): string {
  return sqlText.replace(/\s+/g, " ").trim();
}

export function QueryHistoryPanel({
  history,
  profiles,
  selectedHistoryId,
  feedback,
  isLoading,
  deletingHistoryId,
  onSelect,
  onDelete,
}: QueryHistoryPanelProps) {
  const selectedEntry =
    history.find((entry) => entry.id === selectedHistoryId) ?? null;

  return (
    <section className="card panel" data-testid="query-history-panel">
      <div className="panel-header">
        <div>
          <p className="panel-label">History</p>
          <h2>Query execution log</h2>
        </div>
        <span className="panel-caption">Only actual DB execution attempts are stored</span>
      </div>

      {feedback ? <StatusMessage tone={feedback.tone} text={feedback.text} /> : null}

      {isLoading && history.length === 0 ? (
        <div className="empty-state">Loading the most recent query executions.</div>
      ) : null}

      {!isLoading && history.length === 0 ? (
        <div className="empty-state">
          No query history yet. Only queries executed through the Execute button are stored.
        </div>
      ) : null}

      {history.length > 0 ? (
        <div className="history-list">
          {history.map((entry) => {
            const isSelected = entry.id === selectedHistoryId;
            return (
              <div
                key={entry.id}
                className={`history-item ${isSelected ? "is-selected" : ""}`}
              >
                <button
                  type="button"
                  className="history-item-button"
                  onClick={() => onSelect(entry)}
                >
                  <div className="history-item-top">
                    <strong>#{entry.id}</strong>
                    <span
                      className={`history-pill ${
                        entry.success ? "success" : "error"
                      }`}
                    >
                      {entry.success ? "Success" : "Failed"}
                    </span>
                  </div>
                  <div className="history-meta">
                    <span>{entry.db_type}</span>
                    <span>{getProfileLabel(entry, profiles)}</span>
                    <span>{entry.execution_ms} ms</span>
                    <span>{entry.row_count} row(s)</span>
                  </div>
                  <code className="history-sql-preview">
                    {toSqlPreview(entry.sql_text)}
                  </code>
                  <span className="history-timestamp">
                    {formatExecutedAt(entry.executed_at)}
                  </span>
                </button>

                <button
                  type="button"
                  className="button secondary history-delete"
                  onClick={() => onDelete(entry.id)}
                  disabled={deletingHistoryId === entry.id}
                >
                  {deletingHistoryId === entry.id ? "Deleting..." : "Delete"}
                </button>
              </div>
            );
          })}
        </div>
      ) : null}

      {selectedEntry ? (
        <div className="history-detail">
          <div className="history-detail-meta">
            <p className="summary-label">Selected query</p>
            <span>{formatExecutedAt(selectedEntry.executed_at)}</span>
          </div>
          <code>{selectedEntry.sql_text}</code>
          {selectedEntry.error_message ? (
            <p className="history-error">{selectedEntry.error_message}</p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
