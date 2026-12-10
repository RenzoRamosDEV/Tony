# Spec Delta

## ADDED Requirements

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
