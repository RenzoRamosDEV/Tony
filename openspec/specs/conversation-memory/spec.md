# conversation-memory Specification

## Purpose
Defines Tony's local memory: the user preferences file injected into the front agent's prompt and the SQLite conversation history from which the recent messages are sent to the model.

## Requirements

### Requirement: Preferences injected into the front prompt
The content of `memory/preferences.md` SHALL be read at the start of every front-agent turn and appended to the front agent's system prompt under the heading `## Preferencias del usuario`, with secret values masked. A missing or empty file SHALL add nothing. Manual edits SHALL apply from the next turn without restarting.

#### Scenario: Preferences present
- **WHEN** `memory/preferences.md` contains `- Llámame por mi nombre: Renzo`
- **THEN** the front agent's system prompt ends with `## Preferencias del usuario` followed by that line

#### Scenario: Manual edit picked up
- **WHEN** the user edits `preferences.md` between two messages
- **THEN** the second turn's system prompt contains the edited content

#### Scenario: Missing file
- **WHEN** `memory/preferences.md` does not exist
- **THEN** the system prompt is the agent's `agent.md` body alone

### Requirement: Conversation history storage
Every user message and every completed front-agent reply SHALL be stored in `memory/conversations.sqlite` (created with its folder when missing) in a `messages` table with `conversation_id`, `role` (`user` or `assistant`), `agent`, `content` (secrets masked) and `ts` (UTC ISO 8601). A new conversation id SHALL be created each time `tony chat` or the desktop app starts. Worker results MUST NOT be stored as messages.

#### Scenario: Turn stored
- **WHEN** the user writes `Hola` and Jarvis answers `Buenas tardes, señor.`
- **THEN** two rows exist for the conversation: `user`/`jarvis`/`Hola` and `assistant`/`jarvis`/`Buenas tardes, señor.`

#### Scenario: Failed turn
- **WHEN** the model fails before completing a reply
- **THEN** the user message is stored and no assistant row is added

### Requirement: History sent to the model
Each front-agent turn SHALL include, oldest first, the last 20 stored messages of the current conversation that precede the current message. Messages of earlier conversations MUST NOT be included.

#### Scenario: Window of 20
- **WHEN** the current conversation already has 25 messages and the user writes a new one
- **THEN** the turn includes the 20 most recent earlier messages in chronological order and not the new message twice

#### Scenario: New conversation
- **WHEN** the app is restarted and the user writes the first message
- **THEN** the turn includes no history

### Requirement: List conversations
`HistoryStore.list_conversations(limit=20)` SHALL return conversations newest first (by last message), each entry with `id`, `title` (the first user message cut to 60 characters), `message_count` and `last_ts` (timestamp of the last message). Content SHALL be the masked stored text.

#### Scenario: Newest first with title
- **WHEN** conversation A has 2 messages starting with a 70-character user message and conversation B, written later, has 1 message
- **THEN** the result is `[B, A]`, A's title is the first 60 characters, A's `message_count` is 2

#### Scenario: Limit
- **WHEN** 25 conversations exist and `limit` is not given
- **THEN** 20 entries are returned

#### Scenario: Empty store
- **WHEN** no messages are stored
- **THEN** the result is an empty list

### Requirement: Search conversations
`HistoryStore.search_conversations(text, limit=20)` SHALL return, in the list entry shape and newest first, the conversations having at least one message whose masked content contains `text` as a case-insensitive substring, including non-ASCII letters.

#### Scenario: Case-insensitive match
- **WHEN** a conversation contains `Compra de CAFÉ` and the search text is `café`
- **THEN** that conversation is returned once, even if several of its messages match

#### Scenario: Masked content only
- **WHEN** a message contained a secret from `config/.env` that was masked on storage and the search text is that secret
- **THEN** no conversation is returned

#### Scenario: Empty search text
- **WHEN** the search text is empty
- **THEN** the result is an empty list

### Requirement: Delete conversation
`HistoryStore.delete_conversation(id)` SHALL remove all messages of that conversation and nothing else, and return whether any message was removed.

#### Scenario: Only that conversation
- **WHEN** conversations A and B exist and A is deleted
- **THEN** A has no messages, B is unchanged and the call returns true

#### Scenario: Unknown id
- **WHEN** the id has no messages
- **THEN** the call returns false and the store is unchanged

### Requirement: Resume a conversation
Resuming a conversation SHALL set the conversation id used for new messages to the resumed id. It MUST NOT replay messages by itself, change the history budget (last 20 messages, `history_max_chars`), or restore permissions, pending approvals, unlock state or tool execution. A turn already running SHALL keep the id it started with.

#### Scenario: Next turn continues the conversation
- **WHEN** conversation A with 3 messages is resumed and the user writes a new message
- **THEN** the turn's history is A's last messages (at most 20) and the new messages are stored under A

#### Scenario: Nothing else restored
- **WHEN** a conversation that once had an allow-always answer is resumed
- **THEN** no policy, session or confirmation state changes

### Requirement: Start a new conversation
Starting a new conversation SHALL set a newly created conversation id for the next messages, without deleting or changing any stored message. The new conversation SHALL appear in the conversation list only once it holds a message. A turn already running SHALL keep the id it started with, and the history sent to the model on the next turn SHALL include no message of earlier conversations.

#### Scenario: Next turn starts empty
- **WHEN** conversation A has 3 messages, a new conversation is started and the user writes `Hola`
- **THEN** the turn includes no earlier message, `Hola` is stored under a new id and A still has its 3 messages

#### Scenario: Empty conversation not listed
- **WHEN** a new conversation is started and no message is written
- **THEN** the conversation list does not contain the new id

#### Scenario: Running turn keeps its id
- **WHEN** a turn of conversation A is running and a new conversation is started
- **THEN** that turn's reply is stored under A

### Requirement: Conversation display history
The display history of a conversation SHALL be read from the stored messages without changing them: the last 200 stored messages of that conversation, oldest first, keeping role, agent and content, then dropping messages whose content is empty or only whitespace. Content SHALL be returned as stored (already masked).

#### Scenario: Oldest first
- **WHEN** conversation `a` stores `uno`, `dos`, `tres` in that order
- **THEN** its display history is `uno`, `dos`, `tres`

#### Scenario: Bound at 200
- **WHEN** conversation `a` stores 201 messages numbered 1 to 201
- **THEN** its display history holds 200 messages, from 2 to 201

#### Scenario: Exactly 200 kept
- **WHEN** conversation `a` stores exactly 200 messages
- **THEN** its display history holds all 200

#### Scenario: Blank messages skipped
- **WHEN** conversation `a` stores `Hola`, an assistant reply that is empty and an assistant reply of three spaces
- **THEN** its display history holds only `Hola`

#### Scenario: Other conversations excluded
- **WHEN** conversations `a` and `b` each store one message
- **THEN** the display history of `a` holds only the message of `a`
