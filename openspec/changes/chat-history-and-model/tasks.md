# Tasks

## 1. Core (Python, TDD)

- [x] 1.1 Write failing tests then add the display-history read to `HistoryStore` (last 200, oldest first, blank skipped); verify `tests/core/memory` tests for order, 199/200/201 boundary, blank and whitespace skipped, empty and unknown conversation, other conversations excluded
- [x] 1.2 Write failing tests then add the `conversation_history` and `assistant_model` builders; verify exact-field, round-trip and golden-file tests in `tests/core/events`
- [x] 1.3 Write failing tests then publish `conversation_history` after a successful resume and `assistant_model` at start; verify runtime tests for resume with messages, empty-content skip, unknown id (error, no history), no history for other commands, model at start and none on a failed start
- [x] 1.4 Write failing tests then add `assistant_model` to the late-page replay and keep `conversation_history` out; verify `tests/apps/desktop/test_page_protocol.py`
- [x] 1.5 Run mutation testing on the changed Python modules (scoped functions only); verify score > 95% or justify survivors

## 2. Web front (tony/apps/desktop/web, TDD)

- [x] 2.1 Write failing tests then add the event types and reducer handling: history replaces the chat with user/agent bubbles then the notice for the resumed id only, empty history shows only the notice, other ids ignored, `assistant_model` stored; verify `reducer.test.ts`
- [x] 2.2 Write failing tests then add the model label function and the header pill («Modelo: <label>», hidden when unknown, dark palette pill styles); verify `ChatHeader.test.tsx`, label tests (`claude-opus-5-5`, dated id, major-only, raw fallback, empty) and `styles.test.ts`
- [x] 2.3 Run `npx vitest run`, `npx tsc --noEmit` and `npm run build` in `tony/apps/desktop/web`; verify all pass

## 3. Verification

- [x] 3.1 Run `uv run pytest -q` and ruff (mypy is not installed in the project); verify the full suite stays green
- [x] 3.2 Run `openspec validate chat-history-and-model --strict`; verify it passes
