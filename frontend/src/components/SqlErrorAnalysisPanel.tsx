import { StatusMessage } from "./StatusMessage";
import type { AnalyzeSqlErrorResponse } from "../types/api";

interface FeedbackState {
  tone: "success" | "error" | "info";
  text: string;
}

interface SqlErrorAnalysisPanelProps {
  result: AnalyzeSqlErrorResponse | null;
  feedback: FeedbackState | null;
  loading: boolean;
  canAnalyze: boolean;
  onAnalyze: () => Promise<void>;
  onApplySuggestedSql: (sqlText: string) => void;
}

function renderItems(items: string[], emptyText: string) {
  if (items.length === 0) {
    return <p className="assistant-copy">{emptyText}</p>;
  }

  return (
    <ul className="assistant-list">
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}

export function SqlErrorAnalysisPanel({
  result,
  feedback,
  loading,
  canAnalyze,
  onAnalyze,
  onApplySuggestedSql,
}: SqlErrorAnalysisPanelProps) {
  return (
    <section className="card panel">
      <div className="panel-header">
        <div>
          <p className="panel-label">AI SQL Error Analysis</p>
          <h2>Reference-only failure review</h2>
        </div>
        <span className="panel-caption">
          Suggested fixes are advisory only and never executed automatically.
        </span>
      </div>

      {canAnalyze ? (
        <div className="button-row">
          <button
            type="button"
            className="button secondary"
            onClick={onAnalyze}
            disabled={loading}
          >
            {loading ? "Analyzing..." : "Analyze Error"}
          </button>
        </div>
      ) : null}

      {feedback ? <StatusMessage tone={feedback.tone} text={feedback.text} /> : null}

      {loading ? (
        <div className="empty-state">
          Asking the AI model to explain the last failed query and suggest safe next checks.
        </div>
      ) : null}

      {!loading && !canAnalyze ? (
        <div className="empty-state">
          Run a query first. When execution fails, Analyze Error becomes available for the latest
          failure.
        </div>
      ) : null}

      {!loading && canAnalyze && !result ? (
        <div className="empty-state">
          Click Analyze Error to review the most recent failed execution with AI guidance.
        </div>
      ) : null}

      {!loading && result ? (
        <div className="assistant-output">
          <div>
            <p className="summary-label">Summary</p>
            <p className="assistant-copy">{result.summary}</p>
          </div>
          <div>
            <p className="summary-label">Possible causes</p>
            {renderItems(
              result.possible_causes,
              "No additional likely causes were highlighted by the AI review.",
            )}
          </div>
          <div>
            <p className="summary-label">Suggested fixes</p>
            {renderItems(
              result.suggested_fixes,
              "No concrete follow-up fixes were returned for this error.",
            )}
          </div>
          <div>
            <p className="summary-label">Suggested SQL</p>
            {result.fixed_sql ? (
              <>
                <code className="history-sql-preview">{result.fixed_sql}</code>
                <div className="button-row">
                  <button
                    type="button"
                    className="button secondary"
                    onClick={() => onApplySuggestedSql(result.fixed_sql!)}
                  >
                    Apply Suggested SQL
                  </button>
                </div>
              </>
            ) : (
              <p className="assistant-copy">
                No validator-approved replacement SQL was returned for this error.
              </p>
            )}
          </div>
          <div>
            <p className="summary-label">Caution</p>
            <p className="assistant-copy">{result.caution}</p>
          </div>
        </div>
      ) : null}
    </section>
  );
}
