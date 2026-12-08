# Tasks

Conventions:
- Each numbered group is one atomic Conventional Commit; the suggested subject is in the group title.
- "Red" tasks write a failing test and confirm it fails for the expected reason before any production edit.
- Python test runs use `uv run pytest -q -p no:cacheprovider <paths>`. Keep them narrow because memory is low.
- Each group ends with `uv run ruff check tony tests` and, if it touched the web front, `npm --prefix tony/apps/desktop/web run lint`.
- Inventory IDs (FE-, DH-, CO-, TD-) refer to the tables in design.md.

## 1. refactor(desktop): remove the page audit channel (FE-1, DH-1)

- [x] 1.1 Red: in `tests/apps/desktop/test_page_bridge.py`, replace the two `auditToday` tests with one asserting that `PageBridge` exposes no `auditToday` attribute and is built as `PageBridge(submit, report)`. In `web/src/bridge/channel.test.ts`, replace the `auditToday` cases with one asserting that the wrapped bridge has no `auditToday` key. Verify both fail: `uv run pytest -q -p no:cacheprovider tests/apps/desktop/test_page_bridge.py` and `npm --prefix tony/apps/desktop/web test -- channel`
- [x] 1.2 Green: delete `PageBridge.auditToday`, its `root`/`now` parameters and the `json`/`datetime`/`Path` imports it alone used. Delete `presenters/audit.py` and `tests/apps/desktop/presenters/test_audit.py`, and update `app.py` (`PageBridge(...)` call, remove `_local_now`). Remove `AuditRow` and `TonyBridge.auditToday` from `types.ts` and `auditToday` from `channel.ts` (`ChannelObject` and `wrap`), and drop the `FakeBridge.auditToday` stub in `App.test.tsx`. Verify `uv run pytest -q -p no:cacheprovider tests/apps/desktop` and `npm --prefix tony/apps/desktop/web test` pass, and `git grep -n auditToday -- tony tests` returns nothing

## 2. refactor(desktop): stop replaying mcp_status to the page (DH-2)

- [x] 2.1 Red: in `tests/apps/desktop/test_page_protocol.py`, replace `test_latest_mcp_status_is_kept_per_agent_and_server` with a test that an observed `mcp_status` is absent from `snapshot()`. Change the replay test in `test_page_bridge.py` so that it expects `voice_state`, `reply_mode`, `auth` and the pending confirmation only (spec `desktop-app` "Page event channel", scenarios "Late page catches up" and "MCP status not replayed"). Verify they fail
- [x] 2.2 Green: remove `_servers` and the `mcp_status` branch from `EventReplay`, and update its docstring. Verify `uv run pytest -q -p no:cacheprovider tests/apps/desktop/test_page_protocol.py tests/apps/desktop/test_page_bridge.py` passes
- [x] 2.3 Mutation: `uv run mutmut run "tony.apps.desktop.page_protocol*"` with a 3-minute cap. Score above 95%, or justify each survivor in the commit body

## 3. refactor(core): drop the start-up MCP status probe (CO-4, TD-3)

- [ ] 3.1 Red: in `tests/core/orchestrator/test_runtime.py`, rename `test_start_publishes_auth_reply_mode_and_probes_mcp_in_background` to assert that start-up publishes `auth` and `reply_mode` and, after one answered turn, no `mcp_status`, while the front/worker agents declare an MCP server. Verify it fails
- [ ] 3.2 Green: delete `CoreRuntime._probe`, `_status_publisher`, `_DiscardSink`, the probe task in `_start` and the now-unused `McpManager` import. Verify `uv run pytest -q -p no:cacheprovider tests/core/orchestrator/test_runtime.py tests/core/orchestrator/test_runtime_reload.py` passes
- [ ] 3.3 Rewrite `tests/apps/desktop/test_desktop_e2e.py::test_mcp_down_at_start_reaches_the_page_and_delegation_still_works`: a down server is reported to the page by `mcp_status` `up: false` during a delegated task, and delegation still completes. Rename it accordingly. Verify `uv run pytest -q -p no:cacheprovider tests/apps/desktop/test_desktop_e2e.py` passes

## 4. refactor(voice): remove the voice_level stream (CO-1, FE-3 partial, TD-2)

