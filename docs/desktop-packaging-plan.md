# Desktop Packaging Plan

## Scope

This document reviews how the current web-based AI DB Client can be packaged as a desktop application.

This step is planning only.

- No desktop shell is implemented in this step.
- No Tauri or Electron project is added in this step.
- No FastAPI runtime behavior is changed in this step.
- No packaging, signing, or updater pipeline is implemented in this step.

## Current Project Fit

### Current architecture

The current product already has a clear split:

- React + Vite frontend
- FastAPI backend
- SQLite local persistence for profiles, favorites, and query history
- local export file generation
- backend-owned DB connection pooling, SQL validation, AI calls, and export jobs

Relevant current files:

- `frontend/src/lib/api.ts`
- `src/db_client_api/main.py`
- `src/db_client_api/core/config.py`
- `src/db_client_api/core/security.py`

### What helps desktop packaging already

- Frontend and backend already communicate over HTTP instead of in-process calls.
- Frontend already supports runtime API base URL injection via `window.__QUERY_MAKER_CONFIG__`.
- Backend already has a `/health` endpoint for readiness checks.
- Backend already centralizes SQL safety validation, DB access, AI calls, and file handling.
- Backend already performs graceful cleanup in FastAPI lifespan shutdown for pools and export jobs.

### Current gaps for desktop mode

- Frontend still assumes a web-style backend origin and a dev-oriented default of `http://127.0.0.1:8000`.
- Backend config defaults are still oriented around repo-relative paths and localhost browser development.
- Current backend startup is manual and does not expose a desktop-friendly startup handshake.
- Current CORS assumptions are browser-dev oriented, not desktop-shell oriented.
- There is no current concept of per-launch local app authentication between shell and backend.

## Packaging Candidates

### Tauri vs Electron summary

| Criteria | Electron | Tauri |
| --- | --- | --- |
| Fit with current React frontend | Very good | Good |
| Fit with current Python FastAPI backend | Better | Possible, but less direct |
| Team/tooling change | Lower | Higher |
| Desktop shell complexity for first prototype | Lower | Higher |
| Installer size and runtime footprint | Larger | Smaller |
| Security baseline | Good if hardened correctly | Strong by default with capability control |
| Python sidecar bundling model | Straightforward | Supported, but more moving parts |
| Linux auto-update story from official stack | Weak | Better |
| Time to first internal desktop build | Faster | Slower |
| Long-term native desktop integration | Acceptable | Better |

### Electron review

Strengths for this project:

- Keeps the current React + HTTP API split almost unchanged.
- Lets the team treat desktop packaging as "window shell + bundled local backend".
- Minimizes immediate architectural churn for a Python-heavy product.
- Easier first spike if the main delivery target is Windows desktop.

Tradeoffs:

- Larger app size and higher memory usage.
- Security depends heavily on correct BrowserWindow and preload hardening.
- Built-in updater support is officially macOS and Windows only.

### Tauri review

Strengths for this project:

- Smaller binaries and lower runtime overhead.
- Strong capability-based security model.
- Official updater plugin supports static JSON or a dynamic update server and covers desktop platforms more cleanly.

Tradeoffs for this project:

- Adds a Rust host layer to a codebase that is currently React + Python centered.
- The Python backend still needs to be bundled and managed as an external sidecar.
- First packaging iteration will take longer because desktop shell, Rust toolchain, sidecar packaging, permissions, and capabilities all need to be introduced together.

## Recommendation

### Recommended first approach

For the current project structure, `Electron` is the better first desktop packaging path.

Reasoning:

- The product's core runtime is already in the Python backend, not in the browser UI.
- The backend is not a thin proxy. It is the enforcement layer for SQL safety, DB connection pooling, local persistence, export jobs, and AI orchestration.
- Electron allows the team to keep that backend intact and focus the desktop work on process orchestration, packaging, and security hardening.
- The project already has runtime API URL injection in the frontend, which maps naturally to an Electron-managed local backend port.

