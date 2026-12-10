# google-account Specification

## Purpose

Lets the user sign in to Google once, with one OAuth desktop client and the combined scopes, so Tony writes the credentials the Gmail, Calendar and Drive MCP servers read, and can report or remove that connection.

## Requirements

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
A connect attempt SHALL request exactly `openid`, `profile` and these scopes, each prefixed with `https://www.googleapis.com/auth/`: `calendar`, `gmail.modify`, `gmail.settings.basic`, `drive.readonly`, `spreadsheets`. They SHALL map to services as: `calendar` → `calendar`; `gmail` → `gmail.modify`, `gmail.settings.basic`; `drive` → `drive.readonly`, `spreadsheets`. `openid` and `profile` belong to no service and SHALL never be reported as missing.

#### Scenario: Requested scopes
- **WHEN** the authorization request is built
- **THEN** its `scope` parameter contains exactly `openid`, `profile` and the five service scopes, space separated, and no other scope

#### Scenario: Service mapping
- **WHEN** the granted scopes are `https://www.googleapis.com/auth/calendar https://www.googleapis.com/auth/drive.readonly`
- **THEN** `calendar` is missing nothing, `gmail` is missing `gmail.modify` and `gmail.settings.basic`, and `drive` is missing `spreadsheets`

#### Scenario: Identity scopes not reported
- **WHEN** the granted scopes contain the five service scopes but neither `openid` nor `https://www.googleapis.com/auth/userinfo.profile`
- **THEN** the missing-scopes report is empty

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
- **WHEN** the system browser cannot be opened, or opening it raises an operating-system error
- **THEN** the attempt fails with reason `browser_unavailable`, the listener is closed and no file is written

### Requirement: Loopback listener failure
If the loopback listener cannot bind or fails while waiting with an operating-system error, the attempt SHALL fail with reason `listener_unavailable` and no detail, close the listener, send no request and write no file.

#### Scenario: Port cannot be bound
- **WHEN** binding the loopback listener raises an operating-system error
- **THEN** the attempt fails with reason `listener_unavailable`, the listener is closed and no request is sent

### Requirement: Loopback callback handling
The listener SHALL accept the first request whose `state` matches, answer it with a short page telling the user to return to Tony, and close. `error=access_denied` SHALL fail with `denied`, any other `error` with `authorization_failed`; a wrong or missing `state` SHALL get an error page and be ignored. With no valid callback within 300 seconds the attempt SHALL fail with `timeout`. Idle connections SHALL NOT block a callback or extend the deadline; closing SHALL free all sockets and threads.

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

#### Scenario: Idle connection followed by a valid callback
- **WHEN** a socket is opened without sending complete request headers, then another connection sends a valid callback
- **THEN** the valid callback completes promptly, and closing the listener releases both connections

#### Scenario: Idle connection without a callback
- **WHEN** a socket remains open without sending request headers and no valid callback arrives
- **THEN** the wait returns no callback at the configured global deadline, and closing the listener releases the idle socket and its handler

#### Scenario: Close during a pending wait
- **WHEN** the listener is closed while waiting with an idle connection
- **THEN** the wait ends promptly, all sockets and handler threads are released, and closing it again is harmless

### Requirement: Loopback requests not logged
The loopback listener SHALL NOT log requests: no request line, query string, code or state reaches stdout, stderr or the logging system.

#### Scenario: Callback requests not logged
- **WHEN** a valid callback, a wrong-state request and an `error` callback reach the listener
- **THEN** nothing containing the code, the state or the request query is written to stdout, stderr or the logging system

