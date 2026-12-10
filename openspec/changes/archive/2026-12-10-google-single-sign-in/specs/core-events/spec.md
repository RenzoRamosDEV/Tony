# Spec Delta

## ADDED Requirements

### Requirement: Google auth event
For a Google sign-in started from a user interface the core SHALL publish `google_auth` {state, reason, detail, missing_scopes}: `state` is `pending` when the browser was opened, then exactly one of `connected` or `failed`. `reason` and `detail` are `null` unless `failed`; `missing_scopes` maps a service to its missing scopes and is `{}` unless `connected` with a partial grant.

#### Scenario: Pending then connected
- **WHEN** a `connect_google` command succeeds with every scope granted
- **THEN** the events `{"type": "google_auth", "ts": "<ts>", "state": "pending", "reason": null, "detail": null, "missing_scopes": {}}` and then `{"type": "google_auth", "ts": "<ts>", "state": "connected", "reason": null, "detail": null, "missing_scopes": {}}` are published

#### Scenario: Connected with missing scopes
- **WHEN** the grant lacks `spreadsheets`
- **THEN** the final event has `state: "connected"` and `missing_scopes: {"drive": ["https://www.googleapis.com/auth/spreadsheets"]}`

#### Scenario: Not configured
- **WHEN** `connect_google` arrives and `GOOGLE_CLIENT_ID` is undefined
- **THEN** exactly one event `google_auth` with `state: "failed"`, `reason: "not_configured"` and `detail: "GOOGLE_CLIENT_ID"` is published and no `pending` event precedes it

#### Scenario: No secret in the event
- **WHEN** any `google_auth` event is published
- **THEN** it contains no token, authorization code, PKCE verifier or client secret
