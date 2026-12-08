# Tasks

All front-end commands run from the repo root with `npm --prefix tony/apps/desktop/web ...`. Every implementation task follows Red → Green → Refactor: write the listed failing vitest tests first, run them and see them fail, then implement until they pass. The bridge (`src/bridge/*`) and every Python production module stay unchanged.

## 1. «Tony me habla» toggle

- [x] 1.1 Red: add `src/components/SpeakToggle.test.tsx` covering, by equivalence class and boundary: checked for `both`, `voice`; unchecked for `text`, `auto`; accessible name «Tony me habla» with `role="switch"`; clicking while `both` sends exactly `{type:"set_mode", mode:"text"}`; clicking while `text` sends exactly `{type:"set_mode", mode:"both"}`; clicking while `auto` sends exactly `{type:"set_mode", mode:"both"}`; clicking never changes the checked state by itself (controlled by `mode`); keyboard Space toggles like a click. Verify: `npm --prefix tony/apps/desktop/web test -- SpeakToggle` fails because the component does not exist
- [x] 1.2 Green: implement `src/components/SpeakToggle.tsx` as a native checkbox switch (props `mode`, `onCommand`, rule on iff `mode` is `both` or `voice`, per design decisions 1–2). Verify: `npm --prefix tony/apps/desktop/web test -- SpeakToggle` passes

## 2. Reducer pruned to the kept views

- [ ] 2.1 Red: rewrite `src/state/reducer.test.ts`: keep the existing tests for messages, Markdown-bound agent text, `writes`, transcript, progress, errors, `reply_mode`, `voice_state`/`micView`, confirmation (shown, cleared by `tool_call` and task `result` of the same task, kept for another task), PIN (`onAuth`, back-off, `unlock_requested`, `pin_cancelled`); delete the tests for tasks, servers, audit, audit filter, audio devices and `thinking`/`output_started`; add tests that `mcp_status`, `audio_devices`, `voice_level`, `task_started`, `token_alert` and an unknown `{type:"future_event"}` return a state deep-equal to the input, that `initialState()` has exactly the keys `messages, nextId, writes, replyMode, voice, confirmation, pin`, and the speak-only-turn scenario (`turn_started writes:false` + tokens + `result` → one Jarvis message `Buenas tardes, señor.`). Verify: the new key-set and no-op tests fail against the current reducer
- [ ] 2.2 Green: remove `tasks`, `servers`, `audit`, `auditFilter`, `audioDevices`, `thinking`, their types, helpers and actions from `src/state/reducer.ts` (design decision 4), keeping the confirmation-clearing branches. Verify: `npm --prefix tony/apps/desktop/web test -- reducer` passes

## 3. App reduced to the minimal chat and dead code deleted

- [ ] 3.1 Red: rewrite `src/App.test.tsx` with the fake bridge: layout shows the title bar, `section[aria-label="Chat"]`, the «Mensaje» input with «Enviar», «Micrófono» and the «Tony me habla» switch; no `.stage`, no «Actividad», «MCPs» or «Edith» panel, no «Modo de respuesta» select and no «Ajustes» button; bridge `onEvent` attached once; typed message sent and shown; `reply_mode text` unchecks the switch and clicking it sends `set_mode both`; `mcp_status`, `audio_devices`, `voice_level`, `task_started`, `token_alert` and an unknown event add no message and show no error; a burst of `voice_level` events does not re-render the chat (existing render-count technique); confirmation answer sends `confirm` and hides the card; focus request returns focus to «Denegar»; locked `auth` shows «Introducir PIN» and it reopens the PIN prompt; a rejected `connect` shows a page error. Verify: the layout/absence and toggle tests fail against the current `App.tsx`
- [ ] 3.2 Green: rewrite `src/App.tsx` as pure composition of `TitleBar`, `ResizeHandles`, `ChatPanel` (memoised), composer controls (`MicButton`, `SpeakToggle`), `ConfirmationCard` and `PinOverlay` (design decisions 5–6); drop the orb timer, level refs, `createScene`/`webglAvailable` props and `useTheme`. Verify: `npm --prefix tony/apps/desktop/web test -- App` passes
- [ ] 3.3 Delete the now-unreferenced modules with their tests: `src/orb/` (including `__golden__/`), `src/theme/`, `src/mcpServers.ts`, `src/components/{ActivityPanel,McpPanel,CollapsiblePanel,ReplyModeSelector,AudioSettingsOverlay,AppearanceSection,EdithSection}.{tsx,test.tsx}`. Verify: `npm --prefix tony/apps/desktop/web run lint` passes and a search of `src/` for `orb/`, `theme/`, `mcpServers`, `ReplyModeSelector`, `AudioSettingsOverlay`, `AppearanceSection`, `EdithSection`, `ActivityPanel`, `McpPanel`, `CollapsiblePanel` returns nothing
- [ ] 3.4 Refactor: remove from `src/setupTests.ts` any WebGL/canvas/localStorage shims that only served the orb or themes (keep what remaining tests need). Verify: `npm --prefix tony/apps/desktop/web test` passes with no unused-shim references