### When Tauri becomes more attractive

Tauri should be revisited if these become primary goals:

- smaller installer size
- lower memory footprint
- stronger built-in permission scoping as a product differentiator
- broader cross-platform update support from the official app stack
- willingness to absorb Rust-based host maintenance

### Decision statement

- First desktop packaging recommendation: `Electron + bundled local FastAPI sidecar`
- Long-term alternative worth revisiting: `Tauri + bundled local FastAPI sidecar`

## FastAPI Backend Runtime Options

### Option A: Require Python on the user machine

Not recommended.

Problems:

- weak install experience
- version drift across machines
- harder support burden
- backend startup becomes less predictable

### Option B: Bundle the backend as a packaged local executable

Recommended.

Practical later options:

- PyInstaller
- Nuitka
- another Python bundling approach

This keeps the current backend logic intact while removing the requirement for a separate Python installation.

### Option C: Rewrite backend logic into Electron or Tauri host code

Not recommended for the first desktop phase.

Problems:

- too much scope
- high regression risk
- duplicates already working backend logic

## Recommended Desktop Runtime Model

### High-level model

The desktop app should run as:

1. desktop shell starts
2. shell creates app-specific writable directories
3. shell generates a per-launch local session token
4. shell launches the bundled FastAPI backend as a local sidecar
5. backend binds only to `127.0.0.1` on an OS-selected free port
6. shell waits for backend readiness using `/health`
7. shell injects the actual API base URL and session token into the frontend runtime
8. frontend calls backend over loopback HTTP only
9. shell performs graceful backend shutdown on app exit

### Why local backend execution is still required

For the current project, local backend execution is effectively mandatory.

If it is removed, the team would need to move or rewrite:

- SQL safety validation
- PostgreSQL and Oracle pooling logic
- SQLite stores
- export job processing
- AI request orchestration
- local security filtering and masking behavior

That is no longer a packaging task. It is a major runtime redesign.

## Backend Startup Design

### Recommended implementation direction later

Do not use the current dev-style `uvicorn` CLI launch model as the final packaged runtime contract.

Instead, add a dedicated desktop backend entrypoint later, for example:

- `desktop_main.py`
- or an equivalent packaged executable entry

That entrypoint should:

- force loopback bind only
- choose port `0` so the OS assigns a free port
- write the selected port to stdout or a small startup JSON file
- accept a per-launch session token
- accept app data and export directory paths
- optionally disable developer-only features such as public docs in packaged mode

### Recommended startup handshake

Suggested later sequence:

1. Shell creates a random session token.
2. Shell creates OS-specific data directories.
3. Shell starts backend sidecar with arguments such as:
   - `--host 127.0.0.1`
   - `--port 0`
   - `--session-token <random>`
   - `--profiles-sqlite-path <app-data-dir>/connection_profiles.sqlite3`
   - `--export-temp-dir <app-data-dir>/exports`
4. Backend writes the selected port to stdout or a startup file.
5. Shell polls `/health` using the session token.
6. Shell opens the main window only after backend is ready.

This avoids fixed-port assumptions and gives the shell a deterministic readiness contract.

## Local DB Connectivity

### DB connection model

Desktop packaging should preserve the current trust boundary:

- the bundled local backend connects directly to PostgreSQL or Oracle
- the desktop shell does not talk to the DB directly
- the frontend never receives DB driver access

### Operational implications

- Database reachability depends on the end-user machine, VPN, firewall, and network route.
- AI endpoints also remain outbound network dependencies from the local backend.
- No inbound network exposure is required other than loopback for the local backend.

### Oracle note

The current project already uses Oracle Thin mode as the default path for standard host/port/service-name connections.

That is helpful for desktop packaging because it avoids requiring Oracle Client libraries for the initial packaged version.

If future requirements introduce Oracle Thick mode or native client dependencies, packaging complexity increases significantly per OS.

## Port Conflict Strategy

### Recommended rule

Do not use a fixed local API port like `8000` in packaged desktop mode.

