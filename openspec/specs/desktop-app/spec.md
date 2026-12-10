# desktop-app Specification

## Purpose
Defines Tony's native desktop window: how it is launched, its Chat, Activity and Edith zones, the PIN dialog, and how the user interface exchanges events and commands with the core running in its own thread without ever being closed by a core failure.

## Requirements

### Requirement: Launch without subcommand
Running `tony` with no subcommand SHALL open the desktop window; any subcommand SHALL keep its terminal behaviour and `tony --help` SHALL still print the help.

#### Scenario: Bare command
- **WHEN** the user runs `uv run tony`
- **THEN** the desktop app starts and no help text is printed

#### Scenario: Subcommand unaffected
- **WHEN** the user runs `uv run tony audit`
- **THEN** the audit table is printed and no window opens

### Requirement: Chat bubbles per agent
Each agent message SHALL be a left-aligned bubble preceded by a rounded-square avatar (8px radius) in the accent colour `#2DD4BF`, with the agent name visually hidden but exposed to assistive technology; user messages SHALL be right-aligned bubbles without avatar. Agent replies SHALL grow token by token as `token` events arrive and be rendered from Markdown to HTML (CommonMark plus tables, raw HTML escaped), with paragraphs and lists keeping their spacing.

#### Scenario: Streaming bubble
- **WHEN** `token` events `Buenas` and ` **tardes**` arrive for `jarvis`
- **THEN** one left-aligned bubble with the accent avatar shows `Buenas <strong>tardes</strong>` and has the accessible name `Jarvis`, with no visible name label

#### Scenario: User bubble
- **WHEN** the user sends `Hola`
- **THEN** one right-aligned user bubble shows `Hola` and has no avatar

#### Scenario: Lists rendered
- **WHEN** a reply contains a paragraph followed by a bulleted list of two items
- **THEN** the bubble HTML contains a `<p>` element and a `<ul>` with two `<li>` elements

#### Scenario: Code block and table
- **WHEN** a reply contains a fenced code block and a pipe table
- **THEN** the bubble HTML contains a `<pre><code>` element and a `<table>` element

#### Scenario: Raw HTML escaped
- **WHEN** a reply contains `<script>alert(1)</script>`
- **THEN** the bubble HTML contains `&lt;script&gt;` and no `<script>` element

### Requirement: MCP status probe at start
At start the core SHALL connect each MCP server declared by the front and worker agents, publish one `mcp_status` event per server and close the connections, without blocking the window or conversation.

#### Scenario: Probe events
- **WHEN** the app starts with the bundled agents
- **THEN** one `mcp_status` event for server `filesystem` of agent `viernes` is published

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

### Requirement: Core failures never close the window
A failing MCP server, a model error or any exception raised while the core handles a command SHALL be published as an `error` event and shown in the Chat zone; the window and the core thread SHALL keep running.

#### Scenario: Exception in a handler
- **WHEN** handling a `send_message` command raises an unexpected exception
- **THEN** an `error` event is shown, the window stays open and the next message is answered

### Requirement: Cancel command
The `cancel` command SHALL stop the current front-agent turn, stop any speech being played and any listening session, and cancel any running delegated task with the reason `tarea cancelada por el usuario`, answering a pending confirmation as `deny`.

#### Scenario: Cancel during a task
- **WHEN** a delegated task is running and the user sends `cancel`
- **THEN** the task ends with outcome `cancelled` and its `errores` contains `tarea cancelada por el usuario`

#### Scenario: Cancel while listening
- **WHEN** the microphone is listening and the user sends `cancel`
- **THEN** the microphone is closed and `voice_state` `ready` is published

### Requirement: Close stops the core
Closing the window SHALL cancel any running turn and task, close all MCP connections and stop the core thread before the process exits.

#### Scenario: Close during a task
- **WHEN** the user closes the window while a task with a stdio MCP server is running
- **THEN** the server process has exited when the app exits

### Requirement: Chat follows the turn's write decision
On `turn_started` with `writes: false`, the chat SHALL NOT grow a bubble from that turn's `token` events and SHALL add the full reply as one bubble when the turn's `result` arrives. On `writes: true`, bubbles grow token by token as before.

#### Scenario: Speak-only turn
- **WHEN** `turn_started` with `writes: false`, two `token` events and the turn `result` with text `Buenas tardes, señor.` arrive for `jarvis`
- **THEN** no bubble exists before the `result`, and afterwards one Jarvis bubble shows `Buenas tardes, señor.`

