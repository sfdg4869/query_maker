import { StatusMessage } from "./StatusMessage";
import type { AnalyzePlanResponse } from "../types/api";

interface FeedbackState {
  tone: "success" | "error" | "info";
  text: string;
}

interface PlanAnalysisPanelProps {
  result: AnalyzePlanResponse | null;
  feedback: FeedbackState | null;
  loading: boolean;
  canAnalyze: boolean;
  onAnalyze: () => Promise<void>;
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

export function PlanAnalysisPanel({
  result,
  feedback,
  loading,
  canAnalyze,
  onAnalyze,
}: PlanAnalysisPanelProps) {
  return (
    <section className="card panel">
      <div className="panel-header">
        <div>
          <p className="panel-label">AI Plan Analysis</p>
          <h2>Reference-only tuning review</h2>
        </div>
        <span className="panel-caption">AI suggestions are advisory and never executed automatically.</span>
      </div>

      <div className="button-row">
        <button
          type="button"
          className="button secondary"
          onClick={onAnalyze}
          disabled={!canAnalyze || loading}
        >
          {loading ? "Analyzing..." : "Analyze Plan"}
        </button>
      </div>

      {feedback ? <StatusMessage tone={feedback.tone} text={feedback.text} /> : null}

      {loading ? (
        <div className="empty-state">
          Asking the AI model for a reference-only review of the current execution plan.
        </div>
      ) : null}

      {!loading && !canAnalyze ? (
        <div className="empty-state">
          Run Explain first. Analyze Plan stays disabled until an execution plan is available.
        </div>
      ) : null}

      {!loading && canAnalyze && !result ? (
        <div className="empty-state">
          Click Analyze Plan to review the current explain result with AI guidance.
        </div>
      ) : null}

      {!loading && result ? (
        <div className="assistant-output">
          <div>
            <p className="summary-label">Summary</p>
            <p className="assistant-copy">{result.summary}</p>
          </div>
          <div>
            <p className="summary-label">Detected issues</p>
            {renderItems(result.detected_issues, "No obvious issues were highlighted by the AI review.")}
          </div>
          <div>
            <p className="summary-label">Tuning suggestions</p>
            {renderItems(
              result.tuning_suggestions,
              "No concrete tuning suggestions were returned for this plan.",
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
