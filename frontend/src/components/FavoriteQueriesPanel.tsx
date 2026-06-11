import { StatusMessage } from "./StatusMessage";
import type { ConnectionProfile, FavoriteQuery } from "../types/api";

interface FeedbackState {
  tone: "success" | "error" | "info";
  text: string;
}

interface FavoriteQueriesPanelProps {
  favorites: FavoriteQuery[];
  profiles: ConnectionProfile[];
  selectedFavoriteId: number | null;
  feedback: FeedbackState | null;
  isLoading: boolean;
  deletingFavoriteId: number | null;
  onSelect: (favorite: FavoriteQuery) => void;
  onDelete: (favoriteId: number) => Promise<void>;
}

function formatUpdatedAt(value: string): string {
  return new Date(value).toLocaleString();
}

function getProfileLabel(favorite: FavoriteQuery, profiles: ConnectionProfile[]): string {
  if (favorite.profile_id === null) {
    return "Manual favorite";
  }

  const matchedProfile = profiles.find((profile) => profile.profile_id === favorite.profile_id);
  if (matchedProfile) {
    return matchedProfile.profile_name;
  }

  return `Profile #${favorite.profile_id}`;
}

function toSqlPreview(sqlText: string): string {
  return sqlText.replace(/\s+/g, " ").trim();
}

export function FavoriteQueriesPanel({
  favorites,
  profiles,
  selectedFavoriteId,
  feedback,
  isLoading,
  deletingFavoriteId,
  onSelect,
  onDelete,
}: FavoriteQueriesPanelProps) {
  const selectedFavorite =
    favorites.find((favorite) => favorite.id === selectedFavoriteId) ?? null;

  return (
    <section className="card panel" data-testid="favorite-queries-panel">
      <div className="panel-header">
        <div>
          <p className="panel-label">Favorites</p>
          <h2>Saved query snippets</h2>
        </div>
        <span className="panel-caption">
          Clicking a favorite loads SQL only. Execution stays manual.
        </span>
      </div>

      {feedback ? <StatusMessage tone={feedback.tone} text={feedback.text} /> : null}

      {isLoading && favorites.length === 0 ? (
        <div className="empty-state">Loading saved favorite queries.</div>
      ) : null}

      {!isLoading && favorites.length === 0 ? (
        <div className="empty-state">
          No favorite queries yet. Save the current SQL from the editor to reuse it later.
        </div>
      ) : null}

      {favorites.length > 0 ? (
        <div className="history-list">
          {favorites.map((favorite) => {
            const isSelected = favorite.id === selectedFavoriteId;
            return (
              <div
                key={favorite.id}
                className={`history-item ${isSelected ? "is-selected" : ""}`}
              >
                <button
                  type="button"
                  className="history-item-button"
                  onClick={() => onSelect(favorite)}
                >
                  <div className="history-item-top">
                    <strong>{favorite.title}</strong>
                    <span className="history-pill success">{favorite.db_type}</span>
                  </div>
                  <div className="history-meta">
                    <span>{getProfileLabel(favorite, profiles)}</span>
                    <span>Updated {formatUpdatedAt(favorite.updated_at)}</span>
                  </div>
                  <code className="history-sql-preview">
                    {toSqlPreview(favorite.sql_text)}
                  </code>
                </button>

                <button
                  type="button"
                  className="button secondary history-delete"
                  onClick={() => onDelete(favorite.id)}
                  disabled={deletingFavoriteId === favorite.id}
                >
                  {deletingFavoriteId === favorite.id ? "Deleting..." : "Delete"}
                </button>
              </div>
            );
          })}
        </div>
      ) : null}

      {selectedFavorite ? (
        <div className="history-detail">
          <div className="history-detail-meta">
            <p className="summary-label">Selected favorite</p>
            <span>{formatUpdatedAt(selectedFavorite.updated_at)}</span>
          </div>
          <code>{selectedFavorite.sql_text}</code>
        </div>
      ) : null}
    </section>
  );
}
