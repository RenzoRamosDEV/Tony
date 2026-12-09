# Spec Delta

## ADDED Requirements

### Requirement: Google account event
The core SHALL publish `google_account` {connected, name, picture}: `connected` is true when the local Google credentials are usable by the same offline check the Google MCP servers run before start (no network); `name` is the stored profile name or `null`; `picture` is a `data:image/...;base64,` URL of the stored photo or `null`. It SHALL be published once when the core starts and after every `connect_google` attempt that ends `connected`.

#### Scenario: Start without connection
- **WHEN** the core starts and no Tony-managed Google credential file exists
- **THEN** the event `{"type": "google_account", "ts": "<ts>", "connected": false, "name": null, "picture": null}` is published

#### Scenario: Start with stored profile
- **WHEN** the core starts, the credential files are usable and the profile holds name `Ada Prueba` and a PNG photo
- **THEN** a `google_account` event with `connected: true`, `name: "Ada Prueba"` and `picture` starting with `data:image/png;base64,` is published

#### Scenario: Connected without profile
- **WHEN** the files are usable but no profile file exists (connected before `openid` and `profile` were requested)
- **THEN** the event has `connected: true`, `name: null` and `picture: null`

#### Scenario: After a successful connect
- **WHEN** a `connect_google` attempt ends with a `google_auth` `connected` event
- **THEN** a `google_account` event reflecting the newly stored profile is published after that `google_auth` event

#### Scenario: Failed connect publishes no account event
- **WHEN** a `connect_google` attempt ends `failed`
- **THEN** no `google_account` event is published by that attempt

### Requirement: Google account event carries no secret
A `google_account` event SHALL contain only `connected`, `name` and `picture` besides the envelope; it MUST NOT contain the `id_token`, any token, the email address, the Google subject id or the picture's remote URL.

#### Scenario: No identity secrets
- **WHEN** a `google_account` event is published after a connect whose `id_token` holds `sub`, `email` and a `picture` URL
- **THEN** the event contains none of the `id_token`, `sub`, `email` or the remote picture URL

### Requirement: New conversation command
The core SHALL accept the UI command `new_conversation` {} with no other field. It SHALL start a fresh conversation for the next messages and then publish the refreshed `conversations` event. Extra fields SHALL be rejected with an `error` event naming `new_conversation`.

#### Scenario: Fresh conversation
- **WHEN** conversation A is current and `{"type": "new_conversation"}` is sent, then the user writes `Hola`
- **THEN** a `conversations` event is published after the command and `Hola` is stored under a new id different from A

#### Scenario: Extra fields rejected
- **WHEN** `{"type": "new_conversation", "id": "x"}` is sent
- **THEN** an `error` event naming `new_conversation` is published and the current conversation is unchanged