### Recommended approach

- Bind backend to `127.0.0.1` only.
- Let the backend request port `0`.
- Read the actual chosen port from stdout or a startup file.
- Inject that runtime URL into the frontend.

### Why this is preferred

- avoids local conflicts with other apps
- avoids multiple copies of the app racing for the same port
- reduces predictability for localhost probing

### Single-instance handling

Second app instances should be blocked by the desktop shell.

Recommended platform-level handling later:

- Electron: use `app.requestSingleInstanceLock()`
- Tauri: use the `single-instance` plugin

This avoids duplicate shell processes that might otherwise start competing backend sidecars.

## Auto Start and Shutdown Handling

### App launch behavior

Recommended default:

- launching the desktop app should automatically start the backend
- the backend should not be a separately managed long-running OS service

This keeps installation and support simpler.

### Optional OS login autostart

Autostart at system login should be optional and disabled by default.

Reason:

- this is a DB tool, not a background sync agent
- unnecessary background startup increases support noise and user distrust
- AI and DB credentials should not quietly become long-lived background concerns

If later needed:

- Electron can manage login-item behavior in the desktop shell
- Tauri has an `autostart` plugin, but permissions must be explicitly granted

### Graceful shutdown

Recommended exit handling later:

1. shell marks UI as shutting down
2. shell requests backend graceful stop
3. backend closes pools and export jobs
4. shell waits for a short timeout
5. shell force-kills backend only if graceful exit fails

This matches the current FastAPI lifespan cleanup model, which already closes export jobs, pools, and AI clients on normal shutdown.

### Stale process cleanup

Desktop packaging should assume crashes happen.

Later implementation should include:

- stale pid/session cleanup on next launch
- timeout-based startup failure reporting
- cleanup of stale export temp files on next launch if prior shutdown was abnormal

## CORS and Desktop Origin Handling

Current CORS defaults are browser-dev oriented:

- `http://localhost:5173`
- `http://127.0.0.1:5173`

Packaged desktop mode needs a separate origin strategy.

Recommended direction:

- do not rely on broad localhost browser origins in desktop mode
- use a desktop-owned origin or protocol if possible
- pair origin control with a per-launch session token
- avoid permanently allowing `Origin: null` without a stronger request-auth mechanism

This is especially important if Electron loads packaged files or a custom app protocol.

## Auto Update Comparison

### Tauri updater

Tauri's official updater plugin is stronger as an out-of-the-box cross-platform story.

Relevant characteristics from the official docs:

- supports a static JSON file or a dynamic update server
- enforces TLS in production by default
- uses signed updater artifacts
- supports desktop platforms more uniformly

### Electron updater

Electron's official built-in `autoUpdater` is more limited.

Relevant characteristics from the official docs:

- built-in support is officially macOS and Windows only
- Linux has no built-in auto-updater path
- Windows behavior depends on packaging format such as MSIX or Squirrel.Windows
- Squirrel.Windows has first-run lock timing behavior that can delay update checks

### Recommendation for this project

Recommended rollout order:

1. first desktop spike without auto-update
2. signed manual installers for internal distribution
3. updater only after startup, shutdown, and sidecar packaging are stable

Decision by scenario:

- If the first desktop rollout is Windows-only internal distribution, Electron's updater limitations are acceptable.
- If cross-platform self-update becomes a hard requirement early, Tauri becomes relatively more attractive.

## Security Considerations

### Preserve backend authority

Desktop packaging must not weaken the current security model:

- backend remains the authority for SQL safety validation
- frontend never becomes the authority for query safety
- AI-generated SQL remains manual-review only

### Localhost exposure controls

Loopback-only is necessary but not sufficient.

Recommended later controls:

- bind only to `127.0.0.1`
- use a random per-launch port
- require a per-launch session token header on every backend request
- refuse requests without the token even if they come from localhost

### Secret handling

The packaged app must not bake secrets into:

- Electron or Tauri bundle config
- frontend assets
- installer metadata
- plaintext `.env` files shipped with the app

