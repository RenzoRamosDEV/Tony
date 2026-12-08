# Spec Delta

## Purpose

Lets the user sign in to Google once, with one OAuth desktop client and the combined scopes, so Tony writes the credentials the Gmail, Calendar and Drive MCP servers read, and can report or remove that connection.

## ADDED Requirements

### Requirement: Google client configuration
The OAuth desktop client SHALL be read from the placeholder variables `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` (`config/.env` or the process environment). If either is missing or empty, a connect attempt SHALL fail with reason `not_configured` naming the missing variables, without opening a browser, contacting Google or writing any file.

#### Scenario: Client configured
- **WHEN** `config/.env` defines non-empty `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`
- **THEN** a connect attempt uses that client id in the authorization request and that client id and secret in the code exchange

#### Scenario: Secret missing
- **WHEN** `GOOGLE_CLIENT_ID` is defined and `GOOGLE_CLIENT_SECRET` is undefined or empty
- **THEN** the attempt fails with reason `not_configured` naming `GOOGLE_CLIENT_SECRET`, no browser is opened, no request is sent and no file is created or changed

#### Scenario: Both missing
- **WHEN** neither variable is defined
- **THEN** the failure names both `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`

### Requirement: Combined Google scopes
A connect attempt SHALL request exactly these scopes, each prefixed with `https://www.googleapis.com/auth/`: `calendar`, `gmail.modify`, `gmail.settings.basic`, `drive.readonly`, `spreadsheets`. They SHALL map to services as: `calendar` → `calendar`; `gmail` → `gmail.modify`, `gmail.settings.basic`; `drive` → `drive.readonly`, `spreadsheets`.

#### Scenario: Requested scopes
- **WHEN** the authorization request is built
- **THEN** its `scope` parameter contains exactly the five scopes, space separated, and no other scope

#### Scenario: Service mapping
- **WHEN** the granted scopes are `https://www.googleapis.com/auth/calendar https://www.googleapis.com/auth/drive.readonly`
- **THEN** `calendar` is missing nothing, `gmail` is missing `gmail.modify` and `gmail.settings.basic`, and `drive` is missing `spreadsheets`

### Requirement: Loopback authorization request
A connect attempt SHALL listen on `127.0.0.1` on an ephemeral port, open the system browser on Google's authorization endpoint with `response_type=code`, the redirect URI `http://127.0.0.1:<port>/`, a fresh random `state`, a PKCE `S256` challenge, `access_type=offline` and `prompt=consent`. If the browser cannot be opened, the attempt SHALL fail with reason `browser_unavailable`.

#### Scenario: Authorization URL parameters
- **WHEN** a connect attempt starts with a configured client and the loopback listener bound to port 53682
- **THEN** the opened URL targets `https://accounts.google.com/o/oauth2/v2/auth` with `redirect_uri=http://127.0.0.1:53682/`, `response_type=code`, `access_type=offline`, `prompt=consent`, `code_challenge_method=S256`, a `code_challenge` equal to the base64url SHA-256 of the verifier without padding, and a non-empty `state`

#### Scenario: Fresh state and verifier per attempt
- **WHEN** two connect attempts are started one after the other
- **THEN** their `state` values differ and their PKCE verifiers differ, each verifier being 43 to 128 characters

#### Scenario: Listener bound to loopback only
- **WHEN** a connect attempt is waiting for the callback
- **THEN** the listener accepts connections only on `127.0.0.1`

#### Scenario: Browser unavailable
- **WHEN** the system browser cannot be opened
- **THEN** the attempt fails with reason `browser_unavailable`, the listener is closed and no file is written

### Requirement: Loopback callback handling
The listener SHALL accept the first request whose `state` matches, answer it with a short local page telling the user to return to Tony, and close. A callback with `error=access_denied` SHALL fail with `denied`, any other `error` with `authorization_failed`; requests with a wrong or missing `state` SHALL be answered with an error page and ignored. With no valid callback within 300 seconds the attempt SHALL fail with `timeout`.

#### Scenario: Valid callback
- **WHEN** the browser is redirected to `http://127.0.0.1:<port>/?state=<state>&code=<code>`
- **THEN** the browser receives a page asking the user to return to Tony, the listener closes and the code is exchanged

#### Scenario: User denies consent
- **WHEN** the callback carries `error=access_denied` and the matching `state`
- **THEN** the attempt fails with reason `denied` and no file is written

