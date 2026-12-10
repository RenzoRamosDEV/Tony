# Spec Delta

## ADDED Requirements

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
