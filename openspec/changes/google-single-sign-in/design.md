# Design

## Context

- Motivation: see proposal.md — Why. Requirements: `specs/google-account`, `specs/google-cli`, and the deltas for `agent-definitions`, `tony-config`, `mcp-connections`, `core-events`, `desktop-app`.
- Facts established from the three packages' public source (Calendar `v2.8.1`, Gmail `1.1.11` at commit `a890d19`, Drive `0.2.0` at commit `5a94bdc`; the local npm cache was not inspected):
  - None of them validates the stored scopes; each accepts an externally written token issued by the client it refreshes with.
  - Calendar: client file `GOOGLE_OAUTH_CREDENTIALS` (`installed` accepted); token `{"normal": T}` at `GOOGLE_CALENDAR_MCP_TOKEN_PATH`; skips accounts without `access_token`; persists refreshes atomically; never opens a browser on its own in stdio mode.
  - Gmail: client file `GMAIL_OAUTH_PATH` (`installed`/`web` only); flat `T` at `GMAIL_CREDENTIALS_PATH`; runs its own login only with argv `auth`; does not persist refreshes; does not create its directory; copies `cwd/gcp-oauth.keys.json` over `GMAIL_OAUTH_PATH` if present.
  - Drive: refreshes with env `CLIENT_ID`/`CLIENT_SECRET`; flat `T` at `<GDRIVE_CREDS_DIR>/.gdrive-server-credentials.json`; throws on a missing/invalid `expiry_date`; on missing/invalid token or failed refresh it starts its own login using `<GDRIVE_CREDS_DIR>/gcp-oauth.keys.json`; overwrites the token file non-atomically on refresh.
- Published tarballs checked with `npm pack` (not executed):
  - `@cocal/google-calendar-mcp@2.8.1` (`build/index.js`): matches — `GOOGLE_OAUTH_CREDENTIALS` with `installed`, `{"normal": T}` at `GOOGLE_CALENDAR_MCP_TOKEN_PATH`, accounts without `access_token` skipped, temp-file + `rename` persistence.
  - `@gongrzhe/server-gmail-autoauth-mcp@1.1.11` (`dist/index.js`): matches — `GMAIL_OAUTH_PATH` (`installed`/`web`), flat `T` at `GMAIL_CREDENTIALS_PATH`, login only on argv `auth`, no refresh persistence, `cwd/gcp-oauth.keys.json` copied over the client file.
  - `@isaacphi/mcp-gdrive@0.2.0` (`dist/auth.js`): matches — `CLIENT_ID`/`CLIENT_SECRET` env, flat `T` at `<GDRIVE_CREDS_DIR>/.gdrive-server-credentials.json`, invalid `expiry_date` throws (caught → own login with `<GDRIVE_CREDS_DIR>/gcp-oauth.keys.json`), non-atomic overwrite on refresh.
- Tony facts (observed in code):
  - MCP servers live only for one task: `runner._proxied_tools` opens an `McpManager` per task run; the desktop also probes servers at start and on `tool.json` change (`config/reload.mcp_probe`). There is no long-lived Google server process to restart.
  - `tool.json` stdio entries have no `cwd`; processes inherit Tony's working directory (repo root / `TONY_HOME`).
  - `load_variables` already sets `HOME` from `Path.home()` on Windows, so `${HOME}` in `tool.json` and Tony's own path computation agree.
  - Every non-empty `config/.env` value is a secret and masked in CLI output and events (`masker_for`, `MaskingPublisher`).
  - No HTTP client dependency is installed; `pyproject.toml` has none of `requests`, `httpx` (direct), `google-auth*`.

## Goals / Non-Goals

**Goals:**
- One OAuth client, one consent, three working servers; reconnect in one action (CLI or desktop) when the 7-day Testing expiry hits.
- Keep the Google sign-in logic in core, framework-free, behind ports so tests never touch the network or a real browser.

