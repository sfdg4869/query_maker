import { StatusMessage } from "./StatusMessage";
import type { ConnectionCreateResponse, ConnectionProfile, DatabaseType } from "../types/api";

interface FeedbackState {
  tone: "success" | "error" | "info";
  text: string;
}

interface ConnectionFormState {
  dbType: DatabaseType;
  name: string;
  host: string;
  port: string;
  database: string;
  user: string;
  password: string;
  ssl: boolean;
}

interface ConnectionPanelProps {
  form: ConnectionFormState;
  profiles: ConnectionProfile[];
  selectedProfileId: number | null;
  feedback: FeedbackState | null;
  activeConnection: ConnectionCreateResponse | null;
  isLoadingProfiles: boolean;
  isSavingProfile: boolean;
  isUpdatingProfile: boolean;
  isDeletingProfile: boolean;
  isTesting: boolean;
  isCreating: boolean;
  onFieldChange: <Key extends keyof ConnectionFormState>(
    field: Key,
    value: ConnectionFormState[Key],
  ) => void;
  onProfileSelect: (profileId: string) => void;
  onSaveProfile: () => Promise<void>;
  onUpdateProfile: () => Promise<void>;
  onDeleteProfile: () => Promise<void>;
  onTest: () => Promise<void>;
  onCreate: () => Promise<void>;
}

export function ConnectionPanel({
  form,
  profiles,
  selectedProfileId,
  feedback,
  activeConnection,
  isLoadingProfiles,
  isSavingProfile,
  isUpdatingProfile,
  isDeletingProfile,
  isTesting,
  isCreating,
  onFieldChange,
  onProfileSelect,
  onSaveProfile,
  onUpdateProfile,
  onDeleteProfile,
  onTest,
  onCreate,
}: ConnectionPanelProps) {
  const databaseLabel = form.dbType === "oracle" ? "Service name" : "Database";
  const databasePlaceholder = form.dbType === "oracle" ? "FREEPDB1" : "postgres";
  const portPlaceholder = form.dbType === "oracle" ? "1521" : "5432";
  const sessionTitle = form.dbType === "oracle" ? "Oracle session" : "PostgreSQL session";
  const hasSelectedProfile = selectedProfileId !== null;
  const profileBusy = isLoadingProfiles || isSavingProfile || isUpdatingProfile || isDeletingProfile;

  return (
    <section className="card panel" data-testid="connection-panel">
      <div className="panel-header">
        <div>
          <p className="panel-label">Connection</p>
          <h2>{sessionTitle}</h2>
        </div>
        <span className="panel-caption">Pool-backed connection for query execution</span>
      </div>

      <div className="profile-toolbar">
        <label className="stack-field">
          <span>Saved profiles</span>
          <select
            value={selectedProfileId?.toString() ?? ""}
            onChange={(event) => onProfileSelect(event.target.value)}
            disabled={profileBusy || isTesting || isCreating}
          >
            <option value="">{isLoadingProfiles ? "Loading profiles..." : "Manual entry"}</option>
            {profiles.map((profile) => (
              <option key={profile.profile_id} value={profile.profile_id}>
                {profile.profile_name} ({profile.db_type})
              </option>
            ))}
          </select>
        </label>

        <div className="profile-actions">
          <button
            type="button"
            className="button secondary"
            onClick={onSaveProfile}
            disabled={profileBusy || isTesting || isCreating}
          >
            {isSavingProfile ? "Saving..." : "Save profile"}
          </button>
          <button
            type="button"
            className="button secondary"
            onClick={onUpdateProfile}
            disabled={!hasSelectedProfile || profileBusy || isTesting || isCreating}
          >
            {isUpdatingProfile ? "Updating..." : "Update profile"}
          </button>
          <button
            type="button"
            className="button secondary danger"
            onClick={onDeleteProfile}
            disabled={!hasSelectedProfile || profileBusy || isTesting || isCreating}
          >
            {isDeletingProfile ? "Deleting..." : "Delete profile"}
          </button>
        </div>
      </div>

      <p className="profile-note">
        Passwords are never stored. Enter the password only when testing or creating a session.
      </p>

      <div className="form-grid">
        <label>
          <span>DB type</span>
          <select
            value={form.dbType}
            onChange={(event) => onFieldChange("dbType", event.target.value as DatabaseType)}
          >
            <option value="postgresql">postgresql</option>
            <option value="oracle">oracle</option>
          </select>
        </label>
        <label>
          <span>Profile name</span>
          <input
            value={form.name}
            onChange={(event) => onFieldChange("name", event.target.value)}
            placeholder={form.dbType === "oracle" ? "Local Oracle" : "Local Postgres"}
          />
        </label>
        <label>
          <span>Host</span>
          <input
            value={form.host}
            onChange={(event) => onFieldChange("host", event.target.value)}
            placeholder="127.0.0.1"
          />
        </label>
        <label>
          <span>Port</span>
          <input
            value={form.port}
            onChange={(event) => onFieldChange("port", event.target.value)}
            inputMode="numeric"
            placeholder={portPlaceholder}
          />
        </label>
        <label>
          <span>{databaseLabel}</span>
          <input
            value={form.database}
            onChange={(event) => onFieldChange("database", event.target.value)}
            placeholder={databasePlaceholder}
          />
        </label>
        <label>
          <span>User</span>
          <input
            value={form.user}
            onChange={(event) => onFieldChange("user", event.target.value)}
            placeholder={form.dbType === "oracle" ? "system" : "postgres"}
          />
        </label>
        <label>
          <span>Password</span>
          <input
            type="password"
            value={form.password}
            onChange={(event) => onFieldChange("password", event.target.value)}
            placeholder="Password"
          />
        </label>
      </div>

      {form.dbType === "postgresql" ? (
        <label className="checkbox-row">
          <input
            type="checkbox"
            checked={form.ssl}
            onChange={(event) => onFieldChange("ssl", event.target.checked)}
          />
          <span>Use SSL for the PostgreSQL connection</span>
        </label>
      ) : null}

      <div className="button-row">
        <button
          type="button"
          className="button secondary"
          onClick={onTest}
          disabled={isTesting || isCreating || profileBusy}
        >
          {isTesting ? "Testing..." : "Test connection"}
        </button>
        <button
          type="button"
          className="button primary"
          onClick={onCreate}
          disabled={isCreating || isTesting || profileBusy}
        >
          {isCreating ? "Creating..." : "Create pooled session"}
        </button>
      </div>

      {feedback ? <StatusMessage tone={feedback.tone} text={feedback.text} /> : null}

      <div className="connection-summary">
        <div>
          <p className="summary-label">Active connection</p>
          <strong>{activeConnection?.name ?? "No active session"}</strong>
        </div>
        <div className="summary-meta">
          <span>{activeConnection?.db_type ?? "-"}</span>
          <span>{activeConnection?.host ?? "-"}</span>
          <span>{activeConnection?.database ?? "-"}</span>
          <span>{activeConnection?.user ?? "-"}</span>
        </div>
      </div>
    </section>
  );
}