Rules to preserve:

- DB passwords remain runtime-only unless a separate secure-storage design is approved later
- `OPENAI_API_KEY` must not be hard-coded into the bundle
- logs must continue to mask secrets and SQL literals

If secret persistence is later required:

- Electron path: prefer OS-backed storage via `safeStorage`
- Tauri path: prefer OS-backed or dedicated secure storage such as `stronghold`

### Desktop shell hardening

If Electron is chosen:

- load only packaged content or trusted HTTPS content
- `nodeIntegration: false`
- `contextIsolation: true`
- `sandbox: true`
- use a narrow preload bridge only
- validate all IPC senders
- restrict navigation and new window creation
- do not expose raw Node or Electron APIs to renderer code

If Tauri is chosen:

- keep capabilities minimal
- grant only required plugin permissions
- scope sidecar execution tightly
- avoid broad shell access

### Avoid the Tauri localhost plugin for the UI

If Tauri is explored later, do not use the Tauri `localhost` plugin to serve the frontend unless there is a strong reason.

The official docs explicitly warn that the localhost plugin brings considerable security risks.

For this project, the safer Tauri direction is:

- bundled frontend assets in the normal Tauri webview
- separate loopback FastAPI sidecar only for backend APIs

### Writable paths

Packaged desktop mode should move writable files into OS-specific application data locations.

Recommended locations later:

- Windows: `%LocalAppData%/<AppName>/`
- macOS: `~/Library/Application Support/<AppName>/`
- Linux: XDG app data directory

Store there:

- SQLite files
- export temp files
- backend diagnostic logs

Do not keep writable state inside the installed app bundle directory.

### Signed distribution

Signed installers and signed update artifacts should be treated as a requirement before any wide rollout.

This matters for:

- user trust
- OS reputation systems
- tamper resistance
- safer update validation

## Suggested Rollout

### Phase 1: Packaging spike

Goal:

- prove frontend shell + packaged backend sidecar startup and shutdown

Scope:

- desktop shell
- bundled backend executable
- random port allocation
- runtime API URL injection
- readiness check
- single-instance lock

### Phase 2: Desktop hardening

Goal:

- reduce local attack surface before broader usage

Scope:

- per-launch session token
- desktop-specific CORS/origin rules
- secure writable paths
- shutdown recovery
- signed builds
- developer-only route review

### Phase 3: Distribution and updates

Goal:

- make desktop release repeatable

Scope:

- CI build pipeline
- packaged backend build per OS
- installer generation
- updater strategy
- release signing and validation

## Final Decision Summary

- The current web-based AI DB Client is a good candidate for desktop packaging.
- The desktop app should keep the existing FastAPI backend and run it locally as a bundled sidecar.
- For the current project structure and team fit, `Electron` is the better first implementation path.
- `Tauri` remains a strong long-term alternative, especially if app size, capability-based hardening, or cross-platform update support become more important.
- The most important implementation concerns are not the window shell itself, but safe backend orchestration, loopback hardening, path management, and signed distribution.

## References

- Tauri sidecar packaging: https://v2.tauri.app/develop/sidecar/
- Tauri updater: https://v2.tauri.app/plugin/updater/
- Tauri capabilities: https://v2.tauri.app/security/capabilities/
- Tauri single instance: https://v2.tauri.app/plugin/single-instance/
- Tauri autostart: https://v2.tauri.app/plugin/autostart/
- Tauri stronghold: https://v2.tauri.app/plugin/stronghold/
- Tauri localhost plugin caution: https://v2.tauri.app/plugin/localhost/
- Electron autoUpdater: https://www.electronjs.org/docs/latest/api/auto-updater
- Electron security checklist: https://www.electronjs.org/docs/latest/tutorial/security
- Electron app lifecycle and single-instance lock: https://www.electronjs.org/docs/latest/api/app
- Electron safeStorage: https://www.electronjs.org/docs/latest/api/safe-storage
