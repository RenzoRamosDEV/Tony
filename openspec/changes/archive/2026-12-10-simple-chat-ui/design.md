# Design

## Context

Current page (`tony/apps/desktop/web/src/`), observed on branch `feat/simple-chat-ui`:

- `App.tsx` composes `TitleBar`, `ResizeHandles`, `OrbStage`, `ReplyModeSelector`, `MicButton`, `ChatPanel`, `ActivityPanel`, `McpPanel`, `ConfirmationCard`, `AudioSettingsOverlay` (label «Ajustes», hosting `AppearanceSection` and `EdithSection`) and `PinOverlay`. It also runs a 100 ms orb refresh timer and keeps `voice_level` samples in refs for the orb.
- `state/reducer.ts` holds `messages`, `writes`, `replyMode`, `voice`, `confirmation`, `pin` (used by kept views) plus `tasks`, `servers`, `audit`, `auditFilter`, `audioDevices`, `thinking` (used only by removed views/orb). It imports `serverInfo`/`titleCase` from `mcpServers.ts` only for `servers`. Its `default` branch already returns the state unchanged for unhandled event types.
- `theme/*` (`useTheme`, local-storage persistence, three themes) is used only by `App.tsx` and `AppearanceSection`. `three` is used only under `orb/`.
- `EdithSection` is the only UI that sends `lock`; `PinOverlay` already renders its own «Introducir PIN» unlock control while locked, so the PIN flow does not depend on «Ajustes».
- `styles.css` (~1,085 lines) is dominated by HUD/holo frames, theme tokens for three themes, orb stage and device-select styling; `styles.test.ts` asserts those rules.
- `bridge/types.ts` mirrors the Python events/commands; `bridge/channel.ts` wraps the Qt WebChannel. Both stay byte-for-byte unchanged (backend contract).
- Python: `tests/apps/desktop/test_web_page.py` (marker `web`, skipped without a build) asserts `.stage` and `dataset.orbState == "confirming"`. `tests/test_readme.py` asserts no removed UI text. README describes the orb, themes, panels and «Ajustes» in several sections.

## Goals / Non-Goals

**Goals:**
- Smallest page that satisfies the `desktop-app` delta: chat, input, mic, one toggle, plus window chrome, confirmation card and PIN overlay.
- Delete dead code instead of hiding it; leave no unused module, dependency, reducer slice or CSS rule.
- Zero change to the bridge, commands, events and Python production code.

**Non-Goals:**
- Redesigning `ChatPanel`, `MicButton`, `ConfirmationCard`, `PinOverlay`, `TitleBar`, `ResizeHandles` behaviour (only their CSS class names may be simplified).
- Typing indicator, cancel button, lock button, audit view, device picker, theme choice.

## Decisions

1. **Toggle state rule: on iff `replyMode` is `both` or `voice`; off for `text` and `auto`.** On → `set_mode both` (speaks and writes); off → `set_mode text`. The page never sends `auto` or `voice`.
   - Reason: in `auto`, a message typed in the page gets a written-only reply (per the voice-conversation mode table), so showing the toggle on would promise speech that does not happen.
   - Alternative: on iff `replyMode !== "text"`. Rejected for the reason above.
   - Alternative: three-state control. Rejected: the user asked for one toggle.
   - Consequence: in `auto`, the toggle shows off although voice-origin messages are still answered aloud. Documented in the README; switching it on normalises the mode to `both`.
