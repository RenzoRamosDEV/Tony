# Spec Delta

## MODIFIED Requirements

### Requirement: Page event channel
Every core event SHALL be delivered to the page as its JSON text, in publication order, once the page has announced it is ready. On that announcement the window SHALL first replay the latest `voice_state`, `reply_mode` and `auth` events and the pending `needs_confirmation` if any. Events before the announcement SHALL NOT be queued otherwise.

#### Scenario: Event forwarded as JSON
- **WHEN** the page is ready and the core publishes `{"type": "token", "ts": "<ts>", "agent": "jarvis", "text": "Hola"}`
- **THEN** the page receives that object serialised as JSON, unchanged

#### Scenario: Late page catches up
- **WHEN** `voice_state` `loading`, `auth` `locked`/`start` and `reply_mode` `text` are published before the page announces it is ready
- **THEN** on the announcement the page receives those three events before any later event

#### Scenario: MCP status not replayed
- **WHEN** an `mcp_status` event for server `filesystem` was published before the page announces it is ready
- **THEN** on the announcement no `mcp_status` event is replayed

#### Scenario: Answered confirmation not replayed
- **WHEN** a `needs_confirmation` for task `t1` was followed by a `tool_call` for `t1` and then the page announces it is ready
- **THEN** no `needs_confirmation` is replayed

## REMOVED Requirements

### Requirement: MCP status probe at start
**Reason**: Its only consumer was the MCP panel, removed by `simple-chat-ui`; the probe now starts every MCP server at each launch for events nobody shows.
**Migration**: Check MCP servers with `tony mcp list` or `tony doctor`. Servers still connect when a task needs them, and `mcp_status` is still published then (see `mcp-connections`).
