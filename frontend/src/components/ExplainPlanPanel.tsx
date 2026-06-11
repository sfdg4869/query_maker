import { StatusMessage } from "./StatusMessage";
import type { QueryExplainResponse } from "../types/api";

interface FeedbackState {
  tone: "success" | "error" | "info";
  text: string;
}

interface ExplainPlanPanelProps {
  result: QueryExplainResponse | null;
  feedback: FeedbackState | null;
  loading: boolean;
}

export function ExplainPlanPanel({
  result,
  feedback,
  loading,
}: ExplainPlanPanelProps) {
  return (
    <section className="card panel">
      <div className="panel-header">
        <div>
          <p className="panel-label">Explain</p>
          <h2>Execution plan</h2>
        </div>
        <span className="panel-caption">
          {result
            ? `${result.plan_lines.length} line(s)${
                result.limit_applied ? " - default row cap applied" : ""
              }`
            : "No explain plan requested yet"}
        </span>
      </div>

      {feedback ? <StatusMessage tone={feedback.tone} text={feedback.text} /> : null}

      {loading ? (
        <div className="empty-state">
          Fetching a safe explain plan for the current SQL.
        </div>
      ) : null}

      {!loading && !result ? (
        <div className="empty-state">
          Connect to a database and click Explain to inspect the safe SELECT plan.
        </div>
      ) : null}

      {!loading && result ? (
        <>
          <div className="executed-sql">
            <p className="summary-label">Explained SQL</p>
            <code>{result.explained_sql}</code>
          </div>
          <div className="plan-output">
            <pre>{result.plan_lines.join("\n")}</pre>
          </div>
        </>
      ) : null}
    </section>
  );
}
