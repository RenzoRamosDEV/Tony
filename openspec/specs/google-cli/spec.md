# google-cli Specification

## Purpose

Gives the user terminal commands to sign Tony in to Google once, check that connection and remove it, with clear output and exit codes and no secret ever printed.

## Requirements

### Requirement: Google connect command
`tony google connect` SHALL run one Google sign-in attempt, print that the browser is being opened and that it waits for the authorization, and on success print `Google conectado` followed by one line per service with missing scopes, if any, and exit 0. On failure it SHALL print `tony: google: <reason>` (plus the detail allowed for that reason) to stderr and exit 1.

#### Scenario: Connected with every scope
- **WHEN** the user runs `tony google connect` and the attempt succeeds with all five scopes granted
- **THEN** stdout contains `Google conectado`, no missing-scope line is printed and the exit code is 0

#### Scenario: Connected with missing scopes
- **WHEN** the attempt succeeds without the two Gmail scopes
- **THEN** stdout contains `Google conectado` and a line naming `gmail` and both missing Gmail scopes, and the exit code is 0

#### Scenario: Client not configured
- **WHEN** the user runs `tony google connect` without `GOOGLE_CLIENT_SECRET` defined
- **THEN** stderr contains `tony: google: not_configured`, names `GOOGLE_CLIENT_SECRET` and `config/.env`, no browser is opened and the exit code is 1

#### Scenario: Consent denied
- **WHEN** the user denies consent in the browser
- **THEN** stderr contains `tony: google: denied` and the exit code is 1

#### Scenario: Old files mentioned once
- **WHEN** the attempt succeeds and `~/.gmail-mcp/credentials.json` exists
- **THEN** stdout says that the old per-server Google files are no longer used and can be deleted, without deleting them

### Requirement: Google status command
`tony google status` SHALL print the connection status: connected or not, `connected_at`, each service with `ok` or its missing scopes, whether the refresh is valid, expired or unverified, a changed client and a stray Gmail client file. It SHALL exit 0 only when connected, the refresh is valid, the client matches and no scope is missing, and 1 otherwise.

#### Scenario: Healthy connection
- **WHEN** Tony is connected with all scopes, the client matches and the refresh succeeds
- **THEN** stdout shows `calendar ok`, `gmail ok` and `drive ok` and a valid refresh, and the exit code is 0

#### Scenario: Expired connection
- **WHEN** the refresh answers `invalid_grant`
- **THEN** stdout says the connection expired and to run `tony google connect`, and the exit code is 1

#### Scenario: Not connected
- **WHEN** no Tony-managed token file exists
- **THEN** stdout says Tony is not connected to Google and to run `tony google connect`, and the exit code is 1

#### Scenario: Missing scopes
- **WHEN** Tony is connected without `spreadsheets` and the refresh succeeds
- **THEN** stdout shows `drive` missing `https://www.googleapis.com/auth/spreadsheets` and the exit code is 1

### Requirement: Google disconnect command
`tony google disconnect [--revoke]` SHALL remove the Tony-written Google files, revoking the grant first with `--revoke`, print what was removed (and a revocation failure, if any, to stderr) and exit 0; it SHALL exit 0 and say Tony was not connected when there was nothing to remove. Each file it cannot delete SHALL be named on stderr as `tony: google: no se pudo borrar <path>` and the exit code SHALL be 1.

#### Scenario: Disconnect
- **WHEN** Tony is connected and the user runs `tony google disconnect`
- **THEN** stdout says the Google connection was removed, the files are gone and the exit code is 0

#### Scenario: Revoke failure still disconnects
- **WHEN** the user runs `tony google disconnect --revoke` and the revoke endpoint cannot be reached
- **THEN** stderr reports the revocation failure, the files are gone and the exit code is 0

#### Scenario: Undeletable file
- **WHEN** the user runs `tony google disconnect` and one Tony-written file cannot be deleted
- **THEN** the other files are gone, stderr names the remaining file and the exit code is 1

#### Scenario: Listener failure
- **WHEN** the user runs `tony google connect` and the loopback listener cannot bind
- **THEN** stderr is `tony: google: listener_unavailable`, no traceback is printed and the exit code is 1

#### Scenario: Nothing to remove
- **WHEN** the user runs `tony google disconnect` while not connected
- **THEN** stdout says Tony was not connected to Google and the exit code is 0

### Requirement: Google CLI output masked
Every line printed by `tony google` commands SHALL pass through the secret masker built from `config/.env`, and SHALL never contain tokens, the authorization code or the PKCE verifier.

#### Scenario: Client id masked
- **WHEN** a `tony google` command prints a message that would include the value of `GOOGLE_CLIENT_ID`
- **THEN** the printed line contains `***` instead of that value