### Requirement: Voice transcript in the chat
A `transcript` event SHALL add a user bubble with its text, labelled «Tú (voz)».

#### Scenario: Transcript bubble
- **WHEN** a `transcript` event with text `¿Qué hora es?` arrives
- **THEN** a user bubble labelled `Tú (voz)` with `¿Qué hora es?` is added

### Requirement: Embedded web front
The window's content SHALL be the built web front loaded from `tony/apps/desktop/web/dist/index.html` through a local file URL, rendered inside the native window. No HTTP or websocket server SHALL be started and no separate browser SHALL be opened.

#### Scenario: Built page loaded
- **WHEN** `tony/apps/desktop/web/dist/index.html` exists and the app starts
- **THEN** the window shows that page from a `file://` URL and no listening TCP port is opened by the app

### Requirement: Missing web build fallback
When `tony/apps/desktop/web/dist/index.html` does not exist, the window SHALL show a native message containing the command `npm --prefix tony/apps/desktop/web ci && npm --prefix tony/apps/desktop/web run build`, and the core, voice, tray, single instance, `tony --focus`, hotkey and notifications SHALL keep working.

#### Scenario: Missing build
- **WHEN** `tony/apps/desktop/web/dist/index.html` does not exist and the app starts
- **THEN** the window shows the build command, the core thread runs, `voice_state` events are still published and a second `tony` raises this window

### Requirement: Page sandbox
The page SHALL have every permission request denied (including microphone, camera, geolocation and notifications), SHALL NOT navigate away from its own `index.html`, SHALL NOT load remote resources, and SHALL open only `http` and `https` links in the system browser; links with any other scheme SHALL be ignored.

#### Scenario: Microphone requested by the page
- **WHEN** the page requests microphone access
- **THEN** the request is denied

#### Scenario: External link clicked
- **WHEN** the user clicks a link to `https://example.org/` in a reply
- **THEN** the system browser is asked to open it and the page stays on `index.html`

#### Scenario: Other navigation blocked
- **WHEN** the page tries to navigate to `file:///etc/passwd` or `javascript:alert(1)`
- **THEN** the navigation is blocked and nothing is opened externally

### Requirement: Page event channel
Every core event SHALL be delivered to the page as its JSON text, in publication order, once the page has announced it is ready. On that announcement the window SHALL first replay the latest `voice_state`, `reply_mode`, `auth`, `google_account` and `conversations` events, the latest `mcp_status` per agent and server, and the pending `needs_confirmation` if any. Events before the announcement SHALL NOT be queued otherwise.

#### Scenario: Event forwarded as JSON
- **WHEN** the page is ready and the core publishes `{"type": "token", "ts": "<ts>", "agent": "jarvis", "text": "Hola"}`
- **THEN** the page receives that object serialised as JSON, unchanged

#### Scenario: Late page catches up
- **WHEN** `voice_state` `loading`, `auth` `locked`/`start` and `mcp_status` for `filesystem` are published before the page announces it is ready
- **THEN** on the announcement the page receives those three events before any later event

#### Scenario: Late page receives the account
- **WHEN** two `google_account` events were published before the page announces it is ready
- **THEN** on the announcement the page receives only the latest `google_account` event

#### Scenario: Late page receives the conversations
- **WHEN** two `conversations` events were published before the page announces it is ready
- **THEN** on the announcement the page receives only the latest `conversations` event

#### Scenario: Answered confirmation not replayed
- **WHEN** a `needs_confirmation` for task `t1` was followed by a `tool_call` for `t1` and then the page announces it is ready
- **THEN** no `needs_confirmation` is replayed

### Requirement: Page command channel
The page SHALL send commands as JSON text through one channel, each decoded and validated with the core's command rules. Every valid command except `stop` SHALL be forwarded to the core queue, including `connect_google` and the conversation commands. Malformed JSON, an invalid command or `stop` SHALL NOT reach the core and SHALL produce an `error` event shown in the page that never echoes the submitted values.

#### Scenario: Valid command forwarded
- **WHEN** the page sends `{"type": "confirm", "task_id": "t1", "decision": "allow"}`
- **THEN** exactly that command reaches the core queue