2. **Toggle as a native control.** A new `components/SpeakToggle.tsx` rendering `<label><input type="checkbox" role="switch">Tony me habla</label>`, props `{ mode: ReplyMode; onCommand }`, mirroring `MicButton`'s shape. Native checkbox gives keyboard, focus and accessibility for free; no library. Controlled by `mode` (derived checked state), so a `reply_mode` event is the single source of truth and a click never updates local state optimistically.
3. **"Written replies always shown" needs no new logic.** The existing reducer already adds the full reply at `result` for `writes: false` turns (requirement "Chat follows the turn's write decision"). Covered by a regression test, not new code.
4. **Prune the reducer to what kept views read.** Remove `tasks`, `servers`, `audit`, `auditFilter`, `audioDevices`, `thinking`, their types (`TaskNode`, `ToolNode`, `SubagentNode`, `ServerRow`, `AuditFilter`, `AudioDevicesView`), helpers (`visibleAudit`, `withCall`, `summary`, `onServer`, `onAudioDevices`, `localTime`) and actions (`audit_loaded`, `audit_filter`, `output_started`). Keep the `tool_call` and task `result` branches only for clearing the matching confirmation. `mcp_status`, `audio_devices`, `task_started`, `token_alert` fall to the existing `default` (no-op). `voice_level` is dropped in `App` before dispatch or simply reaches `default`; either way no re-render work for the chat.
   - Alternative: keep the slices "in case". Rejected (YAGNI); they would be state nobody reads, and git history preserves them.
5. **App becomes pure composition.** Remove the orb refresh interval, level refs, `createScene`/`webglAvailable` props and `useTheme`. Keep `connect` injection (tests use a fake bridge), `focusRequest`, `windowControls`, `send`, `sendText`, `answer`, `requestUnlock`. `memo(ChatPanel)` stays so `voice_level` bursts never re-render the list.
6. **Layout.** One column filling the window under the title bar: scrollable message list (flex 1), then a composer row `[input][Enviar][Micrófono]`, with the «Tony me habla» switch in the composer row's trailing edge (or directly above it). Confirmation card and PIN overlay keep their fixed, centred overlay positions. No side panels, so no responsive breakpoints needed beyond `min-width: 0` on the input.
7. **Single theme CSS from scratch.** Replace `styles.css` with a short stylesheet: `:root` tokens (bg, surface, fg, muted, accent, warn, border, radius), dark scheme to match `index.html`'s `color-scheme: dark` and `theme-color`, system font stack, visible `:focus-visible` rings, `prefers-reduced-motion`, agent colours readable on the surface. Delete `holo`, `hud-*`, `holo-frame`, `[data-theme=…]`, `.stage`, device-select and side-panel rules. Rename kept components' `holo-frame holo` classes to neutral ones (`button`, `secondary`) as part of the same task. `styles.test.ts` is rewritten to assert the new contract (single theme, contrast AA, focus/reduced-motion, local resources only, overlays centred, no HUD selectors).
8. **Dependencies.** `npm uninstall three @types/three` in `tony/apps/desktop/web` so `package.json` and `package-lock.json` change together. No addition.
9. **Python page test.** Replace the `.stage`/`orbState` assertions in `test_web_page.py` with assertions that the chat region (`section[aria-label="Chat"]`) and the «Tony me habla» switch exist, keeping the «Denegar» focus check. No Python production change.

## Risks / Trade-offs

- [No UI control to lock Edith manually] → Idle re-lock still applies and `tony` terminal flows are unchanged; documented in the README. A lock button can be added later as its own change if wanted.
- [No UI device picker] → The core keeps using `config`/default devices; `list_devices`/`set_audio_device` remain in the protocol for a future UI.
- [MCP outages invisible in the window] → `tony mcp list` / `tony doctor` show them; errors raised during a turn still appear in the chat.
- [`auto` shows the toggle off while voice-origin replies are still spoken] → Documented; user can switch it on to normalise to `both`.
- [Large deletion may break hidden imports] → `npm run lint` (tsc) and `npm run build` fail on any dangling import; tasks run them after each removal group.
- [Built `dist/` in the user's checkout is stale until rebuilt] → `dist/` is gitignored; the build task regenerates it and the Python `web` test runs against it.

## Migration Plan

- Front-end only; ship by rebuilding `dist/` (`npm --prefix tony/apps/desktop/web ci && npm --prefix tony/apps/desktop/web run build`).
- Persisted user preference: the old theme key in the page's local storage becomes unused and harmless; no cleanup needed.
- Reply mode persisted in `memory/preferences.md` is untouched; an existing `voice` mode shows the toggle on and an existing `auto` mode shows it off.
- Rollback: revert the change's commits and rebuild `dist/`; the backend needs nothing.
- At archive: update the `desktop-app` main spec Purpose, which still mentions the Activity and Edith zones.
