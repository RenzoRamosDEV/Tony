# Spec Delta

## ADDED Requirements

### Requirement: Conversation history event
After a successful `resume_conversation` the core SHALL publish `conversation_history` {id, messages}: `id` is the resumed id and `messages` its display history, oldest first, each `{role: "user", text}` or `{role: "assistant", agent, text}`. A resume that fails SHALL publish no `conversation_history`. No other command SHALL publish it.

#### Scenario: Resume publishes the history
- **WHEN** conversation `old` holds the user message `Hola` and the `jarvis` reply `Buenas`, and `{"type": "resume_conversation", "id": "old"}` is sent
- **THEN** the event `{"type": "conversation_history", "ts": "<ts>", "id": "old", "messages": [{"role": "user", "text": "Hola"}, {"role": "assistant", "agent": "jarvis", "text": "Buenas"}]}` is published

#### Scenario: Unknown id publishes no history
- **WHEN** `{"type": "resume_conversation", "id": "nope"}` is sent and no conversation `nope` exists
- **THEN** an `error` event naming `resume_conversation` is published and no `conversation_history` event is published

### Requirement: Assistant model event
The core SHALL publish `assistant_model` {name} once when it starts, where `name` is the model id the front agent's turns use, after resolving the agent's model alias with the configured models. It SHALL contain no field besides the envelope and `name`.

#### Scenario: Start publishes the front model
- **WHEN** the core starts with front agent `jarvis` declaring model alias `claude-haiku` and the models map `claude-haiku: claude-haiku-5-5`
- **THEN** the event `{"type": "assistant_model", "ts": "<ts>", "name": "claude-haiku-5-5"}` is published

#### Scenario: Failed start publishes no model
- **WHEN** the core fails to start because the configuration is invalid
- **THEN** no `assistant_model` event is published