#### Scenario: Connect Google forwarded
- **WHEN** the page sends `{"type": "connect_google"}`
- **THEN** exactly that command reaches the core queue

#### Scenario: Conversation commands forwarded
- **WHEN** the page sends `{"type": "new_conversation"}` and then `{"type": "resume_conversation", "id": "c1"}`
- **THEN** exactly those two commands reach the core queue in that order

#### Scenario: Stop refused
- **WHEN** the page sends `{"type": "stop"}`
- **THEN** nothing reaches the core queue, an `error` event naming `stop` is shown and the core keeps running

#### Scenario: Invalid unlock does not echo the PIN
- **WHEN** the page sends `{"type": "unlock", "pin": "1234", "extra": true}`
- **THEN** an `error` event naming `unlock` is shown, it does not contain `1234` and nothing reaches the core queue

#### Scenario: Malformed JSON
- **WHEN** the page sends `{"type":`
- **THEN** an `error` event is shown and nothing reaches the core queue

### Requirement: Confirmation card
A `needs_confirmation` event SHALL show a card with the question and the buttons «Permitir», «Denegar» and, only when the event has `allow_always: true`, «Permitir siempre», with keyboard focus on «Denegar». They SHALL send a `confirm` command with decision `allow`, `deny` or `always` for that task and hide the card. The card SHALL be hidden when the task ends or a `tool_call` for that task arrives.

#### Scenario: User allows
- **WHEN** the card for task `t1` is shown and the user clicks «Permitir»
- **THEN** the command `{"type": "confirm", "task_id": "t1", "decision": "allow"}` is sent and the card disappears

#### Scenario: Allow-always hidden for a tool with a deny rule
- **WHEN** a `needs_confirmation` event for `shell.run` with `allow_always: false` arrives
- **THEN** the card shows «Permitir» and «Denegar» and no «Permitir siempre» button

#### Scenario: Allow-always shown for a tool without a deny rule
- **WHEN** a `needs_confirmation` event for `filesystem.delete_file` with `allow_always: true` arrives
- **THEN** the «Permitir siempre» button is visible and enabled

#### Scenario: Default focus
- **WHEN** the card appears
- **THEN** «Denegar» has keyboard focus

### Requirement: PIN overlay
On an `auth` event that asks for the PIN (`start`, `idle`, `wrong_pin`, `backoff`) the page SHALL show an overlay with a hidden PIN field, a submit and a cancel button. During a back-off it SHALL disable input and count down `retry_in_s`. With reason `no_lock_file` it SHALL show only an explanation containing `tony pin set`. While locked the page SHALL offer an unlock control that reopens it.

#### Scenario: Back-off countdown
- **WHEN** an `auth` event with `reason: "wrong_pin"` and `retry_in_s: 10` arrives
- **THEN** the PIN field is disabled and shows the remaining seconds until it is enabled again

#### Scenario: Cancel
- **WHEN** the user cancels the overlay
- **THEN** the command `{"type": "unlock", "pin": null}` is sent

#### Scenario: Unlock control while locked
- **WHEN** an `auth` event with `state: "locked"` and `reason: "cancelled"` arrives and the user activates the unlock control
- **THEN** the overlay is shown again with the PIN field enabled

### Requirement: PIN never retained by the page
The PIN SHALL be sent once in an `unlock` command; the field SHALL be cleared immediately after sending, and the PIN SHALL NOT be kept in page state, browser storage or logs, nor ever sent back to the page.

#### Scenario: Field cleared after submit
- **WHEN** the user types `1234` and submits
- **THEN** exactly one `{"type": "unlock", "pin": "1234"}` is sent, the field is empty and no page state or storage contains `1234`

### Requirement: Web front build
The front SHALL build with `npm --prefix tony/apps/desktop/web ci && npm --prefix tony/apps/desktop/web run build` into `tony/apps/desktop/web/dist/`. `dist/` and `node_modules/` SHALL be gitignored, the built `dist/` SHALL be included in the installed package, and the README SHALL document the build. The default Python and frontend test runs SHALL NOT need a GPU or network.

#### Scenario: Ignored build output
- **WHEN** `.gitignore` is read
- **THEN** it ignores `tony/apps/desktop/web/dist/` and `node_modules/`

#### Scenario: README build section
- **WHEN** the README is read
- **THEN** it contains `npm --prefix tony/apps/desktop/web ci` and `npm --prefix tony/apps/desktop/web run build`