- [ ] 4.1 Red: add a test to `tests/core/voice/test_service.py` showing that a listening session that captures audio and the playback of one sentence (fake engines) publish no `voice_level` event (spec `core-events`, "Voice level event" removed). Verify it fails
- [ ] 4.2 Green, production code:
  - Delete `tony/core/voice/levels.py`.
  - In `service.py`, remove `_LevelTicker`, the meter construction and the ticker start/stop and publish.
  - Remove the `meter` parameters and calls from `listener.py` and `speaker.py`, and inline `Speaker._play_metered` into `_play`. Remove `Speaker`'s `clock` parameter if it has no other use left, and update its callers.
  - Remove `core_events.voice_level` and `VoiceLevelSource`.
- [ ] 4.3 Green, tests and page types:
  - Delete `tests/core/voice/test_levels.py` and `tests/core/voice/test_service_levels.py`.
  - Remove the `voice_level` cases from `test_core_events.py`, `tests/apps/desktop/test_page_bridge.py` (`test_voice_levels_are_forwarded_live_but_not_replayed`) and `test_page_protocol.py`, and the meter fake from `tests/fakes/voice.py`. Update `test_listener.py` and `test_speaker.py` construction.
  - Remove `VoiceLevelEvent` from `types.ts` and `CoreEvent`. In `App.test.tsx` and `reducer.test.ts`, keep the `voice_level` inputs of the "ignored events" tests as unknown events (cast through `unknown`), so the requirement "Page ignores events it does not show" is still exercised.
- [ ] 4.4 Verify:
  - `uv run pytest -q -p no:cacheprovider tests/core/voice tests/core/events tests/apps/desktop` passes.
  - `npm --prefix tony/apps/desktop/web test` and `run lint` pass.
  - `git grep -n "voice_level\|LevelMeter" -- tony tests` only shows the page's ignored-event test inputs.

## 5. refactor(voice): remove runtime device discovery and switching (CO-2, CO-2b, FE-2/FE-3 partial, TD-2)

- [ ] 5.1 Red:
  - In `tests/core/orchestrator/test_commands.py`, turn the `list_devices`/`set_audio_device` valid cases into `InvalidCommand` cases.
  - In `tests/apps/desktop/test_page_protocol.py`, assert that the gate rejects both with an `error` event naming the command type.
  - Add a test to `tests/voice/test_sounddevice_io.py` that `resolve_device` returns the index (`1`, `None`) for the existing matching cases: exact, trimmed or case-insensitive, missing, and wrong kind.
  - Verify they fail.
- [ ] 5.2 Green, production code:
  - Remove `ListDevices`/`SetAudioDevice` from `commands.py` and the `Command` union.
  - In `runtime.py`, remove `_publish_audio_devices`, `_publish_discovered`, `_set_audio_device`, `_track`, `_discovery` (including the shutdown reference), `_fallback_warning` and the `list_devices`/`save_config` imports.
  - Remove `core_events.audio_devices` and delete `voice/engines/devices.py`.
  - Remove `VoiceService.set_input_device`/`set_output_device`, `Listener.set_device`, `Speaker.set_device`, `set_device` on the `AudioInput`/`AudioOutput` ports and on `SoundDeviceInput`/`SoundDeviceOutput`.
  - Make `resolve_device` return `int | None`, delete `DeviceChoice` and `_resolve_device`, and update both `open`/`play` call sites.
  - Delete `save_config` from `config/settings.py`.
- [ ] 5.3 Green, tests and page types:
  - Delete `tests/core/voice/test_devices.py` and `tests/core/orchestrator/test_runtime_discovery.py`.
  - Remove the device cases from `test_runtime_voice.py`, `test_core_events.py`, `test_listener.py`, `test_speaker.py` and `tests/voice/test_sounddevice_io.py` (the `matched` assertions), the `save_config` tests from `tests/core/config/test_settings.py`, and `set_device` from `tests/fakes/voice.py`.
  - Remove `AudioDevicesEvent`, `AudioDeviceOption` and the `list_devices`/`set_audio_device` commands from `types.ts`. Keep the `audio_devices` inputs of the ignored-event tests as unknown events.
- [ ] 5.4 Docs: rewrite the README Windows bullet about listing audio devices and the paragraph «Los dispositivos de entrada/salida que se listan…». The new text says devices come from `voice.input_device`/`voice.output_device` at start, are matched by kind (exact, then ignoring case and spaces), and fall back to the default when missing. Verify `uv run pytest -q -p no:cacheprovider tests/test_readme.py` passes and `git grep -n "pw-dump\|fallback_warning" README.md` returns nothing
- [ ] 5.5 Verify:
  - `uv run pytest -q -p no:cacheprovider tests/core/orchestrator tests/core/voice tests/core/config tests/voice/test_sounddevice_io.py tests/apps/desktop` passes. The known `tests/core/voice/test_loader.py::test_build_engines_passes_device_settings_through` failure may remain and must be noted, not hidden.
  - `npm --prefix tony/apps/desktop/web test` and `run lint` pass.
  - `git grep -n "list_devices\|set_audio_device\|audio_devices\|save_config" -- tony tests` only shows the page's ignored-event test inputs.
