# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Text and voice input
The Chat zone SHALL have a text input that sends the message on Enter and a microphone button driven by `voice_state`: disabled with a tooltip stating the reason while `loading` or `unavailable`, enabled while `ready` (click sends `listen`), and showing «Escuchando…» while `listening` (click sends `stop_listening`).

#### Scenario: Typed message sent
- **WHEN** the user types `Hola` and presses Enter
- **THEN** a `send_message` command with text `Hola` is sent and a user message `Hola` is shown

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

### Requirement: Minimal chat layout
The page SHALL show, in one single-column layout with one visual theme, the window title bar with its controls and resize edges, the chat message list, the text input with its send button, the microphone button and the «Tony me habla» toggle. The confirmation card and the PIN overlay SHALL appear over the chat when their events require them. The page SHALL load no remote fonts or scripts.

#### Scenario: Layout present
- **WHEN** the page is rendered
- **THEN** it shows the title bar, the chat message list, the text input with «Enviar», the microphone button and the «Tony me habla» toggle

#### Scenario: Removed elements absent
- **WHEN** the page is rendered
- **THEN** it shows no orb stage, no Activity, MCP or Edith panel, no reply-mode selector and no «Ajustes» or theme control

#### Scenario: Local resources only
- **WHEN** the built page's stylesheet and scripts are read
- **THEN** they reference no remote URL, font service or remote import

### Requirement: Page ignores events it does not show
The page SHALL accept every core event of the page event channel without error, including events it no longer displays (`mcp_status`, `audio_devices`, `voice_level`, `task_started`, `token_alert`) and event types it does not know; such events SHALL NOT change the chat, the toggle, the microphone button, the confirmation card or the PIN overlay.

#### Scenario: Unused events ignored
- **WHEN** `mcp_status`, `audio_devices`, `voice_level`, `task_started` and `token_alert` events arrive
- **THEN** no error is shown, no chat message is added and the rest of the page is unchanged

#### Scenario: Unknown event ignored
- **WHEN** an event with type `future_event` arrives
- **THEN** no error is shown and the page keeps handling later events

## REMOVED Requirements

### Requirement: Chat input controls
**Reason**: The four-option reply-mode selector is replaced by the «Tony me habla» toggle.
**Migration**: Text input and microphone behaviour move unchanged to "Text and voice input"; reply-mode control moves to "Speech toggle" (on sends `both`, off sends `text`). Modes `auto` and `voice` remain reachable through `set_reply_mode` phrases, the `/v` and `/t` prefixes and `config/tony.yaml`.

### Requirement: Web front layout
**Reason**: The orb, the collapsible Activity and Edith panels and the reply-mode selector are removed from the page.
**Migration**: Replaced by "Minimal chat layout".

### Requirement: Activity zone
**Reason**: The page is reduced to a minimal chat; the Activity and MCP side panels are removed from the UI.
**Migration**: Task progress and tool calls remain in `logs/tasks/<task_id>.jsonl` and `tony audit`; MCP server state remains available through `tony mcp list` and `tony doctor`. The core still publishes `task_started`, `tool_call` and `mcp_status` events and the MCP status probe is unchanged.

### Requirement: Edith audit view
**Reason**: The page is reduced to a minimal chat and shows no Edith panel.
**Migration**: Use `tony audit` in a terminal. The window's `auditToday` channel slot stays available and unchanged; the page simply no longer reads it.

### Requirement: Orb state
**Reason**: The orb is removed from the page.
**Migration**: None needed; the microphone button still shows «Escuchando…» while listening and the confirmation card still signals a pending approval. The core events that drove the orb are unchanged.

### Requirement: Orb amplitude
**Reason**: The orb is removed from the page.
**Migration**: None needed; `voice_level` events are still published by the core and ignored by the page.

### Requirement: Orb fallback
**Reason**: The orb, and with it the page's WebGL dependency, is removed.
**Migration**: None needed; the page needs no WebGL to work.