### Requirement: Text and voice input
The composer SHALL have a multi-line text input that grows with its content up to a maximum height, sends the message on Enter, inserts a new line on Shift+Enter, and a circular accent send button. The microphone button SHALL be driven by `voice_state`: disabled with a tooltip stating the reason while `loading` or `unavailable`, enabled while `ready` (click sends `listen`), and showing «Escuchando…» while `listening` (click sends `stop_listening`).

#### Scenario: Typed message sent
- **WHEN** the user types `Hola` and presses Enter
- **THEN** a `send_message` command with text `Hola` is sent and a user message `Hola` is shown

#### Scenario: New line with Shift+Enter
- **WHEN** the user types `uno`, presses Shift+Enter, types `dos` and presses Enter
- **THEN** one `send_message` command with text `uno\ndos` is sent

#### Scenario: Empty message not sent
- **WHEN** the input holds only spaces and the user presses Enter or the send button
- **THEN** no command is sent

#### Scenario: Microphone placeholder
- **WHEN** the window opens and `voice_state` is `loading`
- **THEN** the microphone button is visible and disabled with a tooltip saying the voice models are loading

#### Scenario: Microphone unavailable
- **WHEN** a `voice_state` event `unavailable` with reason `voice extra not installed` arrives
- **THEN** the microphone button is disabled and its tooltip contains `voice extra not installed`

#### Scenario: Start and stop listening
- **WHEN** `voice_state` is `ready` and the user clicks the microphone, then `voice_state` `listening` arrives and the user clicks again
- **THEN** the commands `{"type": "listen"}` and `{"type": "stop_listening"}` are sent in that order

### Requirement: Speech toggle
The Chat zone SHALL have one toggle labelled «Tony me habla». It SHALL be on exactly when the current reply mode (updated by `reply_mode` events) is `both` or `voice`, and off when it is `text` or `auto`. Switching it on SHALL send `set_mode` with mode `both`; switching it off SHALL send `set_mode` with mode `text`. Written replies SHALL always be shown in the chat whatever the toggle state.

#### Scenario: Toggle switched off
- **WHEN** the current reply mode is `both` and the user switches «Tony me habla» off
- **THEN** a `set_mode` command with mode `text` is sent

#### Scenario: Toggle switched on
- **WHEN** the current reply mode is `text` and the user switches «Tony me habla» on
- **THEN** a `set_mode` command with mode `both` is sent

#### Scenario: Toggle switched on from auto
- **WHEN** the current reply mode is `auto` and the user switches «Tony me habla» on
- **THEN** a `set_mode` command with mode `both` is sent

#### Scenario: Toggle reflects the reply mode
- **WHEN** `reply_mode` events with modes `text`, `voice`, `auto` and `both` arrive in turn
- **THEN** the toggle is off after `text` and `auto` and on after `voice` and `both`, and no command is sent

#### Scenario: Speak-only turn still written
- **WHEN** the toggle is on, `turn_started` with `writes: false` and the turn `result` with text `Buenas tardes, señor.` arrive for `jarvis`
- **THEN** one Jarvis message shows `Buenas tardes, señor.` in the chat

### Requirement: Page ignores events it does not show
The page SHALL accept every core event of the page event channel without error, including events it no longer displays (`mcp_status`, `audio_devices`, `voice_level`, `task_started`, `token_alert`) and event types it does not know; such events SHALL NOT change the chat, the toggle, the microphone button, the confirmation card or the PIN overlay.

#### Scenario: Unused events ignored
- **WHEN** `mcp_status`, `audio_devices`, `voice_level`, `task_started` and `token_alert` events arrive
- **THEN** no error is shown, no chat message is added and the rest of the page is unchanged

#### Scenario: Unknown event ignored
- **WHEN** an event with type `future_event` arrives
- **THEN** no error is shown and the page keeps handling later events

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
The account footer SHALL show «Conectar con Google» while the latest `google_account` is not connected (or none arrived), «Reconectar» while connected without `name`, and no connect button while connected with `name`. Activating either SHALL send exactly `{"type": "connect_google"}`; while the latest `google_auth` state is `pending` it SHALL be disabled and read «Conectando con Google…». The title bar SHALL NOT show this control.

