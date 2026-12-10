# Proposal

## Why

The desktop page is visually heavy (WebGL orb, HUD/holo styling, three themes, Activity/MCP side panels, a settings overlay) and the user finds it ugly and hard to read. The user wants a super simple chat: talk by typing or by voice, and choose whether Tony speaks back or only writes.

## What Changes

- The page becomes a single-column minimal chat: title bar, message list, text input with send, microphone button and one toggle «Tony me habla».
- **BREAKING (UI only)**: the four-option reply-mode selector (`auto`/`voice`/`text`/`both`) is replaced by the toggle «Tony me habla». Switching it on sends `set_mode` `both`; switching it off sends `set_mode` `text`. It is shown on when the current reply mode is `both` or `voice`, and off when it is `text` or `auto`. Written replies are always shown in the chat.
- Removed from the page, with their code, tests and now-unused dependencies:
  - the orb (`web/src/orb/*`, `OrbStage`, WebGL/Canvas scenes) and the `three` / `@types/three` packages;
  - the Activity and MCP side panels (`ActivityPanel`, `McpPanel`, `CollapsiblePanel`, `mcpServers.ts`);
  - `ReplyModeSelector`;
  - the «Ajustes» overlay (`AudioSettingsOverlay`, `AppearanceSection`, `EdithSection`) and theme switching (`web/src/theme/*`, `useTheme`). The core keeps using its configured or default system audio devices.
- Kept unchanged in behaviour: `TitleBar`, `ResizeHandles`, `ChatPanel` with Markdown rendering, `MicButton`, `ConfirmationCard`, `PinOverlay` (including its «Introducir PIN» unlock control).
- The stylesheet is reduced to one clean, minimal, single-theme chat layout; HUD/holo styles are deleted.
- Reducer state that only fed removed views (tasks, servers, audit, audio devices, orb "thinking") is removed; events that only fed them (`mcp_status`, `audio_devices`, `voice_level`, `task_started`, `token_alert`) are ignored by the page without errors.
- The bridge protocol (`bridge/types.ts`, `bridge/channel.ts`), the command set, the event set and every Python module stay unchanged.
- The Python Qt WebEngine page test that asserts the orb, and the README sections describing the orb, themes, panels and «Ajustes», are updated.
- Out of scope: any backend change (`tony/apps/desktop/*.py`, core, events, commands), the `desktop.theme` key of `config/tony.yaml`, terminal chat, new features (typing indicator, cancel button, history), a new audit view.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `desktop-app`: "Chat input controls" and "Web front layout" are replaced by "Text and voice input", "Speech toggle" and "Minimal chat layout"; "Confirmation card" no longer refers to the orb; a new "Page ignores events it does not show" requirement is added; "Orb state", "Orb amplitude", "Orb fallback", "Activity zone" and "Edith audit view" are removed.

## Impact

- Front-end code (`tony/apps/desktop/web/src/`): `App.tsx`, `state/reducer.ts`, `styles.css`, a new `components/SpeakToggle.tsx`; deletion of `orb/`, `theme/`, `mcpServers.ts` and the removed components with their tests; rewritten `App.test.tsx`, `styles.test.ts`, `state/reducer.test.ts`.
- Dependencies: `three` and `@types/three` removed from `package.json` and `package-lock.json`. No new dependency.
- Python tests: `tests/apps/desktop/test_web_page.py` (no `.stage` / `orbState`). Python production code: none.
- Docs: `README.md` (feature table row, architecture diagrams, «Temas y orbe», «El orbe», «App de escritorio», quick-use comment).
- Protocol, configuration, policy, PIN and confirmation flows: unchanged. No permission is granted or bypassed.