#### Scenario: Wrong state ignored
- **WHEN** a request arrives with a `state` different from the attempt's, followed by a valid callback
- **THEN** the first request gets an error page and is ignored, and the valid callback completes the attempt

#### Scenario: Timeout
- **WHEN** no valid callback arrives within 300 seconds (injectable for tests)
- **THEN** the attempt fails with reason `timeout`, the listener is closed and no file is written

### Requirement: Authorization code exchange
The code SHALL be exchanged at `https://oauth2.googleapis.com/token` with the client id, client secret, code, PKCE verifier and the same redirect URI. A non-success response or a network error SHALL fail the attempt with reason `exchange_failed`, carrying only Google's `error` code when present. A successful response without a `refresh_token` SHALL fail with reason `no_refresh_token`. A failed exchange SHALL write no file.

#### Scenario: Successful exchange
- **WHEN** the token endpoint answers 200 with `access_token`, `refresh_token`, `expires_in: 3599`, `scope` and `token_type: "Bearer"` at time `T` ms since epoch
- **THEN** the resulting credential has `expiry_date` equal to `T + 3599000` and keeps the granted `scope` exactly as returned

#### Scenario: Invalid grant
- **WHEN** the token endpoint answers 400 with `{"error": "invalid_grant", "error_description": "Bad Request"}`
- **THEN** the attempt fails with reason `exchange_failed` and detail `invalid_grant`, and no file is written

#### Scenario: Network failure
- **WHEN** the token endpoint cannot be reached
- **THEN** the attempt fails with reason `exchange_failed` and no file is written

#### Scenario: No refresh token
- **WHEN** the token endpoint answers 200 without `refresh_token`
- **THEN** the attempt fails with reason `no_refresh_token` and no file is written

### Requirement: Tony-managed Google credential files
After a successful exchange Tony SHALL write, under `<HOME>/.config/tony/google/` (`HOME` resolved as for `tool.json` placeholders): `oauth-client.json`, `calendar/tokens.json`, `gmail/credentials.json`, `gdrive/.gdrive-server-credentials.json` and `connection.json`, creating missing directories. It SHALL NOT write a `gcp-oauth.keys.json` anywhere.

#### Scenario: All files written
- **WHEN** a connect attempt succeeds and the directory does not exist
- **THEN** the directory, its `calendar`, `gmail` and `gdrive` subdirectories and the five files exist afterwards

#### Scenario: Drive cannot start its own login
- **WHEN** a connect attempt succeeds
- **THEN** no file named `gcp-oauth.keys.json` exists under `<HOME>/.config/tony/google/`

### Requirement: Credential file formats
`oauth-client.json` SHALL be `{"installed": {"client_id", "client_secret", "redirect_uris": ["http://localhost"]}}`. The token object `T` SHALL be `{access_token, refresh_token, expiry_date, scope, token_type: "Bearer"}` with `expiry_date` in integer milliseconds since epoch. `calendar/tokens.json` SHALL be `{"normal": T}`; the Gmail and Drive files SHALL be `T`. `connection.json` SHALL hold `connected_at`, the granted scopes and a client fingerprint, and no secret.

#### Scenario: Golden files
- **WHEN** a connect attempt succeeds with fixed client id, secret, tokens, scopes and clock
- **THEN** each of the five files equals its golden file byte for byte (UTF-8 JSON, two-space indent, trailing newline)

#### Scenario: Connection metadata has no secret
- **WHEN** `connection.json` is written
- **THEN** it contains `connected_at` (UTC ISO 8601), the granted scopes and the first 12 hex characters of the SHA-256 of the client id, and contains neither the client id, the client secret nor any token

### Requirement: Atomic owner-only credential writes
Each credential file SHALL be replaced atomically (written to a temporary file in the same directory, then renamed over the target), so a reader never sees a partial file. On systems with POSIX permissions the directories SHALL be `0700` and the files `0600`. A write failure SHALL fail the attempt with reason `write_failed`.

#### Scenario: Existing file replaced whole
- **WHEN** `gmail/credentials.json` already holds an older token and a connect attempt succeeds
- **THEN** the file holds exactly the new token and no temporary file remains in the directory

#### Scenario: POSIX permissions
- **WHEN** a connect attempt succeeds on Linux or macOS
- **THEN** `<HOME>/.config/tony/google/` and its subdirectories have mode `0700` and every written file has mode `0600`

#### Scenario: Write failure
- **WHEN** the credential directory cannot be written
- **THEN** the attempt fails with reason `write_failed` and no temporary file remains

