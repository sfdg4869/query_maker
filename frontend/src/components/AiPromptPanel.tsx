import { StatusMessage } from "./StatusMessage";
import type { GenerateSqlResponse } from "../types/api";

interface FeedbackState {
  tone: "success" | "error" | "info";
  text: string;
}

interface AiPromptPanelProps {
  prompt: string;
  metadataText: string;
  feedback: FeedbackState | null;
  result: GenerateSqlResponse | null;
  isGenerating: boolean;
  onPromptChange: (value: string) => void;
  onMetadataChange: (value: string) => void;
  onGenerate: () => Promise<void>;
}

export function AiPromptPanel({
  prompt,
  metadataText,
  feedback,
  result,
  isGenerating,
  onPromptChange,
  onMetadataChange,
  onGenerate,
}: AiPromptPanelProps) {
  return (
    <section className="card panel" data-testid="ai-prompt-panel">
      <div className="panel-header">
        <div>
          <p className="panel-label">AI SQL</p>
          <h2>Prompt-driven SQL drafting</h2>
        </div>
        <span className="panel-caption">Generates SQL only. Execution remains manual.</span>
      </div>

      <div className="ai-grid">
        <label className="stack-field">
          <span>Natural language request</span>
          <textarea
            value={prompt}
            onChange={(event) => onPromptChange(event.target.value)}
            placeholder="Example: Find the 20 most recent orders with customer email and total amount."
            rows={5}
          />
        </label>

        <label className="stack-field">
          <span>Relevant table and column metadata</span>
          <textarea
            value={metadataText}
            onChange={(event) => onMetadataChange(event.target.value)}
            placeholder="Example: orders(id uuid, customer_id uuid, total_amount numeric, created_at timestamptz)"
            rows={8}
          />
          <small className="field-hint">
            Paste table and column metadata only. Do not include passwords, tokens, connection
            strings, or sample row values.
          </small>
        </label>
      </div>

      <div className="button-row">
        <button type="button" className="button primary" onClick={onGenerate} disabled={isGenerating}>
          {isGenerating ? "Generating..." : "Generate SQL"}
        </button>
      </div>

      {feedback ? <StatusMessage tone={feedback.tone} text={feedback.text} /> : null}

      {result ? (
        <div className="assistant-output">
          <div>
            <p className="summary-label">Explanation</p>
            <p className="assistant-copy">{result.explanation}</p>
          </div>
          <div>
            <p className="summary-label">Assumptions</p>
            {result.assumptions.length > 0 ? (
              <ul className="assumption-list">
                {result.assumptions.map((assumption) => (
                  <li key={assumption}>{assumption}</li>
                ))}
              </ul>
            ) : (
              <p className="assistant-copy">No additional assumptions were required.</p>
            )}
          </div>
        </div>
      ) : null}
    </section>
  );
}