**Non-Goals:**
- Tony refreshing or brokering tokens at runtime for the servers (each server keeps refreshing itself).
- Showing the Google account email (would need the extra `openid email` scopes).
- Coordinating writes with a concurrently running CLI process or routine tasks (see Risks).
- Migrating or deleting old per-server credential files.

## Decisions

### D1. Stdlib OAuth flow instead of `google-auth-oauthlib`
- Loopback uses `ThreadingHTTPServer` with daemon request threads and a per-handler read timeout. The wait uses a completion event and a monotonic global deadline, independent of request reads. Close stops the accept loop, shuts down active sockets, joins the server and handler threads and releases any pending wait; repeated close is harmless. Request logging stays silenced, including disconnects during shutdown.
- Choice: `http.server` (loopback listener, request logging silenced so `?code=…&state=…` never reaches stderr), `urllib.request` (form-encoded token/refresh/revoke POSTs: `grant_type=authorization_code` for the exchange, `grant_type=refresh_token` for the refresh), `secrets` + `hashlib` + `base64` (state, PKCE S256), `webbrowser` (browser).
- Why: the flow is three HTTP calls plus a one-shot listener (~150 lines); the library would add `google-auth`, `oauthlib`, `requests-oauthlib`, `requests` to a desktop app that otherwise needs none of them, and it hides the exchange behind objects that are harder to fake.
- Alternative rejected: `google-auth-oauthlib.InstalledAppFlow.run_local_server` — less code, but heavier dependency tree, and its local server/browser are not injectable without monkeypatching.

### D2. Module decomposition (Ports and Adapters)
New package `tony/core/google/`:

| Module | Responsibility | Kind |
|---|---|---|
| `scopes.py` | scope constants, service map, `missing_by_service(granted)` | pure domain |
| `client.py` | `GoogleClient(id, secret)` from `Variables`; missing-variable result; fingerprint | pure domain |
| `flow.py` | `connect(client, ports, clock, timeout)` → `Connected(token, missing)` / `Failed(reason, detail)`; PKCE + URL building; token object `T` construction | pure orchestration over ports |
| `ports.py` | `CallbackListener`, `BrowserOpener`, `TokenEndpoint` protocols; `TokenEndpointError(code)`, `EndpointUnreachable` | ports |
| `loopback.py` | one-shot `127.0.0.1` listener on port 0, state check, Spanish result page, timeout | adapter |
| `endpoint.py` | `urllib` POSTs to `oauth2.googleapis.com/token` and `/revoke`; parses only `error` from failures | adapter |
| `files.py` | `GoogleFiles(base)`: layout, golden-format serialisation, atomic private writes, stray Gmail file, remove | adapter (filesystem) |
| `status.py` | `inspect(files, client, endpoint)` → `GoogleStatus` | orchestration |

- `flow.connect` is synchronous and blocking (listener wait); callers run it in a thread (a daemon thread awaited like `asyncio.to_thread` in the core, so a pending browser wait never delays app exit; directly in the CLI).
- `defaults.py` builds the real ports (`LoopbackListener`, `webbrowser.open` returning `False` on `webbrowser.Error`, `GoogleTokenEndpoint`) for both the CLI and the core.
- File writing is a separate step from `connect`, so the core can delay it behind the turn gate (D7) and the CLI can write immediately.

### D3. File layout under `${HOME}/.config/tony/google/`
```
oauth-client.json                      Calendar + Gmail client file ({"installed": ...})
calendar/tokens.json                   {"normal": T}     (calendar/ is also Calendar's cwd)
gmail/credentials.json                 T        (gmail/ is also Gmail's cwd)
gdrive/.gdrive-server-credentials.json T
connection.json                        {connected_at, scopes, client_fingerprint}
```
- One shared client file: both Calendar and Gmail accept `installed`; one source avoids drift.
- No client file for Drive (D4).
- `connection.json` gives status `connected_at`, granted scopes and a client fingerprint (SHA-256 prefix of the client id) without parsing three package formats and without storing secrets; disconnect uses the fixed file list, never a glob.
- JSON serialisation: UTF-8, two-space indent, trailing newline, key order fixed — this is what the golden files pin.

