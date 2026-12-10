# Proposal

## Why

Gmail, Calendar and Drive are authorised today one by one, each with its own OAuth desktop client and its own package-specific `auth` flow. The Google Cloud app is in Testing mode, so every refresh token expires after 7 days and the user has to repeat three different flows every week. The user wants to sign in once with their Google account and grant Tony what it needs.

## What Changes

- Tony performs one Google sign-in (installed-app loopback flow with PKCE, offline access, forced consent) with one OAuth desktop client and the union of the scopes the three servers need, then writes the per-server client and token files the three MCP servers already read. The three servers stay and keep doing the actual work; only who performs authorisation changes.
- New CLI group `tony google` with `connect`, `status` (connected, granted and missing scopes per service, refresh still valid) and `disconnect` (removes Tony-written files, optional `--revoke`).
- Desktop: a small «Conectar con Google» control in the minimal chat window sends a new `connect_google` core command; a new `google_auth` core event reports pending / connected (with missing scopes per service) / failed (with a reason, including missing client configuration). Servers are started per task, so the next task loads the new token; the core never writes tokens while a turn is running.
- **BREAKING (configuration)**: `config/.env` variables `GDRIVE_CLIENT_ID` / `GDRIVE_CLIENT_SECRET` are replaced by `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`, documented in `config/.env.example`. The user must reconnect once with `tony google connect` after upgrading.
- **BREAKING (configuration)**: the bundled Viernes `tool.json` points `google-calendar`, `gmail` and `gdrive` at Tony-managed files under `${HOME}/.config/tony/google/`, pins `@isaacphi/mcp-gdrive@0.2.0`, and gives `gmail` a Tony-owned working directory.
- Stdio MCP server entries in `tool.json` accept an optional `cwd` (placeholders resolved at start), needed so the Gmail server can never pick up a stray `gcp-oauth.keys.json` from Tony's working directory.
- Old per-server files (`~/.gmail-mcp`, `~/.config/google-calendar-mcp`, `~/.config/tony/gdrive-mcp`, `~/.config/tony/google-calendar-credentials.json`) are left untouched; the README replaces any per-server authorisation guidance with the single flow and says the old files can be deleted.
- Out of scope: publishing the Google app to Production (README note only), multiple Google accounts, changing which MCP packages are used.

## Capabilities

### New Capabilities
- `google-account`: the single Google sign-in — client configuration, the OAuth flow, the combined scopes and their per-service mapping, the Tony-managed credential files and their formats, connection status and disconnection.
- `google-cli`: the `tony google connect | status | disconnect` commands and their output and exit codes.

### Modified Capabilities
- `agent-definitions`: the tool declaration schema accepts an optional stdio `cwd`; the bundled Viernes agent declares the three Google servers wired to Tony-managed credentials.
- `tony-config`: placeholder resolution at MCP start also covers `cwd`.
- `mcp-connections`: stdio servers are launched in their declared working directory.
- `core-events`: new `google_auth` event.
- `desktop-app`: new `connect_google` command in the core queue and the page command channel; the page offers the «Conectar con Google» control and shows the result.

## Impact

- New package `tony/core/google/` (scopes, OAuth flow with stdlib `http.server`, `urllib`, `secrets`, `hashlib`, `webbrowser`; credential file writer; status). No new dependency.
- `tony/apps/cli/main.py` (new `google` sub-app), `tony/core/orchestrator/commands.py`, `tony/core/orchestrator/runtime.py`, `tony/core/events/core_events.py`, `tony/core/loader/tool_json.py`, `tony/core/mcp/manager.py`, `tony/core/mcp/isolation.py`, `tony/core/config/placeholders.py` (or wherever stdio fields are resolved).
- Desktop page: `bridge/types.ts`, `state/reducer.ts`, `App.tsx`, `TitleBar.tsx` (or a new small component), `ChatPanel.tsx`, `styles.css`.
- `agents/viernes/tool/tool.json`, `config/.env.example`, `README.md`.
- Users: one reconnect after upgrade; old credential files can be removed manually.
