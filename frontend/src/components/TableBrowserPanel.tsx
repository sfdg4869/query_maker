import { useEffect, useState } from "react";

import { StatusMessage } from "./StatusMessage";
import type {
  TableDetailResponse,
  TableListItem,
  TableRelation,
  TableRelationsResponse,
} from "../types/api";

interface FeedbackState {
  tone: "success" | "error" | "info";
  text: string;
}

interface TableBrowserPanelProps {
  tables: TableListItem[];
  selectedTable: TableListItem | null;
  selectedTableKey: string | null;
  feedback: FeedbackState | null;
  detailFeedback: FeedbackState | null;
  relationsFeedback: FeedbackState | null;
  detail: TableDetailResponse | null;
  relations: TableRelationsResponse | null;
  activeConnectionName: string | null;
  isLoadingTables: boolean;
  isLoadingPreview: boolean;
  isLoadingDetail: boolean;
  isLoadingRelations: boolean;
  previewPage: number;
  previewPageSize: number;
  canGoPrevious: boolean;
  canGoNext: boolean;
  onSelectTable: (table: TableListItem) => Promise<void>;
  onPreviousPage: () => Promise<void>;
  onNextPage: () => Promise<void>;
  onPageSizeChange: (nextPageSize: number) => Promise<void>;
}

function tableKey(table: TableListItem): string {
  return `${table.schema_name}.${table.table_name}`;
}

type DetailTab = "columns" | "indexes" | "constraints" | "relations";

function formatNullable(nullable: boolean): string {
  return nullable ? "Nullable" : "Required";
}

function formatRelationColumns(columns: string[], referencedColumns: string[]): string {
  const left = columns.join(", ") || "No columns";
  const right = referencedColumns.join(", ") || "No columns";
  return `${left} -> ${right}`;
}

function relationTableLabel(relation: TableRelation): string {
  return `${relation.schema_name}.${relation.table_name}`;
}

function renderRelationCards(
  items: TableRelation[],
  emptyText: string,
) {
  if (items.length === 0) {
    return <div className="empty-state">{emptyText}</div>;
  }

  return (
    <div className="table-detail-list">
      {items.map((relation) => (
        <article
          key={`${relation.constraint_name}:${relation.schema_name}.${relation.table_name}`}
          className="table-detail-card"
        >
          <div className="history-item-top">
            <strong>{relation.table_name}</strong>
            <span className="history-pill success">{relation.constraint_name}</span>
          </div>
          <div className="history-meta">
            <span>{relation.schema_name}</span>
            <span>{formatRelationColumns(relation.foreign_key_columns, relation.referenced_columns)}</span>
          </div>
        </article>
      ))}
    </div>
  );
}