## 4. Dependencies

- [ ] 4.1 Run `npm --prefix tony/apps/desktop/web uninstall three @types/three` so `package.json` and `package-lock.json` change together, adding no dependency. Verify: neither file contains `"three"` or `@types/three`, `npm --prefix tony/apps/desktop/web ci` succeeds and `npm --prefix tony/apps/desktop/web run build` succeeds

## 5. Minimal single-theme stylesheet

- [ ] 5.1 Red: rewrite `src/styles.test.ts` to assert the new contract (design decision 7): exactly one theme on `:root` and no `[data-theme` selector; fg, muted, warn and accent meet WCAG AA over bg and surface, and the three agent colours stay readable over the message surface; `:focus-visible` rings and a `prefers-reduced-motion` block exist; no remote URL, `@import` or font service; the confirmation card and PIN overlay are fixed and centred; the PIN form keeps a gap between field and actions; no `holo`, `hud`, `.stage`, `side-panel` or device-select selector remains. Verify: `npm --prefix tony/apps/desktop/web test -- styles` fails against the current stylesheet
- [ ] 5.2 Green: replace `src/styles.css` with the minimal chat stylesheet and rename the `holo-frame holo` / `hud-corner` classes in `ChatPanel`, `MicButton`, `ConfirmationCard`, `PinOverlay`, `TitleBar` and `SpeakToggle` to neutral classes, updating any component test that asserted the old classes. Verify: `npm --prefix tony/apps/desktop/web test` passes and `npm --prefix tony/apps/desktop/web run build` succeeds
- [ ] 5.3 Check `index.html` `color-scheme` and `theme-color` match the new `:root` background, adjusting the meta values only if they differ. Verify: the meta `theme-color` equals the `--bg` token in `styles.css`

## 6. Python page test and README

- [ ] 6.1 Red: in `tests/test_readme.py` add tests that the README no longer contains `Temas visuales`, `### Temas y orbe`, `## El orbe`, `Ajustes de audio y apariencia`, `Paneles Actividad y MCPs` or the selector phrase `auto/voice/text/both` cambia el modo, and that the «App de escritorio» section mentions `Tony me habla`, states that it is on for `both` and `voice` and off for `text` and `auto`, and points to `tony audit` and `tony mcp list`. Verify: `uv run pytest -q tests/test_readme.py` fails
- [ ] 6.2 Green: update `README.md`: drop the «Temas visuales» feature row, replace the orb/«Ajustes»/panels nodes in both architecture diagrams with the chat, toggle and microphone, delete «Temas y orbe» and «El orbe: en qué estado está Tony», rewrite the «App de escritorio» bullet list (chat, «Tony me habla» rule including the `auto` note, microphone, confirmation card, PIN overlay; no manual lock control; Activity/audit via `tony audit`, MCP state via `tony mcp list` / `tony doctor`), fix «el núcleo solo le envía niveles para animar el orbe», the subagent sentence that cites «el panel Actividad», the «ajustes de audio» mention in «Voz» and the `uv run tony` quick-use comment. Verify: `uv run pytest -q tests/test_readme.py` passes and no README anchor link points to a removed heading
- [ ] 6.3 Update `tests/apps/desktop/test_web_page.py`: replace the `.stage` / `orbState` assertions with checks that `section[aria-label="Chat"]` and the «Tony me habla» switch exist, keeping the «Denegar» focus assertion (design decision 9). Verify: after `npm --prefix tony/apps/desktop/web run build`, `uv run pytest -q -m web tests/apps/desktop/test_web_page.py` passes

## 7. Final verification

- [ ] 7.1 Run `npm --prefix tony/apps/desktop/web test` and verify every suite passes without hangs (abort and investigate any run over a few minutes)
- [ ] 7.2 Run `npm --prefix tony/apps/desktop/web run lint` and verify it exits 0
- [ ] 7.3 Run `npm --prefix tony/apps/desktop/web run build` and verify `tony/apps/desktop/web/dist/index.html` is produced and no built asset references `three`
- [ ] 7.4 Run `uv run pytest -q` and verify everything passes; the only accepted failure is the pre-existing `tests/core/voice/test_loader.py::test_build_engines_passes_device_settings_through`, unrelated to this change, if present
- [ ] 7.5 Mutation testing on the diff only: the Python diff is test/docs only (no production mutants); the front-end has no mutation tool installed, so apply targeted manual mutants to `SpeakToggle.tsx` (invert the on rule, treat `auto` as on, swap `both`/`text`, drop the command) and the pruned reducer branches (remove confirmation clearing, return a new object in `default`), confirm each is killed by a test, keep the exercise under 3 minutes, and record score and any justified survivor in the PR description
- [ ] 7.6 Verify `git diff --stat` touches no file under `tony/apps/desktop/*.py`, `tony/core/`, `src/bridge/` or `config/`

## Workflow follow-up

- At archive, update the `desktop-app` main spec Purpose, which still mentions the Activity and Edith zones.
