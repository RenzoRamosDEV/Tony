# Proposal

## Why

Resuming a past conversation from the sidebar shows only a «Conversación reanudada» notice: the earlier turns are stored by the core but no event carries them, so the user resumes blind. The chat header also reserves a model pill that stays hidden because the core never says which model answers.

## What Changes

- New core event `conversation_history` {id, messages} published right after a successful `resume_conversation`, built from the stored conversation messages: oldest first, at most the last 200 stored messages, blank messages skipped. A failed resume publishes none.
- New core event `assistant_model` {name} published once at core start with the model id the front agent uses; replayed to a late page.
- The desktop page replaces the chat with the resumed conversation's messages (user and assistant bubbles) followed by the «Conversación reanudada» notice.
- The chat header shows a model pill with a short label (`claude-opus-5-5` → «Opus 5.5», otherwise the raw id), hidden while the model is unknown.

Out of scope: model switching, paging through more than 200 messages, replaying history to a reloaded page, tool calls or task activity in the replayed history.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `core-events`: new `conversation_history` and `assistant_model` events.
- `conversation-memory`: reading a conversation's messages for display (bound and filtering).
- `desktop-app`: resumed conversation shows its history; model pill in the chat header; late-page replay of `assistant_model`.

## Impact

- Core: `tony/core/events/core_events.py` (two builders), `tony/core/orchestrator/runtime.py` (publish after resume and at start), `tony/core/memory/history.py` (display bound constant; reuses `HistoryStore.recent`).
- Desktop bridge: `tony/apps/desktop/page_protocol.py` (`assistant_model` in late-page replay).
- Web front: `tony/apps/desktop/web/src` (event types, reducer, `ChatHeader`, model label, styles).
- No new store, dependency or command. Builds on the unarchived change `dark-focused-chat`.