export function TableBrowserPanel({
  tables,
  selectedTable,
  selectedTableKey,
  feedback,
  detailFeedback,
  relationsFeedback,
  detail,
  relations,
  activeConnectionName,
  isLoadingTables,
  isLoadingPreview,
  isLoadingDetail,
  isLoadingRelations,
  previewPage,
  previewPageSize,
  canGoPrevious,
  canGoNext,
  onSelectTable,
  onPreviousPage,
  onNextPage,
  onPageSizeChange,
}: TableBrowserPanelProps) {
  const [detailTab, setDetailTab] = useState<DetailTab>("columns");

  useEffect(() => {
    setDetailTab("columns");
  }, [selectedTableKey]);

  const relationCount =
    (relations?.referenced_tables.length ?? 0) + (relations?.referencing_tables.length ?? 0);

  return (
    <section className="card panel">
      <div className="panel-header">
        <div>
          <p className="panel-label">Tables</p>
          <h2>Table preview</h2>
        </div>
        <span className="panel-caption">
          {activeConnectionName ?? "Connect first to browse tables"}
        </span>
      </div>

      <div className="table-browser-toolbar">
        <label className="stack-field table-browser-size">
          <span>Page size</span>
          <select
            value={previewPageSize}
            onChange={(event) => void onPageSizeChange(Number(event.target.value))}
            disabled={isLoadingTables || isLoadingPreview}
          >
            <option value={100}>100</option>
            <option value={250}>250</option>
            <option value={500}>500</option>
            <option value={1000}>1000</option>
          </select>
        </label>

        <div className="pagination-controls">
          <button
            type="button"
            className="button secondary"
            onClick={onPreviousPage}
            disabled={!canGoPrevious || isLoadingPreview}
          >
            Previous
          </button>
          <span className="table-browser-page">Page {previewPage}</span>
          <button
            type="button"
            className="button secondary"
            onClick={onNextPage}
            disabled={!canGoNext || isLoadingPreview}
          >
            Next
          </button>
        </div>
      </div>

      {feedback ? <StatusMessage tone={feedback.tone} text={feedback.text} /> : null}

      {isLoadingTables ? (
        <div className="empty-state">Loading tables from the active connection.</div>
      ) : null}

      {!isLoadingTables && tables.length === 0 ? (
        <div className="empty-state">
          Create a pooled session first. The current schema tables will appear here for preview.
        </div>
      ) : null}

      {!isLoadingTables && tables.length > 0 ? (
        <div className="table-browser-list">
          {tables.map((table) => {
            const key = tableKey(table);
            const isSelected = key === selectedTableKey;
            return (
              <button
                key={key}
                type="button"
                className={`table-browser-item${isSelected ? " is-selected" : ""}`}
                onClick={() => void onSelectTable(table)}
                disabled={isLoadingPreview}
              >
                <strong>{table.table_name}</strong>
                <span>{table.schema_name}</span>
              </button>
            );
          })}
        </div>
      ) : null}

      <div className="table-detail-section">
        <div className="panel-header">
          <div>
            <p className="panel-label">Table Detail</p>
            <h2>{selectedTable ? selectedTable.table_name : "Metadata overview"}</h2>
          </div>
          <span className="panel-caption">
            {selectedTable ? selectedTable.schema_name : "Select a table to inspect metadata"}
          </span>
        </div>

        {!selectedTable ? (
          <div className="empty-state">
            Select a table above to inspect columns, indexes, constraints, and relations.
          </div>
        ) : (
          <>
            <div className="table-detail-summary">
              <span>{detail ? `${detail.columns.length} column(s)` : "Columns pending"}</span>
              <span>{detail ? `${detail.indexes.length} index(es)` : "Indexes pending"}</span>
              <span>
                {detail
                  ? `${detail.primary_keys.length + detail.foreign_keys.length} constraint group(s)`
                  : "Constraints pending"}
              </span>
              <span>{relations ? `${relationCount} relation(s)` : "Relations pending"}</span>
            </div>

            {detail?.table_comment ? (
              <div className="history-detail">
                <div className="history-detail-meta">
                  <p className="summary-label">Table comment</p>
                </div>
                <code>{detail.table_comment}</code>
              </div>
            ) : null}

            <div className="table-detail-tabs">
              <button
                type="button"
                className={`table-detail-tab${detailTab === "columns" ? " is-active" : ""}`}
                onClick={() => setDetailTab("columns")}
              >
                Columns
              </button>
              <button
                type="button"
                className={`table-detail-tab${detailTab === "indexes" ? " is-active" : ""}`}
                onClick={() => setDetailTab("indexes")}
              >
                Indexes
              </button>
              <button
                type="button"
                className={`table-detail-tab${detailTab === "constraints" ? " is-active" : ""}`}
                onClick={() => setDetailTab("constraints")}
              >
                Constraints
              </button>
              <button
                type="button"
                className={`table-detail-tab${detailTab === "relations" ? " is-active" : ""}`}
                onClick={() => setDetailTab("relations")}
              >
                Relations
              </button>
            </div>

            {detailTab === "relations" ? (
              <>
                {relationsFeedback ? (
                  <StatusMessage tone={relationsFeedback.tone} text={relationsFeedback.text} />
                ) : null}

                {isLoadingRelations ? (
                  <div className="empty-state">
                    Loading incoming and outgoing foreign-key relations for the selected table.
                  </div>
                ) : null}

                {!isLoadingRelations && !relations ? (
                  <div className="empty-state">
                    Relation metadata is not available yet for the selected table.
                  </div>
                ) : null}

                {!isLoadingRelations && relations ? (
                  <>
                    <div className="relations-graph">
                      <div className="relations-column">
                        <p className="summary-label">Referencing tables</p>
                        {relations.referencing_tables.length === 0 ? (
                          <p className="assistant-copy">No incoming foreign-key references.</p>
                        ) : (
                          relations.referencing_tables.map((relation) => (
                            <article
                              key={`incoming:${relation.constraint_name}:${relationTableLabel(relation)}`}
                              className="relations-card"
                            >
                              <strong>{relationTableLabel(relation)}</strong>
                              <span>{relation.constraint_name}</span>
                              <code>{formatRelationColumns(relation.foreign_key_columns, relation.referenced_columns)}</code>
                            </article>
                          ))
                        )}
                      </div>

                      <div className="relations-center">
                        <article className="relations-center-card">
                          <p className="summary-label">Selected table</p>
                          <strong>{selectedTable.schema_name}.{selectedTable.table_name}</strong>
                          <span>{relations.referencing_tables.length} incoming relation(s)</span>
                          <span>{relations.referenced_tables.length} outgoing relation(s)</span>
                        </article>
                      </div>

                      <div className="relations-column">
                        <p className="summary-label">Referenced tables</p>
                        {relations.referenced_tables.length === 0 ? (
                          <p className="assistant-copy">No outgoing foreign-key references.</p>
                        ) : (
                          relations.referenced_tables.map((relation) => (
                            <article
                              key={`outgoing:${relation.constraint_name}:${relationTableLabel(relation)}`}
                              className="relations-card"
                            >
                              <strong>{relationTableLabel(relation)}</strong>
                              <span>{relation.constraint_name}</span>
                              <code>{formatRelationColumns(relation.foreign_key_columns, relation.referenced_columns)}</code>
                            </article>
                          ))
                        )}
                      </div>
                    </div>

                    <div className="relations-sections">
                      <section>
                        <p className="summary-label">Incoming references</p>
                        {renderRelationCards(
                          relations.referencing_tables,
                          "No tables currently reference this table through foreign keys.",
                        )}
                      </section>

                      <section>
                        <p className="summary-label">Outgoing references</p>
                        {renderRelationCards(
                          relations.referenced_tables,
                          "This table does not currently reference another table through foreign keys.",
                        )}
                      </section>
                    </div>
                  </>
                ) : null}
              </>
            ) : null}

            {detailTab !== "relations" ? (
              <>
                {detailFeedback ? (
                  <StatusMessage tone={detailFeedback.tone} text={detailFeedback.text} />
                ) : null}

                {isLoadingDetail ? (
                  <div className="empty-state">
                    Loading columns, indexes, and constraints for the selected table.
                  </div>
                ) : null}

                {!isLoadingDetail && !detail ? (
                  <div className="empty-state">
                    Metadata is not available yet for the selected table.
                  </div>
                ) : null}

                {!isLoadingDetail && detail && detailTab === "columns" ? (
                  <div className="table-detail-list">
                    {detail.columns.map((column) => (
                      <article key={column.name} className="table-detail-card">
                        <div className="history-item-top">
                          <strong>{column.name}</strong>
                          <span className="history-pill success">{column.data_type}</span>
                        </div>
                        <div className="history-meta">
                          <span>{formatNullable(column.nullable)}</span>
                          <span>{column.column_default ?? "No default"}</span>
                        </div>
                        <p className="table-detail-comment">
                          {column.comment ?? "No column comment available."}
                        </p>
                      </article>
                    ))}
                  </div>
                ) : null}

                {!isLoadingDetail && detail && detailTab === "indexes" ? (
                  <div className="table-detail-list">
                    {detail.indexes.length === 0 ? (
                      <div className="empty-state">No indexes were returned for this table.</div>
                    ) : (
                      detail.indexes.map((index) => (
                        <article key={index.name} className="table-detail-card">
                          <div className="history-item-top">
                            <strong>{index.name}</strong>
                            <span className="history-pill success">
                              {index.primary ? "Primary" : index.unique ? "Unique" : "Index"}
                            </span>
                          </div>
                          <div className="history-meta">
                            <span>{index.columns.join(", ") || "No columns"}</span>
                          </div>
                        </article>
                      ))
                    )}
                  </div>
                ) : null}

                {!isLoadingDetail && detail && detailTab === "constraints" ? (
                  <div className="table-detail-list">
                    {detail.primary_keys.map((constraint) => (
                      <article key={constraint.name} className="table-detail-card">
                        <div className="history-item-top">
                          <strong>{constraint.name}</strong>
                          <span className="history-pill success">Primary key</span>
                        </div>
                        <div className="history-meta">
                          <span>{constraint.columns.join(", ")}</span>
                        </div>
                      </article>
                    ))}
                    {detail.foreign_keys.map((constraint) => (
                      <article key={constraint.name} className="table-detail-card">
                        <div className="history-item-top">
                          <strong>{constraint.name}</strong>
                          <span className="history-pill success">Foreign key</span>
                        </div>
                        <div className="history-meta">
                          <span>{constraint.columns.join(", ")}</span>
                          <span>
                            {constraint.referenced_schema_name}.{constraint.referenced_table_name}
                          </span>
                        </div>
                        <p className="table-detail-comment">
                          References {constraint.referenced_columns.join(", ")}
                        </p>
                      </article>
                    ))}
                    {detail.primary_keys.length === 0 && detail.foreign_keys.length === 0 ? (
                      <div className="empty-state">
                        No primary key or foreign key metadata was returned.
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </>
            ) : null}
          </>
        )}
      </div>
    </section>
  );
}