### Requirement: Authorization code exchange
The code SHALL be exchanged by a form-encoded POST to `https://oauth2.googleapis.com/token` of exactly `grant_type=authorization_code`, `code`, `code_verifier`, `client_id`, `client_secret` and the same `redirect_uri`. Success SHALL require non-empty string `access_token` and `refresh_token` and a positive numeric `expires_in`. A bad `refresh_token` SHALL fail with `no_refresh_token`, anything else with `exchange_failed` (at most Google's `error` code). A failed exchange SHALL write no file.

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

#### Scenario: Invalid exchange fields
- **WHEN** the token endpoint answers 200 with a missing, empty or non-string `access_token`, or a missing, null, non-numeric, boolean, non-finite or non-positive `expires_in`
- **THEN** the attempt returns a controlled failure with reason `exchange_failed` and no detail, and no file is created or changed

#### Scenario: Invalid refresh token in an exchange
- **WHEN** the token endpoint answers 200 with an empty or non-string `refresh_token`
- **THEN** the attempt fails with reason `no_refresh_token` and no file is created or changed

#### Scenario: Fractional expiry
- **WHEN** an otherwise valid exchange response has `expires_in: 0.5` at time `T` ms since epoch
- **THEN** the resulting credential has integer `expiry_date` equal to `T + 500`

### Requirement: Tony-managed Google credential files
After a successful exchange Tony SHALL first delete an existing `connection.json`, then write, under `<HOME>/.config/tony/google/` (`HOME` resolved as for `tool.json` placeholders): `oauth-client.json`, `calendar/tokens.json`, `gmail/credentials.json`, `gdrive/.gdrive-server-credentials.json` and `connection.json`, creating missing directories. It SHALL NOT write a `gcp-oauth.keys.json` anywhere.

#### Scenario: All files written
- **WHEN** a connect attempt succeeds and the directory does not exist
- **THEN** the directory, its `calendar`, `gmail` and `gdrive` subdirectories and the five files exist afterwards

#### Scenario: Drive cannot start its own login
- **WHEN** a connect attempt succeeds
- **THEN** no file named `gcp-oauth.keys.json` exists under `<HOME>/.config/tony/google/`

#### Scenario: Reconnect fails half-way
- **WHEN** Tony was connected and a new connect attempt fails while writing the token files
- **THEN** `connection.json` no longer exists, so status reports the connection as incomplete instead of the old connection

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

### Requirement: Stray server login files removed
A successful connect SHALL delete, under `<HOME>/.config/tony/google/`, the files the servers would pick up as login material — `gmail/gcp-oauth.keys.json` (Gmail copies it over its client file), `gdrive/gcp-oauth.keys.json` (Drive's own login) and `calendar/.gcp-saved-tokens.json` (Calendar's legacy migration) — and status SHALL report each one present.

#### Scenario: Stray files deleted on connect
- **WHEN** `gmail/gcp-oauth.keys.json`, `gdrive/gcp-oauth.keys.json` and `calendar/.gcp-saved-tokens.json` exist and a connect attempt succeeds
- **THEN** none of them exists afterwards

#### Scenario: Stray file reported
- **WHEN** `gdrive/gcp-oauth.keys.json` exists and status is requested
- **THEN** status reports that stray file and that it will be removed on the next connect

### Requirement: Partial consent reported
When Google grants only some of the requested scopes, the connect attempt SHALL still write the files with the granted scopes and SHALL report success together with the missing scopes per service; services with nothing missing SHALL be omitted from that report.

#### Scenario: Gmail scopes unticked
- **WHEN** the token response `scope` contains `calendar`, `drive.readonly` and `spreadsheets` only
- **THEN** the files are written with that `scope` and the result is connected with missing scopes `{"gmail": ["https://www.googleapis.com/auth/gmail.modify", "https://www.googleapis.com/auth/gmail.settings.basic"]}`

#### Scenario: Everything granted
- **WHEN** the token response `scope` contains all five scopes
- **THEN** the result is connected with an empty missing-scopes report

### Requirement: Google connection status
Status SHALL report from the Tony-managed files: connected or not, `connected_at`, missing scopes per service, whether the client matches the fingerprint, and stray login files. It SHALL check the refresh token with one form-encoded POST of exactly `grant_type=refresh_token`, `refresh_token`, `client_id` and `client_secret`, discarding the new access token. Only a response object with a non-empty string `access_token` SHALL count as valid; else status SHALL report `unverified`.

#### Scenario: Not connected
- **WHEN** `connection.json` or any token file is missing
- **THEN** status reports not connected and lists which of `calendar`, `gmail` and `drive` lack a token, and sends no request

#### Scenario: Refresh still valid
- **WHEN** Tony is connected and the token endpoint answers the refresh request with 200 and a non-empty string `access_token`
- **THEN** status reports the connection as valid and no credential file is changed

#### Scenario: Invalid refresh response
- **WHEN** the refresh endpoint returns `{}`, a non-object response, or a missing, empty, null or non-string `access_token`
- **THEN** status reports the connection as unverified, does not report a healthy connection and leaves every credential file unchanged

#### Scenario: Refresh expired
- **WHEN** Tony is connected and the token endpoint answers the refresh request with `invalid_grant`
- **THEN** status reports the connection as expired and says to reconnect

#### Scenario: Refresh unverifiable
- **WHEN** Tony is connected and the token endpoint cannot be reached
- **THEN** status reports the connection as unverified because of a network error

#### Scenario: Client changed
- **WHEN** `GOOGLE_CLIENT_ID` no longer matches the fingerprint stored in `connection.json`
- **THEN** status reports that the client changed and that a reconnect is required, and sends no refresh request

### Requirement: Google credential files validated before refresh
Before any request, status SHALL check that `connection.json` exists (else `incomplete` when token files exist), that `oauth-client.json` is `{"installed": {...}}` with non-empty `client_id` and `client_secret` matching the configured client, that the Calendar `access_token` is a non-empty string, that the Drive `expiry_date` is an integer, and that all three tokens share one non-empty string `refresh_token`. A failed check SHALL be reported as `invalid` naming the problem, with no request.

#### Scenario: Incomplete connection
- **WHEN** token files exist but `connection.json` is missing
- **THEN** status reports the connection as incomplete, says to reconnect and sends no request

#### Scenario: Invalid files
- **WHEN** `oauth-client.json` is missing, the Drive `expiry_date` is not an integer, or the Gmail token's `refresh_token` differs from the Calendar one
- **THEN** status reports the connection as invalid naming that problem, says to reconnect and sends no request

#### Scenario: Non-string token fields
- **WHEN** a token's `refresh_token` is a list, number, object or boolean, or the Calendar `access_token` is a number
- **THEN** status reports `invalid` with problem `refresh_token` or `calendar_access_token`, without crashing and with no request

#### Scenario: Invalid installed client secret
- **WHEN** `oauth-client.json` has the configured `installed.client_id` but its `installed.client_secret` is missing, empty, non-string or different from the configured secret
- **THEN** status reports `invalid` with problem `client_file`, sends no refresh request and leaves every file unchanged

### Requirement: Google disconnection
Disconnect SHALL delete the Tony-written files that exist, `connection.json` first, then `oauth-client.json`, the three token files and `profile.json`, attempting each independently and reporting each one it cannot delete, and SHALL NOT touch any other file. With revocation requested it SHALL first send a string refresh token to `https://oauth2.googleapis.com/revoke`; a failed revocation SHALL be reported and the local files SHALL still be deleted.

#### Scenario: Local disconnect
- **WHEN** Tony is connected with a stored profile and disconnect runs without revocation
- **THEN** the five Tony-written credential files and `profile.json` no longer exist, no request is sent, and `~/.gmail-mcp/credentials.json` is unchanged if present

#### Scenario: Revoke
- **WHEN** disconnect runs with revocation and the revoke endpoint answers 200
- **THEN** the refresh token was posted to the revoke endpoint and the five files no longer exist

#### Scenario: Revoke fails
- **WHEN** disconnect runs with revocation and the revoke endpoint cannot be reached
- **THEN** the revocation failure is reported and the five files no longer exist

#### Scenario: Revoke answer truncated or stalled
- **WHEN** the revoke endpoint closes before the announced body ends, or stalls while sending an error body past the timeout
- **THEN** the endpoint is treated as unreachable, the revocation failure is reported and the files are still deleted

#### Scenario: One file cannot be deleted
- **WHEN** one Tony-written file cannot be deleted
- **THEN** `connection.json` and every other file are deleted and that file is reported as not deleted

#### Scenario: Profile file only
- **WHEN** only `profile.json` exists and disconnect runs
- **THEN** `profile.json` is deleted and reported as removed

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

### Requirement: Google profile from the id_token
After a successful exchange Tony SHALL read `name` and `picture` from the payload of the `id_token` in the token response, decoding it as base64url JSON without verifying its signature (it comes directly from Google's token endpoint over TLS). A missing, malformed or non-string claim SHALL be treated as absent, and a missing or malformed `id_token` SHALL NOT fail the connection.

#### Scenario: Claims read
- **WHEN** the token response has an `id_token` whose payload holds `name: "Ada Prueba"` and `picture: "https://lh3.googleusercontent.com/a/x"`
- **THEN** the profile name is `Ada Prueba` and the picture URL is used for the download

#### Scenario: No id_token
- **WHEN** the token response has no `id_token`
- **THEN** the attempt still ends connected and no profile name or picture is stored

#### Scenario: Malformed id_token
- **WHEN** the `id_token` has fewer than three parts, invalid base64url, a non-object payload, or a `name` that is a number
- **THEN** the attempt still ends connected and each unusable claim is treated as absent

### Requirement: Google profile picture download
The picture SHALL be downloaded once per connect with a single HTTPS GET to a host that is a subdomain of `googleusercontent.com` (the bare domain is rejected), without following redirects, with a 10 second timeout, accepting only an HTTP 200 response of type `image/png`, `image/jpeg`, `image/gif` or `image/webp` of at most 1 MiB. Any other case, including SVG, SHALL store no picture and SHALL NOT fail the connection.

#### Scenario: Picture stored
- **WHEN** the picture URL is `https://lh3.googleusercontent.com/a/x` and it answers 200 `image/png` with 20 KiB
- **THEN** the stored profile holds that image

#### Scenario: Disallowed URL
- **WHEN** the picture URL uses `http`, or its host is `example.com`, `googleusercontent.com` or `googleusercontent.com.evil.test`
- **THEN** no request is sent and no picture is stored

#### Scenario: Size boundary
- **WHEN** the download answers 200 `image/jpeg` with exactly 1 MiB, and in another attempt with 1 MiB + 1 byte
- **THEN** the first picture is stored and the second is not

#### Scenario: Too large, wrong type, non-200, redirect or timeout
- **WHEN** the download returns more than 1 MiB, type `text/html` or `image/svg+xml`, status 204 or a 302 redirect, or does not finish within 10 seconds
- **THEN** no picture is stored and the attempt still ends connected

### Requirement: Google profile file
After writing the credential files and `connection.json`, a successful connect SHALL replace `<HOME>/.config/tony/google/profile.json` with `{name, picture}` (`name` or `null`, `picture` a `data:<type>;base64,` URL or `null`), atomically and owner-only; with neither it SHALL remove the stale file instead. It SHALL hold no token, email, subject id or remote URL. A write failure SHALL NOT fail the connection. Status and server start checks SHALL NOT depend on it.

#### Scenario: Profile written
- **WHEN** a connect succeeds with name `Ada Prueba` and a stored PNG
- **THEN** `profile.json` holds `"name": "Ada Prueba"` and a `picture` starting with `data:image/png;base64,`

#### Scenario: Reconnect without picture replaces the old one
- **WHEN** `profile.json` holds a picture and a new connect succeeds whose download fails
- **THEN** `profile.json` holds the new name and `"picture": null`

#### Scenario: No profile removes the stale file
- **WHEN** `profile.json` exists and a new connect succeeds without `id_token` and without picture
- **THEN** `profile.json` no longer exists and the attempt ends connected

#### Scenario: Write failure keeps the connection
- **WHEN** writing `profile.json` fails
- **THEN** the credential files and `connection.json` are kept and the attempt ends connected

#### Scenario: Status ignores the profile
- **WHEN** Tony is connected and `profile.json` is missing or malformed
- **THEN** status and the Google server start checks report the same result as with a valid profile