#### Scenario: Control sends the command
- **WHEN** the account is not connected and the user activates «Conectar con Google»
- **THEN** exactly one `{"type": "connect_google"}` command is sent

#### Scenario: Hidden when connected with a name
- **WHEN** a `google_account` event with `connected: true` and `name: "Ada Prueba"` arrives
- **THEN** the footer shows «Conectado con Google» and no connect or reconnect button

#### Scenario: Reconnect when connected without a name
- **WHEN** a `google_account` event with `connected: true` and `name: null` arrives and the user activates «Reconectar»
- **THEN** no «Conectar con Google» button is shown and exactly one `{"type": "connect_google"}` command is sent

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

### Requirement: Two-column layout
The page SHALL show, with one dark theme, the window title bar with its controls and resize edges, a fixed-width sidebar of about 280px and a chat area holding the chat header, the message column and the composer. The confirmation card and the PIN overlay SHALL appear over the chat when their events require them. The page SHALL load no remote fonts or scripts.

#### Scenario: Layout present
- **WHEN** the page is rendered and its stylesheet is read
- **THEN** the sidebar precedes the chat area, the stylesheet sets the sidebar width to about 280px, and the composer is the last element of the chat area

#### Scenario: Removed elements absent
- **WHEN** the page is rendered
- **THEN** it shows no orb stage, no Activity, MCP or Edith panel, no reply-mode selector and no theme control

#### Scenario: Local resources only
- **WHEN** the built page's stylesheet and scripts are read
- **THEN** they reference no remote URL, font service or remote import

### Requirement: Narrow window stacking
When the window is 720px wide or narrower the sidebar SHALL stack above the chat area at full width, keeping every control reachable; above 720px the two columns SHALL be side by side. This SHALL be implemented with a CSS media query and verified by reading the stylesheet plus a manual check of the running app.

#### Scenario: Stacking media query
- **WHEN** the built stylesheet is read
- **THEN** it has a `max-width: 720px` media query that stacks the sidebar above the chat area at full width, and no other rule stacks them

#### Scenario: Manual width check
- **WHEN** the running app is resized to 720px and then 721px wide
- **THEN** the sidebar is stacked at 720px and beside the chat at 721px

### Requirement: New conversation button
The sidebar SHALL start with a «Nueva conversación» button with a plus icon, accent border and transparent background. Activating it SHALL send exactly `{"type": "new_conversation"}`, clear the chat messages, leave no conversation marked active and move focus to the composer.

#### Scenario: Start a new conversation
- **WHEN** the chat shows messages and the user activates «Nueva conversación»
- **THEN** exactly one `{"type": "new_conversation"}` command is sent, the chat is empty and the composer has focus

### Requirement: Conversation list
The page SHALL send `{"type": "list_conversations"}` when it is ready and after each turn `result`, and SHALL show the latest `conversations` items, newest first, by title, grouped by `last_ts` in local time under «Hoy», «Ayer», «Últimos 7 días» (2 to 7 calendar days ago, exactly 7 included) and «Anteriores» (more than 7); empty groups SHALL be hidden. An empty list SHALL show a short empty-state text.

#### Scenario: Grouped by date
- **WHEN** today is 2026-12-09 and items have `last_ts` on 2026-12-09, 2026-12-08, 2026-12-04 and 2026-11-20
- **THEN** each item is shown under «Hoy», «Ayer», «Últimos 7 días» and «Anteriores» respectively

#### Scenario: Seven-day boundary
- **WHEN** today is 2026-12-09 and items have `last_ts` on 2026-12-02 and 2026-12-01
- **THEN** the first is under «Últimos 7 días» and the second under «Anteriores»

#### Scenario: List requested
- **WHEN** the page announces it is ready, and later a turn `result` arrives
- **THEN** a `{"type": "list_conversations"}` command is sent each time

#### Scenario: Empty history
- **WHEN** a `conversations` event with no items arrives
- **THEN** no group header is shown and an empty-state text is shown

### Requirement: Conversation search
The sidebar SHALL have a labelled search input that filters the shown conversations, without sending any command, to those whose title contains the typed text as a case-insensitive and accent-insensitive substring. The search text SHALL be local to the sidebar and not part of the global page state. Groups left empty SHALL be hidden; clearing the input SHALL show the full list.

#### Scenario: Filter by title
- **WHEN** the list holds `Compra de café` and `Reunión lunes` and the user types `CAFE`
- **THEN** only `Compra de café` is shown and no command is sent