### D4. Drive gets no `gcp-oauth.keys.json`
- Drive's own login needs `<GDRIVE_CREDS_DIR>/gcp-oauth.keys.json`; without it, a missing/expired token makes the Drive server fail and be marked down (existing failure isolation) instead of popping up an unexpected second browser login from inside a task.
- Trade-off: a Drive-only failure gives a server-down reason instead of self-healing; the remedy (reconnect) is the same one action for all three services.

### D5. Optional `cwd` for stdio servers (Gmail stray-file hazard)
- Gmail copies `process.cwd()/gcp-oauth.keys.json` over its client file. Tony's cwd is the repo/`TONY_HOME`, which the user controls and could contain that file (common when following package READMEs).
- Choice: add `cwd` (stdio only, placeholders resolved at start) to the `tool.json` schema and pass it to `StdioServerParameters` in both the plain and isolated paths; Gmail runs in `google/gmail/`, a directory only Tony writes; connect deletes a stray `gcp-oauth.keys.json` there and status reports one.
- Alternatives rejected: warning about a stray file in Tony's cwd (does not make it impossible); wrapping Gmail in a shell `cd` command (platform-specific, breaks `stdio_command` on Windows).
- `tony mcp add` does not gain `--cwd` (not needed by this change).
- Review follow-up: Calendar also gets a Tony-owned `cwd` (`google/calendar/`), because its legacy migration imports `cwd/.gcp-saved-tokens.json` when its token is missing. Connect deletes stray login material in all three directories (`gmail/gcp-oauth.keys.json`, `gdrive/gcp-oauth.keys.json`, `calendar/.gcp-saved-tokens.json`) and status reports each.

### D5b. Calendar `manage-accounts` denied by the shipped Edith policy
- `manage-accounts` with `action=add` starts the Calendar package's own OAuth server (listening without a hostname, i.e. on every interface) and returns a URL; it stays exposed even with the package's tool filtering.
- Choice: the existing mechanism — a shipped `deny` rule `google-calendar.manage-accounts` in `agents/edith/policy.yaml`, placed before the Calendar allow rules. A deny also stops «Permitir siempre» being offered. The previous `user-always/google-calendar.manage-accounts` allow rule in the bundled file is removed, because first-match would let it win.
- Alternative rejected: a tool-filter field in `tool.json` (new schema surface for one tool).

### D6. "Restart the Google servers after connect" is satisfied by construction
- The brief asked the running core to restart the three servers. Observed: no Google server outlives a task (D-Context). The next task starts fresh processes that read the new files, so no restart mechanism is added (YAGNI); the requirement is expressed as "next task uses the new credentials" (`desktop-app` delta).

### D7. Turn gate for writes in the core
- Risk addressed: a task in flight could hold old Drive/Calendar processes that persist an older token over the new file after connect.
- Choice: an `asyncio.Lock` held by `_answer_turns` around each turn; the connect job acquires it only for the file-write step. The browser wait itself does not block turns, so the user can keep chatting.
- Guards before starting: Edith session locked → `failed/locked`; attempt already pending → `failed/in_progress`; client missing → `failed/not_configured` (no `pending`).

### D8. Edith: no confirmation for connecting
- Edith's policy governs tools invoked by agents. Connecting is a direct user action (CLI, or a page control behind the PIN overlay) and is not exposed as an agent tool or native, so no agent can trigger it.
- The Google consent screen is itself the explicit, per-scope consent; adding an Edith card would ask twice for the same decision.
- Defence in depth: the core refuses `connect_google` while the Edith session is locked (D7), so an unattended unlocked-then-locked window cannot be used to grant access.
- `disconnect` is CLI-only and destructive only to Tony's own files; no confirmation either.

