import { StatusMessage } from "./StatusMessage";
import type { RecommendIndexesResponse } from "../types/api";

interface FeedbackState {
  tone: "success" | "error" | "info";
  text: string;
}

interface IndexRecommendationPanelProps {
  result: RecommendIndexesResponse | null;
  feedback: FeedbackState | null;
  loading: boolean;
  canRecommend: boolean;
  selectedTableLabel: string | null;
  onRecommend: () => Promise<void>;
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

export function IndexRecommendationPanel({
  result,
  feedback,
  loading,
  canRecommend,
  selectedTableLabel,
  onRecommend,
}: IndexRecommendationPanelProps) {
  return (
    <section className="card panel">
      <div className="panel-header">
        <div>
          <p className="panel-label">AI Index Recommendation</p>
          <h2>Reference-only index ideas</h2>
        </div>
        <span className="panel-caption">
          {selectedTableLabel
            ? `Uses the current explain plan and selected table metadata for ${selectedTableLabel}.`
            : "Uses the current explain plan and any available metadata text for advisory recommendations."}
        </span>
      </div>

      <div className="button-row">
        <button
          type="button"
          className="button secondary"
          onClick={onRecommend}
          disabled={!canRecommend || loading}
        >
          {loading ? "Reviewing..." : "Recommend Index"}
        </button>
      </div>

      {feedback ? <StatusMessage tone={feedback.tone} text={feedback.text} /> : null}

      {loading ? (
        <div className="empty-state">
          Asking the AI model to review the current plan, table metadata, and existing indexes.
        </div>
      ) : null}

      {!loading && !canRecommend ? (
        <div className="empty-state">
          Run Explain first. Recommend Index stays disabled until an execution plan is available.
        </div>
      ) : null}

      {!loading && canRecommend && !result ? (
        <div className="empty-state">
          Click Recommend Index to review candidate index ideas. Any suggested CREATE INDEX text
          is shown for manual review only and is never executed automatically.
        </div>
      ) : null}

      {!loading && result ? (
        <div className="assistant-output">
          <div>
            <p className="summary-label">Summary</p>
            <p className="assistant-copy">{result.summary}</p>
          </div>
          <div>
            <p className="summary-label">Recommended indexes</p>
            {result.recommended_indexes.length > 0 ? (
              result.recommended_indexes.map((item) => (
                <code key={item} className="history-sql-preview">
                  {item}
                </code>
              ))
            ) : (
              <p className="assistant-copy">
                No concrete index recommendations were returned for this plan.
              </p>
            )}
          </div>
          <div>
            <p className="summary-label">Reason</p>
            <p className="assistant-copy">{result.reason}</p>
          </div>
          <div>
            <p className="summary-label">Expected benefit</p>
            {renderItems(
              result.expected_benefit,
              "No specific performance benefit was highlighted by the AI review.",
            )}
          </div>
          <div>
            <p className="summary-label">Risks</p>
            {renderItems(
              result.risks,
              "No additional risks were listed beyond the usual need for manual validation.",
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
