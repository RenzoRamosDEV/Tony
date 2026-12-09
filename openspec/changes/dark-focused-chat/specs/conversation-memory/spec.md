# Spec Delta

## ADDED Requirements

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