### D9. Event shape and page presentation
- Validate the exchange before constructing `T`: both tokens must be non-empty strings, and `expires_in` must be a finite positive number (excluding booleans). Reuse `no_refresh_token` for a missing/invalid refresh token and `exchange_failed` without detail for other malformed responses, preserving the existing reason set and UI mappings. Convert seconds to integer milliseconds after multiplication, retaining fractional seconds. A failed validation never reaches the file-writing step.
- One event type `google_auth` with a fixed field set (`state`, `reason`, `detail`, `missing_scopes`), nullable fields always present — easy to type in `bridge/types.ts` and to golden-test.
- Not added to `EventReplay`: a reopened page does not need to re-show a past notice; a pending attempt finishes within 300 s anyway.
- Page: a small icon button in `TitleBar` (generic account icon plus accessible name; no Google brand asset), and a `notice` message kind in the chat list. No new panel, consistent with the minimal chat layout.
- A `failed`/`in_progress` event rejects a second command only; the page ignores it for the control state and adds no notice, so the first attempt keeps the control disabled until its own final event.
- Failure reasons (closed set): `not_configured`, `locked`, `in_progress`, `browser_unavailable`, `listener_unavailable`, `denied`, `authorization_failed`, `timeout`, `exchange_failed`, `no_refresh_token`, `write_failed`. `detail` carries missing variable names (space-separated) or Google's `error` code only.

### D10. Status verifies with a discarded refresh
- An HTTP success is insufficient: only an object containing a non-empty string `access_token` confirms a valid refresh. Missing, empty or wrongly typed tokens and non-object responses produce `unverified`; no response values are included in diagnostics and no files change.
- A refresh request is the only reliable way to detect the Testing-mode 7-day expiry (`invalid_grant`). The new access token is discarded so status never writes files that a running server may also write.
- Network failure → `unverified`, exit 1 (status is a health check; non-zero means "not known healthy").

### D11. CLI never prints the authorization URL
- The URL contains the client id, which is a `config/.env` value and therefore masked; a masked URL is useless. If the browser cannot open, connect fails with `browser_unavailable`. Revisit only if headless use is requested.

### D12. Atomic private writes, per file
- `tempfile.mkstemp(dir=target.parent)` → write → `flush`/`fsync` → `os.replace`; directories `0700`, files `0600` via `os.chmod` when `os.name == "posix"`. On Windows the files inherit the user-profile ACL (`%USERPROFILE%\.config\...`), which already excludes other users; no ACL editing.
- Write order: delete the existing `connection.json` first, then token files, then `oauth-client.json`, stray-file removal, and `connection.json` last, so `connection.json` present ⇒ the rest was written by the same attempt. A crash mid-way leaves status reporting `incomplete` (token files without `connection.json`), never the old connection over mixed files.
- Status validates the five files before refreshing (client file shape, non-empty string id and secret both matching configuration, Calendar `access_token`, Drive integer `expiry_date`, one shared `refresh_token`) and reports `invalid` with the problem, sending nothing. Invalid installed client fields reuse `client_file`.

### Desktop sequence
```mermaid
sequenceDiagram
  participant P as Page
  participant C as Core
  participant B as Browser
  participant G as Google
  P->>C: connect_google
  C->>C: guards (locked / in_progress / client)
  C->>B: open auth URL (127.0.0.1:port, PKCE, state)
  C-->>P: google_auth pending
  B->>G: consent
  G->>C: redirect ?code&state (loopback)
  C->>G: POST /token (code, verifier, client)
  C->>C: await turn gate, write files
  C-->>P: google_auth connected {missing_scopes}
```