#### Scenario: No match
- **WHEN** the typed text matches no title
- **THEN** no item is shown and a no-results text is shown

### Requirement: Resume from the list
Activating a conversation item SHALL send exactly `{"type": "resume_conversation", "id": <id>}`, mark that item active (different background and left accent border), clear the chat and add one system notice saying the conversation was resumed. After a message is sent in a fresh conversation, the first item of the next `conversations` event SHALL be marked active.

#### Scenario: Resume
- **WHEN** the user activates the item with id `c1`
- **THEN** exactly `{"type": "resume_conversation", "id": "c1"}` is sent, `c1` is marked active and the chat shows only the resumed notice

#### Scenario: Fresh conversation becomes active
- **WHEN** after «Nueva conversación» the user sends `Hola` and a `conversations` event arrives with `c9` first
- **THEN** `c9` is marked active

#### Scenario: Resume rejected
- **WHEN** the core answers a resume with an `error` event naming `resume_conversation`
- **THEN** the error is shown and the previously active item stays active

### Requirement: Account footer
The sidebar bottom SHALL show, from the latest `google_account`, a 36px round photo, the name and «Conectado con Google» or «Sin conectar». Without `picture` it SHALL show the initials of `name` (first letter of its first two words), and without `name` the text «Tu cuenta» with a generic placeholder. Before any `google_account` it SHALL show «Tu cuenta» and «Sin conectar». The connect or reconnect button follows "Connect Google control".

#### Scenario: Connected with profile
- **WHEN** a `google_account` event with `connected: true`, `name: "Ada Prueba"` and a `picture` data URL arrives
- **THEN** the footer shows that image in a 36px circle, `Ada Prueba` and «Conectado con Google»

#### Scenario: Initials placeholder
- **WHEN** the event has `name: "Ada Prueba"` and `picture: null`
- **THEN** the footer shows the initials `AP` in the circle

#### Scenario: No profile yet
- **WHEN** no `google_account` event has arrived
- **THEN** the footer shows «Tu cuenta», «Sin conectar» and the «Conectar con Google» button

#### Scenario: Name rendered as text
- **WHEN** the name is `<b>x</b>`
- **THEN** the footer shows the literal text `<b>x</b>` and adds no `<b>` element

### Requirement: Settings placeholder
The account footer SHALL show a gear button with accessible name «Ajustes», disabled, whose tooltip reads «Próximamente»; activating it SHALL send no command.

#### Scenario: Disabled settings
- **WHEN** the user tries to activate the gear button
- **THEN** no command is sent and its tooltip reads «Próximamente»

### Requirement: Chat header
The chat area SHALL start with a header showing the Tony logo, the text «Tony» and, at the right, the user photo or initials placeholder in a 32px circle from the same source as the account footer. A model pill SHALL be shown only when a core event provides a model name; no current event does, so it is hidden.

#### Scenario: Header content
- **WHEN** the page is rendered after a `google_account` event with a `picture`
- **THEN** the header shows the logo, «Tony» and that image in a 32px circle, and no model pill

### Requirement: Message column
Chat messages SHALL be laid out in a column centred in the chat area with a maximum width of 720px. User bubbles SHALL use background `#1C3B37` and agent bubbles background `#141416` with a `#232327` border. Bubble corners SHALL have a 10–16px radius except one 3px corner: bottom-right for user bubbles, bottom-left for agent bubbles.

#### Scenario: Wide window
- **WHEN** the chat area is 1100px wide
- **THEN** the message column is 720px wide and horizontally centred

#### Scenario: Bubble shapes
- **WHEN** one user and one agent message are shown
- **THEN** the user bubble has a 3px bottom-right corner, the agent bubble a 3px bottom-left corner, and every other corner a 10–16px radius

### Requirement: Composer placeholders and disclaimer
The composer SHALL show an attach button that is disabled with accessible name «Adjuntar archivo» and tooltip «Próximamente», keep the microphone button and the «Tony me habla» toggle, and show below it the text «La IA puede cometer errores. Verifica la información importante.»

#### Scenario: Attach disabled
- **WHEN** the user tries to activate the attach button
- **THEN** no command is sent, no file dialog opens and its tooltip reads «Próximamente»

#### Scenario: Disclaimer shown
- **WHEN** the page is rendered
- **THEN** the disclaimer text is visible below the composer

