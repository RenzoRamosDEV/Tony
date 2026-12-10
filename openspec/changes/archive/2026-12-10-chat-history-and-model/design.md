# Design

## Context

- Motivation: see proposal.md - Why.
- Observed in the tree:
  - `HistoryStore` (`tony/core/memory/history.py`) stores every user message and front reply as text rows `{conversation_id, role, agent, content, ts}`, masked on write; `recent(id, limit)` already returns the newest `limit` rows oldest first. No tool calls or other entry kinds are stored.
  - `CoreRuntime._resume` checks `has_conversation` and raises `LookupError` for an unknown id (published as `error` by `serve`), then calls `Conversation.resume`. Nothing is published on success.
  - The front agent's model is an alias in its `agent.md` frontmatter, validated at load against `TonyConfig.models`; `TonyConfig.resolve_model` maps it to the id passed to the chat engine. No event carries it.
  - `EventReplay` (`page_protocol.py`) keeps the latest event of each `_LATEST_ONLY` type for a late page.
  - The page reducer's `conversation_selected` action clears the chat, sets `activeConversationId`/`pendingResume` and adds the «Conversación reanudada» notice; `ChatHeader` renders logo, title and avatar.

## Goals / Non-Goals

**Goals:**
- Two small core events built from data the core already has; no new store, command or dependency.

**Non-Goals:**
- Message timestamps or ids in the history event; incremental loading.
- Publishing the model again on config reload (the front alias and models map are read once at start).

## Decisions

1. **Display bound of 200 messages, reusing `recent`.**
   - `HistoryStore` gains a display read that calls `recent(id, 200)` and drops blank content. 200 keeps one event well under typical WebEngine message sizes while covering long sessions; the model's own window (20) is unrelated and unchanged.
   - Blank filtering happens after the bound, so a conversation can show fewer than 200 bubbles. Simpler than a filtered SQL query and blank rows are rare (a reply cut before any text).
   - Alternative: a new table or file with rendered history — rejected, duplicates persistence.

2. **`conversation_history` published by the runtime after `Conversation.resume` succeeds.**
   - Same handler, so ordering is guaranteed: the history follows the resume and precedes any later turn event. A failed resume raises before publishing.
   - Message shape: `{role: "user", text}` and `{role: "assistant", agent, text}`; the user's stored agent field is the front name, meaningless to the page, so it is omitted.
   - Published through the masking publisher like every event (content was already masked on write; double masking is idempotent).

3. **`conversation_history` is not replayed to a late page.**
   - It answers a `resume_conversation` the page sent; a page that reloads lost its own command and also every live turn bubble, which are not replayed either. Replaying it would show a history the page did not ask for and could be stale after later turns.
   - Alternative: replay the latest — rejected for the staleness above.

4. **`assistant_model` published once at start, replayed as latest-only.**
   - Emitted right after `reply_mode` from `config.resolve_model(slots.front.spec.model)`; the alias is already validated, so it cannot fail once slots resolved. A failed start publishes nothing, leaving the pill hidden.
   - Alternative: add `model` to `reply_mode` or `auth` — rejected, unrelated meaning and every consumer would change.

5. **Page applies history only for the id it is resuming.**
   - The reducer replaces `messages` with the history bubbles and appends the notice when `event.id === activeConversationId`, and clears `pendingResume`. A late or stale event for another id is ignored.

6. **Model label computed in the page.**
   - Pure function: `^claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?$` → capitalised family plus version; otherwise the raw id; empty → no pill. Keeps the core event a plain id.

## Risks / Trade-offs

- [A resumed conversation with more than 200 messages shows only the newest 200] → documented bound; out of scope to page.
- [A stale `assistant_model` if the agent's model is edited while running] → hot reload does not change the front's model today; restart refreshes it.
- [History event size with long replies] → bounded by count, not bytes; replies are already streamed whole to the page as tokens, so the same sizes cross the bridge today.