### Testing strategy
- Fakes (preferred): `FakeListener` (scripted callbacks, records bound host), `FakeBrowser` (records URL, can fail), `FakeTokenEndpoint` (scripted responses/errors, records forms), fixed clock and seeded randomness for state/verifier.
- Golden files under `tests/golden/google/` for `oauth-client.json`, `calendar/tokens.json`, `gmail/credentials.json`, `gdrive/.gdrive-server-credentials.json`, `connection.json`, and for the `google_auth` event sequence.
- Real loopback tests bind `127.0.0.1:0` and send requests with `urllib` to localhost only (no external network), with short injected deadlines. Idle sockets and incomplete headers must not block a later callback or extend the deadline; close must release sockets and a pending wait. Logging remains silent.
- Equivalence classes / boundaries: scope subsets (none, each service, all), positive integer/fractional `expires_in`, rejected zero/negative/non-numeric/non-finite/boolean expiry, missing/empty/non-string tokens, verifier length 43/128, missing one/both variables, timeout just before/after. Stored id/secret tests cover missing, empty, wrongly typed and mismatched values; invalid refresh responses never count as healthy and leave files unchanged.
- Error guessing: extra fields in the token response, `scope` missing from the response (treat as nothing granted), duplicate callbacks, stray Gmail file, read-only directory.
- Suites run in chunks (one directory or file per `pytest` invocation) because of low memory; mutation runs scoped to the new/changed modules with a 3-minute cap.

## Risks / Trade-offs

- [Package internals differ from the public source read] → Calendar and Gmail are pinned to the read versions and Drive gets pinned to `0.2.0`; an implementation task inspects the installed packages' auth files once before wiring and records any difference in this design.
- [Accepted: cross-process coordination] Routines, other CLI processes and `mcp_probe` server starts are not behind the turn gate; a Drive/Calendar refresh started before a reconnect can write back an older token afterwards. Accepted because it is the same account and client and old refresh tokens stay valid until revoked; no cross-process lock is added.
- [Accepted: Windows ACLs] Files live under `%USERPROFILE%`, which inherits owner-only ACLs by default; Tony does not inspect or edit ACLs.
- [CLI `tony google connect` while the desktop runs a task] → cannot be coordinated across processes; README says to reconnect from the desktop control or while no task runs. Worst case: one Drive refresh overwrites with a still-valid older token.
- [Routine (scheduled) tasks are not behind the turn gate] → same worst case as above; accepted, routines are rare and the window is the few milliseconds of writing.
- [Testing-mode refresh tokens expire every 7 days] → one-action reconnect, `status` detects expiry; README notes publishing the app to Production as an optional step outside Tony.
- [Upgrading breaks Drive until reconnect: `GDRIVE_CLIENT_*` no longer read] → called out as BREAKING; status/connect messages point to `tony google connect`; README migration section.
- [Partial consent leaves a service unusable] → reported per service in CLI, event and notice; the servers' own API errors remain the runtime signal.
- [Gmail before the first connect: `cwd` missing → server down] → expected; its reason names the server, and Gmail would fail without a token anyway.
- [Masking makes `GOOGLE_CLIENT_ID` appear as `***` in any message] → messages name variables, never values.
- [Flatpak: browser opening from the sandbox] → `webbrowser` uses `xdg-open`, which the portal handles; the loopback listener works inside the sandbox network namespace. Verified manually in a follow-up, not in CI.

## Migration Plan

1. Create one OAuth desktop client in the existing Google Cloud project (or reuse one of the three), and enable the Calendar, Gmail, Drive and Sheets APIs if not already enabled.
2. Put its id/secret in `config/.env` as `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`; delete `GDRIVE_CLIENT_ID` / `GDRIVE_CLIENT_SECRET`.
3. Run `tony google connect` (or press «Conectar con Google»), then `tony google status`.
4. Optionally delete `~/.gmail-mcp`, `~/.config/google-calendar-mcp`, `~/.config/tony/gdrive-mcp`, `~/.config/tony/google-calendar-credentials.json`.
- Rollback: revert the commit; the old per-server files were never touched, so the previous `tool.json` works again with the old `GDRIVE_CLIENT_*` variables restored.

## Open Questions

- None blocking. Whether to add `--cwd` to `tony mcp add` can be decided if a second server needs it.