### Requirement: Focused dark palette
The page SHALL use background `#0B0B0D`, surfaces `#141416` and `#19191C`, borders `#232327` and `#27272A`, text `#E5E7EB`, muted text `#8B8B93`, `#6B6B72` only for decorative or disabled elements, accent `#2DD4BF`, the font stack Inter then system-ui, and corner radii between 10px and 16px except the 3px bubble corner and the 8px agent avatar. Every meaningful text and its background SHALL have a contrast ratio of at least 4.5:1.

#### Scenario: Palette tokens
- **WHEN** the built stylesheet is read
- **THEN** it defines the listed colours and the font stack Inter, system-ui without a remote font import

#### Scenario: Meaningful text contrast
- **WHEN** each meaningful text colour is checked against the surface it is drawn on
- **THEN** every pair has a contrast ratio of at least 4.5:1, so `#6B6B72` is used only for decorative or disabled elements and `#8B8B93` is not drawn on `#1C3B37`

### Requirement: Accessible controls
Every control SHALL be a native button, input, textarea or label-associated element; every icon-only button SHALL have an `aria-label`; every focusable control SHALL show a visible focus indicator when focused from the keyboard.

#### Scenario: Icon buttons labelled
- **WHEN** the page is rendered
- **THEN** the send, microphone, attach, settings and new-conversation buttons each have a non-empty accessible name

#### Scenario: Keyboard focus visible
- **WHEN** the user moves focus with Tab through the sidebar and the composer
- **THEN** each focused control shows a visible focus outline

### Requirement: No real user data in fixtures
Tests, fixtures and placeholders SHALL use invented names and generated images only; no real user name, email or photo SHALL be committed.

#### Scenario: Fixture names
- **WHEN** the web front fixtures and tests are read
- **THEN** every profile name is invented (for example `Ada Prueba`) and every picture is generated test data

### Requirement: Resumed conversation shows its history
On a `conversation_history` event whose `id` is the conversation the page is resuming, the chat SHALL be replaced by one bubble per message, in order: user messages as user bubbles, assistant messages as agent bubbles of their `agent`, rendered like live replies, followed by the «Conversación reanudada» notice. An event for any other id SHALL be ignored.

#### Scenario: History replaces the chat
- **WHEN** the user resumes `old` and `conversation_history` for `old` arrives with user `Hola` and `jarvis` reply `Buenas`
- **THEN** the chat shows a user bubble `Hola`, a Jarvis bubble `Buenas` and then the notice «Conversación reanudada», and nothing else

#### Scenario: Empty history
- **WHEN** `conversation_history` for the resumed id arrives with no messages
- **THEN** the chat shows only the notice «Conversación reanudada»

#### Scenario: Stale history ignored
- **WHEN** the user resumes `b` and a `conversation_history` for `a` arrives
- **THEN** the chat is unchanged

### Requirement: Model pill
The chat header SHALL show a pill with the latest `assistant_model` name as a short label: `claude-<family>-<major>-<minor>` (optional `-YYYYMMDD` suffix) becomes «<Family> <major>.<minor>», `claude-<family>-<major>` becomes «<Family> <major>», any other id is shown unchanged. The pill SHALL have the accessible name «Modelo: <label>» and SHALL be absent while no model name is known.

#### Scenario: Short label
- **WHEN** `assistant_model` with name `claude-opus-5-5` arrives
- **THEN** the header shows a pill «Opus 5.5» with accessible name «Modelo: Opus 5.5»

#### Scenario: Unrecognised id
- **WHEN** `assistant_model` with name `gpt-local` arrives
- **THEN** the pill shows `gpt-local`

#### Scenario: Unknown model
- **WHEN** no `assistant_model` event has arrived
- **THEN** the header has no model pill

### Requirement: Late page receives the assistant model
When the page announces it is ready, the window SHALL replay the latest `assistant_model` event together with the other latest-only events. `conversation_history` SHALL NOT be replayed, because it answers a resume the page itself requested.

#### Scenario: Model replayed
- **WHEN** an `assistant_model` event was published before the page announces it is ready
- **THEN** on the announcement the page receives that `assistant_model` event

#### Scenario: History not replayed
- **WHEN** a `conversation_history` event was published before the page announces it is ready
- **THEN** on the announcement no `conversation_history` event is replayed
