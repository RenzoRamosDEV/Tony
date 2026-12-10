# Spec Delta

## MODIFIED Requirements

### Requirement: Core thread and command queue
The UI SHALL run in the Qt main thread and the core in a separate thread with its own asyncio loop. Core events SHALL reach the UI only as Qt signals, and the UI SHALL send only JSON commands through a queue: `send_message` {text, origin}, `confirm` {task_id, decision}, `cancel` {}, `set_mode` {mode}, `unlock` {pin}, `listen` {}, `stop_listening` {}, `connect_google` {}. `origin` SHALL be `text` (default) or `voice`. The UI and the page MUST NOT call the core directly.

#### Scenario: Message round trip
- **WHEN** the UI sends `{"type": "send_message", "text": "Hola"}`
- **THEN** the core handles it in its own thread with origin `text` and the resulting events are delivered to the UI in the main thread

#### Scenario: Invalid command
- **WHEN** the queue receives `{"type": "fly"}`
- **THEN** an `error` event naming the command type is published and the core keeps processing commands

#### Scenario: Invalid origin
- **WHEN** the queue receives `{"type": "send_message", "text": "Hola", "origin": "telepathy"}`
- **THEN** an `error` event naming `send_message` and `origin` is published and no turn starts

#### Scenario: Listen without voice
- **WHEN** voice is `unavailable` and the core receives `{"type": "listen"}`
- **THEN** an `error` event with source `listen` naming the unavailability reason is published

#### Scenario: Connect Google accepted
- **WHEN** the queue receives `{"type": "connect_google"}`
- **THEN** the core starts a Google sign-in attempt and keeps processing other commands while it waits for the browser

#### Scenario: Connect Google with extra fields
- **WHEN** the queue receives `{"type": "connect_google", "scopes": "all"}`
- **THEN** an `error` event naming `connect_google` is published and no attempt starts

### Requirement: Page command channel
The page SHALL send commands as JSON text through one channel. Each SHALL be decoded and validated with the core's command rules; `send_message`, `confirm`, `cancel`, `set_mode`, `unlock`, `listen`, `stop_listening` and `connect_google` SHALL be forwarded to the core queue. Malformed JSON, an invalid command or `stop` SHALL NOT reach the core and SHALL produce an `error` event shown in the page that never echoes the submitted values.

#### Scenario: Valid command forwarded
- **WHEN** the page sends `{"type": "confirm", "task_id": "t1", "decision": "allow"}`
- **THEN** exactly that command reaches the core queue

#### Scenario: Connect Google forwarded
- **WHEN** the page sends `{"type": "connect_google"}`
- **THEN** exactly that command reaches the core queue

#### Scenario: Stop refused
- **WHEN** the page sends `{"type": "stop"}`
- **THEN** nothing reaches the core queue, an `error` event naming `stop` is shown and the core keeps running

#### Scenario: Invalid unlock does not echo the PIN
- **WHEN** the page sends `{"type": "unlock", "pin": "1234", "extra": true}`
- **THEN** an `error` event naming `unlock` is shown, it does not contain `1234` and nothing reaches the core queue

#### Scenario: Malformed JSON
- **WHEN** the page sends `{"type":`
- **THEN** an `error` event is shown and nothing reaches the core queue

## ADDED Requirements

### Requirement: Core Google sign-in guards
The core SHALL refuse `connect_google` with a `failed` `google_auth` event of reason `locked` while the Edith session is locked, and of reason `in_progress` while another attempt is pending. It SHALL write the credential files only while no turn is running, waiting for a running turn to end first.

#### Scenario: Locked session
- **WHEN** the Edith session is locked and the core receives `connect_google`
- **THEN** a `google_auth` event with `state: "failed"` and `reason: "locked"` is published and no browser is opened

#### Scenario: Session idle past the lock limit
- **WHEN** the session was unlocked but no user action happened for `lock_after_min` minutes and the core receives `connect_google`
- **THEN** an `auth` event with `state: "locked"` and `reason: "idle"` is published, then a `google_auth` `failed` event with `reason: "locked"`, and no browser is opened

#### Scenario: Second attempt while pending
- **WHEN** an attempt is pending and the core receives another `connect_google`
- **THEN** a `google_auth` event with `state: "failed"` and `reason: "in_progress"` is published and the pending attempt continues

#### Scenario: Write waits for the running turn
- **WHEN** the code exchange succeeds while a turn is running
- **THEN** no credential file is changed until that turn ends, after which the files are written and the `connected` event is published

### Requirement: Next task uses the new Google credentials
MCP servers are started for each task, so after a `connected` result the next task SHALL start the Google servers with the newly written files; the core SHALL NOT keep Google server processes running between tasks.

#### Scenario: Reconnect picks up new token
- **WHEN** a `connect_google` attempt ends `connected` and the user then asks for something that makes Viernes call `gmail` tools
- **THEN** the `gmail` server of that task is started after the files were written and reads the new credentials

### Requirement: Connect Google control
The page SHALL show a small «Conectar con Google» control in the title bar, consistent with the minimal chat style. Activating it SHALL send exactly `{"type": "connect_google"}`; while the latest `google_auth` state is `pending` the control SHALL be disabled and read «Conectando con Google…».

#### Scenario: Control sends the command
- **WHEN** the user activates «Conectar con Google»
- **THEN** exactly one `{"type": "connect_google"}` command is sent

#### Scenario: Disabled while pending
- **WHEN** a `google_auth` event with `state: "pending"` arrives
- **THEN** the control is disabled and its accessible name is «Conectando con Google…» until a `connected` or `failed` event other than `failed`/`in_progress` arrives

#### Scenario: Rejected second attempt keeps the pending state
- **WHEN** after `pending`, a `failed` event with reason `in_progress` arrives, and later the first attempt's `connected` event
- **THEN** the control stays disabled until the `connected` event, and the `in_progress` rejection adds no notice

### Requirement: Google sign-in result notice
On a final `google_auth` event the page SHALL add one system notice to the chat, distinct from agent bubbles: «Google conectado» when connected, followed by the services with missing scopes if any; for `failed`, a Spanish message for the reason, and for `not_configured` one naming the missing variables and `config/.env`.

#### Scenario: Connected notice
- **WHEN** a `google_auth` event with `state: "connected"` and empty `missing_scopes` arrives
- **THEN** the chat shows one notice «Google conectado» and no agent message is added

#### Scenario: Partial notice
- **WHEN** the connected event has `missing_scopes: {"gmail": ["https://www.googleapis.com/auth/gmail.modify", "https://www.googleapis.com/auth/gmail.settings.basic"]}`
- **THEN** the notice says Google is connected and that Gmail lacks permissions, and suggests reconnecting granting them

#### Scenario: Not configured notice
- **WHEN** a `google_auth` event with `state: "failed"`, `reason: "not_configured"` and `detail: "GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET"` arrives
- **THEN** the notice names `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `config/.env`

#### Scenario: Pending adds no notice
- **WHEN** a `google_auth` event with `state: "pending"` arrives
- **THEN** no chat notice is added