- [ ] 5.6 Mutation: `uv run mutmut run "tony.core.orchestrator.commands*"` (3-minute cap). `voice/engines/*` is excluded by `[tool.mutmut]`, so `resolve_device` is covered by its boundary tests from 5.1

## 6. refactor(guard): remove the manual lock command (CO-3, FE-2/FE-4 partial)

- [ ] 6.1 Red: in `test_commands.py`, `{"type": "lock"}` raises `InvalidCommand`. In `test_page_protocol.py`, the gate rejects `lock` with an `error` naming `lock` and nothing is accepted. Verify they fail
- [ ] 6.2 Green:
  - Remove `Lock` from `commands.py` and the union, the runtime `Lock` branch and import, `EdithSession.lock()`, and `"locked_by_user"` from `AuthReason` in `core_events.py`.
  - Delete the five `lock` tests in `tests/core/guard/test_session.py` and the `lock` case in `test_runtime.py`.
  - In the web front, remove `{ type: "lock" }` and `{ type: "cancel" }` from `Command` and `"locked_by_user"` from `AuthReason`, and update `reducer.test.ts` and `App.test.tsx` to use `cancelled`/`unlocked` where they used `locked_by_user`.
  - Verify `git grep -n "locked_by_user\|\"lock\"" -- tony tests` returns nothing.
- [ ] 6.3 Verify `uv run pytest -q -p no:cacheprovider tests/core/guard tests/core/orchestrator/test_commands.py tests/core/orchestrator/test_runtime.py tests/apps/desktop/test_page_protocol.py` passes, and `npm --prefix tony/apps/desktop/web test` and `run lint` pass

## 7. chore(config): mark desktop.theme as accepted for compatibility (config decision)

- [ ] 7.1 Red: add a test to `tests/core/config/test_settings.py` that a `config/tony.yaml` with `desktop: {theme: dark}` still loads, and that no module under `tony/` other than `settings.py` reads `.theme`. Do the second check with an AST scan of `tony/`. Verify the load half passes already (regression guard) and record that it is a guard, not a behaviour change
- [ ] 7.2 Add a one-line comment on `DesktopSettings.theme` saying it is accepted for compatibility with existing configs and is unused. Verify `uv run pytest -q -p no:cacheprovider tests/core/config` passes

## 8. refactor(core): delete unused helpers (CO-5, CO-6, CO-7)

- [ ] 8.1 Delete `to_sdk_name` and change `test_claude_options.py::test_round_trip` to assert `from_sdk_name(sdk_name) == tool_id` only, keeping the same parameter table
- [ ] 8.2 Delete `ORIGINAL_PHRASE`. `test_waiting_phrases.py` asserts that `"Un momento, señor; estoy en ello."` is in `WAITING_PHRASES`
- [ ] 8.3 Delete `UtteranceAssembler.in_speech` and its two assertions in `test_utterances.py`
- [ ] 8.4 Verify `uv run pytest -q -p no:cacheprovider tests/core/orchestrator/test_claude_options.py tests/core/orchestrator/test_waiting_phrases.py tests/core/voice/test_utterances.py` passes, and `git grep -n "to_sdk_name\|ORIGINAL_PHRASE\|in_speech" -- tony tests` returns nothing

## 9. refactor(desktop): fold Observable into TrayPresenter (DH-3)

- [ ] 9.1 Red: add a test to `tests/apps/desktop/presenters/test_tray.py` showing that a subscriber is called exactly once per state change and not for a repeated state, without importing `presenters.observable`. Verify it fails (or passes as a guard; if it passes, record that it pins the behaviour before the refactor)
- [ ] 9.2 Move `subscribe` and the change notification into `TrayPresenter`, then delete `presenters/observable.py`. Verify `uv run pytest -q -p no:cacheprovider tests/apps/desktop/presenters tests/apps/desktop/test_tray.py` passes, and `uv run mutmut run "tony.apps.desktop.presenters.tray*"` scores above 95% within 3 minutes

## 10. refactor(core): consolidate duplicated helpers (CO-8 to CO-11)

