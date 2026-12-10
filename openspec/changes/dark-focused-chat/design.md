# Design

## Context

- Motivation and scope: see proposal.md.
- Observed in the tree:
  - Core commands `list_conversations`, `resume_conversation`, `delete_conversation`, `connect_google` exist (`tony/core/orchestrator/commands.py`); `Runtime._dispatch` handles them. No `new_conversation` command exists. The core does not publish `conversations` at start; the page must ask.
  - `conversations` items are `{id, title, message_count, last_ts}`; resume swaps the id and replays nothing.
  - `PageCommandGate` forwards every valid command except `stop`, so new commands need no gate change, only spec wording.
  - `EventReplay` keeps the latest `voice_state`, `reply_mode`, `auth` and the pending confirmation (`_LATEST_ONLY`).
  - Google scopes live in `tony/core/google/scopes.py` (`SERVICE_SCOPES`, `REQUESTED_SCOPES`); files in `files.py` (`GoogleFiles.owned_files`, atomic `_write_json`, `remove`).
  - Page CSP already allows `img-src data:`; `connect-src 'none'`, so the page can never fetch the picture itself.
  - No core event carries a model name.
- Stacking: `desktop-app` deltas modify requirements from unarchived `simple-chat-ui` (`Text and voice input`, `Minimal chat layout`) and `google-single-sign-in` (`Connect Google control`, `Page command channel`); `google-account` exists only in `google-single-sign-in`. Archive order: `simple-chat-ui`, `phase1-conversations-doctor-policy`, `google-single-sign-in`, then this change.

## Goals / Non-Goals

**Goals:**
- Page-only redesign plus the smallest core additions that make it truthful: an account event and a new-conversation command.
- Profile data stays local, non-secret and best-effort.

**Non-Goals:**
- Showing past messages of a resumed conversation (no event carries them).
- A `current_id` field on `conversations`.
- Refreshing the profile without reconnecting; reacting to a `tony google disconnect` run while the app is open.

## Decisions

1. **Picture delivered as a data URL in the event, stored as a data URL in `profile.json`.**
   - Why: the page has `connect-src 'none'` and must not load remote resources; a data URL needs no CSP or bridge change. ≤1 MiB keeps the event bounded.
   - Alternatives: page loads `file://` path (leaks a filesystem path, couples page to home layout); a bridge slot serving bytes (new channel for one image).

2. **`id_token` decoded without signature verification.**
   - Why: OIDC Core 3.1.3.7 allows skipping validation when the token is received directly from the token endpoint over TLS; adds no JWT/crypto dependency.
   - Only `name` and `picture` are read; nothing from the token is trusted for authorization.
   - Alternative: verify with Google JWKS (network fetch, key caching, dependency) — no benefit for display-only data.

3. **Profile steps are best-effort and run after the credential files and `connection.json` are written.**
   - Missing/malformed `id_token`, rejected or failed download, or a `profile.json` write failure never change the attempt's outcome; they only lead to `name`/`picture` `null`.
   - With neither `name` nor `picture`, the stale `profile.json` is removed instead of writing a null-field file.
   - Picture download reuses the existing HTTPS endpoint helper with: host must be a subdomain of `googleusercontent.com` (suffix `.googleusercontent.com` on the parsed host; bare domain rejected), no redirects, only HTTP 200, timeout 10 s, size cap 1 MiB enforced while reading, content types png/jpeg/gif/webp (SVG rejected: scriptable). Injectable port so tests use a fake.
   - Tradeoff: 10 s instead of a tighter bound tolerates slow links; it only delays the end of a connect that already succeeded locally.
   - `profile.json` is added to the files `remove()` deletes, but not to the files status/server checks validate.

4. **`google_account.connected` computed from the same local, network-free usability check the Google MCP servers run as start preconditions.**
   - Why: one definition of "usable"; no refresh request at app start.
   - Published by the runtime at start (after the history is ready) and after a `connected` `google_auth`; added to `_LATEST_ONLY` for replay.

5. **`new_conversation` reuses the conversation's id mechanism.**
   - `Conversation` gains a way to switch to a fresh uuid (mirrors `resume`); the running turn keeps the id captured at its start. Runtime then publishes `conversations`.
   - Alternative: page-only clearing — rejected, the next message would still go to the old conversation and history.

6. **Latest `conversations` replayed to a late page.** Cheap, avoids an empty sidebar on reload; the page still requests the list on ready, so replay is an optimisation, not a dependency.

7. **Active conversation tracked by the page.**
   - Resume click marks the item; «Nueva conversación» clears it; after a message in a fresh conversation, the first item of the next list is the current one because it has the newest `last_ts`.
   - Alternative: `current_id` in `conversations` — more robust but changes a core event; deferred.

8. **Page state in the existing reducer**: new slices `account` (from `google_account`), `conversations`, `activeConversationId`. The search text is UI-local state of the sidebar component (no other consumer). Date grouping (`Últimos 7 días` = 2..7 calendar days, 7 included) and accent-insensitive filtering as pure functions with injected "today" for deterministic tests.

9. **Palette contrast.** Measured: `#E5E7EB` ≥ 9.8:1 on every surface; `#8B8B93` 5.2–5.8:1 on `#0B0B0D`/`#141416`/`#19191C` but 3.6:1 on `#1C3B37`; `#6B6B72` 2.3–3.7:1 everywhere. So `#6B6B72` is limited to decorative/disabled elements, and user-bubble text uses `#E5E7EB`. Send icon on accent uses `#0B0B0D` (10.6:1).

10. **Visual details follow the reference mockup.** Bubbles: one 3px corner (bottom-right user, bottom-left agent), others 10–16px. Agent avatar: accent rounded square (8px radius); agent name visually hidden, kept for assistive tech. Attach button accessible name «Adjuntar archivo».

11. **Account footer button.** Not connected → «Sin conectar» + «Conectar con Google»; connected without name → «Reconectar» (grants `openid`/`profile` to pre-existing connections); connected with name → no button. All send `connect_google`.

12. **Verification limits.**
   - Layout: jsdom has no layout engine, so stacking is verified by CSS media-query tests on the stylesheet plus a manual check in the running app; no rendered-width tests.
   - Mutation testing (> 95%) runs on the changed Python modules; the TS changes have no mutation tool configured, so their surviving-mutant reasoning is done in review.

## Risks / Trade-offs

- [Existing users keep the initials placeholder until they reconnect] → «Tu cuenta» / initials placeholder is a valid state; reconnect is a one-time action documented in the proposal.
- [Resumed conversation shows an empty chat] → system notice states it was resumed; history replay is a follow-up.
- [Active-item heuristic wrong if a turn fails before storing] → the user message is stored before the model runs, so the current conversation is still newest; worst case the highlight is wrong, no data impact.
- [Archive refused while prerequisite changes are unarchived] → archive in the order listed in Context.
- [Picture host or format changes at Google] → fallback to initials; no failure.
- [Large data URL in replayed events] → capped at 1 MiB raw; only the latest event is kept.

## Migration Plan

- No data migration. `profile.json` appears on the next connect; `disconnect` removes it.
- Rollback: revert the page and core changes; a leftover `profile.json` is ignored by older code and removable by hand.

## Open Questions

- Exact Tony logo asset for the header (any local SVG satisfies the spec).