### Requirement: Stray Gmail client file removed
Because the Gmail server copies a `gcp-oauth.keys.json` found in its working directory over its configured client file, a successful connect SHALL delete `<HOME>/.config/tony/google/gmail/gcp-oauth.keys.json` if it exists, and status SHALL report its presence.

#### Scenario: Stray file deleted on connect
- **WHEN** `gmail/gcp-oauth.keys.json` exists and a connect attempt succeeds
- **THEN** that file no longer exists

#### Scenario: Stray file reported
- **WHEN** `gmail/gcp-oauth.keys.json` exists and status is requested
- **THEN** status reports the stray file and that it will be removed on the next connect

### Requirement: Partial consent reported
When Google grants only some of the requested scopes, the connect attempt SHALL still write the files with the granted scopes and SHALL report success together with the missing scopes per service; services with nothing missing SHALL be omitted from that report.

#### Scenario: Gmail scopes unticked
- **WHEN** the token response `scope` contains `calendar`, `drive.readonly` and `spreadsheets` only
- **THEN** the files are written with that `scope` and the result is connected with missing scopes `{"gmail": ["https://www.googleapis.com/auth/gmail.modify", "https://www.googleapis.com/auth/gmail.settings.basic"]}`

#### Scenario: Everything granted
- **WHEN** the token response `scope` contains all five scopes
- **THEN** the result is connected with an empty missing-scopes report

### Requirement: Google connection status
Status SHALL report, from the Tony-managed files: whether Tony is connected (all three token files present with a `refresh_token`), `connected_at`, the granted and missing scopes per service, whether the configured client still matches the fingerprint, and the stray Gmail file. It SHALL verify the refresh token with one refresh request whose new access token is discarded.

#### Scenario: Not connected
- **WHEN** `connection.json` or any token file is missing
- **THEN** status reports not connected and lists which of `calendar`, `gmail` and `drive` lack a token, and sends no request

#### Scenario: Refresh still valid
- **WHEN** Tony is connected and the token endpoint answers the refresh request with 200
- **THEN** status reports the connection as valid and no credential file is changed

#### Scenario: Refresh expired
- **WHEN** Tony is connected and the token endpoint answers the refresh request with `invalid_grant`
- **THEN** status reports the connection as expired and says to reconnect

#### Scenario: Refresh unverifiable
- **WHEN** Tony is connected and the token endpoint cannot be reached
- **THEN** status reports the connection as unverified because of a network error

#### Scenario: Client changed
- **WHEN** `GOOGLE_CLIENT_ID` no longer matches the fingerprint stored in `connection.json`
- **THEN** status reports that the client changed and that a reconnect is required, and sends no refresh request

### Requirement: Google disconnection
Disconnect SHALL delete the Tony-written files (`oauth-client.json`, the three token files, `connection.json`) that exist and SHALL NOT touch any other file, including the old per-server files. With revocation requested it SHALL first send the refresh token to `https://oauth2.googleapis.com/revoke`; a failed revocation SHALL be reported and the local files SHALL still be deleted.

#### Scenario: Local disconnect
- **WHEN** Tony is connected and disconnect runs without revocation
- **THEN** the five Tony-written files no longer exist, no request is sent, and `~/.gmail-mcp/credentials.json` is unchanged if present

#### Scenario: Revoke
- **WHEN** disconnect runs with revocation and the revoke endpoint answers 200
- **THEN** the refresh token was posted to the revoke endpoint and the five files no longer exist

#### Scenario: Revoke fails
- **WHEN** disconnect runs with revocation and the revoke endpoint cannot be reached
- **THEN** the revocation failure is reported and the five files no longer exist

#### Scenario: Nothing to disconnect
- **WHEN** none of the Tony-written files exist
- **THEN** disconnect reports that Tony was not connected and changes nothing

### Requirement: Google secrets never exposed
No CLI output, core event, log line or error message SHALL contain the client secret, an access token, a refresh token, an authorization code or a PKCE verifier. Error details SHALL be limited to the failure reason and Google's `error` code.

#### Scenario: Exchange error body not echoed
- **WHEN** the token endpoint fails with a body that contains the submitted code and verifier
- **THEN** the reported failure contains only `exchange_failed` and the `error` code, not the code nor the verifier

#### Scenario: Successful connect output
- **WHEN** a connect attempt succeeds with known token values
- **THEN** none of those token values nor the client secret appear in the CLI output or in any published event