- [ ] 10.1 Red: write `tests/core/test_clock.py` for `tony.core.clock.utc_stamp`. Golden cases: an aware non-UTC datetime gives `"2026-01-02T03:04:05.000006+00:00"`, and microseconds are always present. Verify it fails
- [ ] 10.2 Green: create `tony/core/clock.py` with `utc_stamp`, and replace `_stamp` in `automation/store.py` and `memory/actions.py`. Verify `uv run pytest -q -p no:cacheprovider tests/core/test_clock.py tests/core/automation tests/core/memory` passes
- [ ] 10.3 Red: write a test for `capped(text, limit)` in `tests/core/guard/test_audit_log.py` covering boundary values `limit-1`, `limit`, `limit+1` and the empty string. Then show that `args_preview` (limit 200) and the preview field limit both still cap exactly as before. Verify it fails
- [ ] 10.4 Green: add `capped` to `guard/audit.py`, use it in `args_preview`, and replace `previews._capped`. Verify `uv run pytest -q -p no:cacheprovider tests/core/guard` passes
- [ ] 10.5 Red: write a test that `orchestrator.ports.DiscardSink().emit({...})` returns `None` and satisfies the `EventSink` protocol. Verify it fails
- [ ] 10.6 Green: add `DiscardSink` to `orchestrator/ports.py` and replace `_Discard` in `cli/main.py` and `config/reload.py`. Verify `uv run pytest -q -p no:cacheprovider tests/core/config tests/apps/test_cli_mcp_list.py tests/apps/test_cli_doctor.py` passes
- [ ] 10.7 Red: write a test in `tests/core/config/` that `masker_for(variables)` masks exactly the `env_file_values` (one secret masked, a process-env-only value not masked), matching the old expression. Verify it fails
- [ ] 10.8 Green: add `masker_for` to `config/secrets.py` and replace the 9 copies (`cli/chat.py`, `cli/main.py` ×2, `cli/shared.py` ×2, `config/reload.py`, `orchestrator/conversation.py`, `orchestrator/runner.py`, `orchestrator/runtime.py`). Verify `git grep -n "SecretMasker(.*env_file_values" -- tony` returns only `masker_for`, and that `uv run pytest -q -p no:cacheprovider tests/core/config tests/apps` passes
- [ ] 10.9 Mutation: `uv run mutmut run "tony.core.clock*" "tony.core.guard.audit*" "tony.core.config.secrets*"` with a 3-minute cap. Score above 95%, or justify each survivor

## 11. docs: fix leftovers of the removed desktop UI (TD-6, TD-7)

TD-4 (`docs/diagrams/*.png`) and TD-5 (audio-settings notes under `docs/superpowers/`) are kept as documentation.

- [ ] 11.1 Replace the Flatpak manifest comment «Hardware WebGL for the orb…» with one about QtWebEngine GPU compositing. Keep `--device=dri`. Verify `uv run pytest -q -p no:cacheprovider tests/test_packaging.py tests/test_readme.py` passes
- [ ] 11.2 Search the README for mentions of removed pieces (`voice_level`, `list_devices`, `lock`, «Ajustes», «orbe», `auditToday`, MCP probe at start) and fix any that remain. The header logo images stay. Verify `uv run pytest -q -p no:cacheprovider tests/test_readme.py` passes

## 12. Final verification

- [ ] 12.1 `npm --prefix tony/apps/desktop/web test`, `npm --prefix tony/apps/desktop/web run lint` and `npm --prefix tony/apps/desktop/web run build` pass
- [ ] 12.2 `uv run ruff check` passes
- [ ] 12.3 Run the Python suite in chunks:
  - `uv run pytest -q -p no:cacheprovider tests/apps`
  - `uv run pytest -q -p no:cacheprovider tests/core`
  - `uv run pytest -q -p no:cacheprovider tests/fakes tests/voice tests/test_*.py`
  - All pass, apart from the known unrelated failures `tests/core/voice/test_loader.py::test_build_engines_passes_device_settings_through` and the `test_optional_imports` extras failure if they appear. Report those explicitly.
- [ ] 12.4 With a fresh build, run `uv run pytest -q -p no:cacheprovider -m web tests/apps/desktop/test_web_page.py` (skipped without a display/build). It passes or is skipped, with the reason recorded
- [ ] 12.5 `openspec validate remove-dead-code --strict` passes

## Workflow follow-up

- Archive `core-loop-fluidity` and `mcp-music-device-reliability` before this change, so `openspec/specs/audio-devices` exists for this change's MODIFIED/REMOVED delta. Then archive `simple-chat-ui`, then this change.
- Possible later change: let the page answer `clarification_requested` (a functional gap, out of scope here).
