import Editor from "@monaco-editor/react";

import { StatusMessage } from "./StatusMessage";

interface FeedbackState {
  tone: "success" | "error" | "info";
  text: string;
}

interface SqlEditorPanelProps {
  sql: string;
  favoriteTitle: string;
  onSqlChange: (value: string) => void;
  onFavoriteTitleChange: (value: string) => void;
  onSaveFavorite: () => Promise<void>;
  onUpdateFavorite: () => Promise<void>;
  onExecute: () => Promise<void>;
  onExplain: () => Promise<void>;
  isSavingFavorite: boolean;
  isUpdatingFavorite: boolean;
  isExecuting: boolean;
  isExplaining: boolean;
  feedback: FeedbackState | null;
  activeConnectionName: string | null;
  selectedFavoriteLabel: string | null;
  lastExecutedSql: string | null;
}

export function SqlEditorPanel({
  sql,
  favoriteTitle,
  onSqlChange,
  onFavoriteTitleChange,
  onSaveFavorite,
  onUpdateFavorite,
  onExecute,
  onExplain,
  isSavingFavorite,
  isUpdatingFavorite,
  isExecuting,
  isExplaining,
  feedback,
  activeConnectionName,
  selectedFavoriteLabel,
  lastExecutedSql,
}: SqlEditorPanelProps) {
  return (
    <section className="card panel" data-testid="sql-editor-panel">
      <div className="panel-header">
        <div>
          <p className="panel-label">SQL Editor</p>
          <h2>Manual SELECT execution</h2>
        </div>
        <span className="panel-caption">{activeConnectionName ?? "Connect first to enable execution"}</span>
      </div>

      <div className="editor-toolbar">
        <div>
          <strong>Execution rules</strong>
          <p>Only safe SELECT statements are allowed. AI-generated SQL is inserted here but never executed automatically.</p>
        </div>
        <div className="editor-actions">
          <button
            type="button"
            className="button secondary"
            onClick={onExplain}
            disabled={isExplaining || isExecuting}
          >
            {isExplaining ? "Explaining..." : "Explain"}
          </button>
          <button
            type="button"
            className="button primary"
            onClick={onExecute}
            disabled={isExecuting || isExplaining}
          >
            {isExecuting ? "Executing..." : "Execute SELECT"}
          </button>
        </div>
      </div>

      <div className="editor-favorite-bar">
        <div>
          <strong>Favorite query</strong>
          <p>
            Save the current SQL for reuse. Loading a favorite only fills the editor and never
            executes it.
          </p>
        </div>
        <div className="favorite-editor-controls">
          <label className="stack-field favorite-title-field">
            <span>Favorite title</span>
            <input
              type="text"
              value={favoriteTitle}
              onChange={(event) => onFavoriteTitleChange(event.target.value)}
              placeholder="Recent customer orders"
            />
          </label>
          <div className="editor-actions">
            <button
              type="button"
              className="button secondary"
              onClick={onSaveFavorite}
              disabled={isSavingFavorite || isUpdatingFavorite}
            >
              {isSavingFavorite ? "Saving..." : "Save Favorite"}
            </button>
            <button
              type="button"
              className="button secondary"
              onClick={onUpdateFavorite}
              disabled={!selectedFavoriteLabel || isSavingFavorite || isUpdatingFavorite}
            >
              {isUpdatingFavorite ? "Updating..." : "Update Favorite"}
            </button>
          </div>
          <span className="favorite-selection-caption">
            {selectedFavoriteLabel
              ? `Selected: ${selectedFavoriteLabel}`
              : "Select a saved favorite to update it"}
          </span>
        </div>
      </div>

      <div className="editor-frame">
        <Editor
          height="360px"
          defaultLanguage="sql"
          language="sql"
          theme="vs"
          value={sql}
          onChange={(value) => onSqlChange(value ?? "")}
          options={{
            minimap: { enabled: false },
            ariaLabel: "SQL editor",
            fontSize: 14,
            fontFamily: "'IBM Plex Mono', 'Cascadia Code', Consolas, monospace",
            wordWrap: "on",
            automaticLayout: true,
            scrollBeyondLastLine: false,
            padding: { top: 14, bottom: 14 },
          }}
        />
      </div>

      {feedback ? <StatusMessage tone={feedback.tone} text={feedback.text} /> : null}

      <div className="executed-sql">
        <p className="summary-label">Last executed SQL</p>
        <code>{lastExecutedSql ?? "No query executed yet."}</code>
      </div>
    </section>
  );
}
