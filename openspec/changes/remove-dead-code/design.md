# Design

## Context

- Branch `refactor/dead-code-cleanup`, stacked on `simple-chat-ui` (20/21 tasks, not archived). Motivation: see proposal.md "Why".
- The page now handles only `turn_started`, `token`, `result`, `transcript`, `progress`, `error`, `reply_mode`, `voice_state`, `tool_call`, `needs_confirmation` and `auth` (`web/src/state/reducer.ts`, `onEvent`). Its default branch ignores everything else.
- The page sends only `send_message` (`App.tsx`), `confirm` (`ConfirmationCard.tsx`), `listen`/`stop_listening` (`MicButton.tsx`), `unlock` (`PinOverlay.tsx`) and `set_mode` (`SpeakToggle.tsx`). The host itself adds `listen` (`app.py`, `Summoner`) and `stop` (`bridge.py`).
- The CLI's `ChatPrinter` (`tony/apps/cli/chat.py`) prints only `token`, `progress`, `result` and `error`. It never builds a `CoreRuntime`, so it never sends runtime commands.
- Pending specs: `audio-devices` exists only in the completed, unarchived changes `core-loop-fluidity` and `mcp-music-device-reliability`. `openspec validate --strict` passes, but archive refuses MODIFIED/REMOVED operations on a spec that does not exist yet (see Migration Plan).
- How the evidence was gathered:
  - Serena MCP was not available in this session, so I used targeted grep per symbol and per package, plus an AST reference count over `tony/`, `tests/`, `config/`, `agents/` and `pyproject.toml`.
  - `uv run ruff check --select F401,F811,F841 tony tests` reports no findings.
  - Each CSS class was checked against the TSX sources, including class names built dynamically.
- Rule applied: a symbol is dead when it has no reference outside its own definition and its own tests, **and** no registration path reaches it (typer decorators, MCP native registry, `importlib`/loader by name, `python -m` modules, pydantic validators, Protocol implementations, desktop consumers).

## Inventory

Legend: **Remove** = delete with its own tests. **Fold** = merge into its only user. **Consolidate** = one shared implementation. **Modify** = behaviour change with a spec delta. Task group numbers refer to tasks.md.

### Front-end (`tony/apps/desktop/web/`)

| ID | Item | Location | Evidence | Action | Group |
|---|---|---|---|---|---|
| FE-1 | `auditToday()` page API and `AuditRow` type | `src/bridge/types.ts` (`AuditRow`, `TonyBridge.auditToday`), `src/bridge/channel.ts` (`ChannelObject.auditToday`, `wrap().auditToday`) | Only callers are its tests (`channel.test.ts`) and the `FakeBridge` stub in `App.test.tsx`. The only reader was the Edith audit view, removed in `simple-chat-ui` | Remove | 1 |
| FE-2 | `Command` variants `lock`, `list_devices`, `set_audio_device`, `cancel` | `src/bridge/types.ts` `Command` | No sender in `src/` (grep shows 0 hits outside `types.ts`). Senders were `EdithSection` and `AudioSettingsOverlay`, both removed | Remove from the page type (core keeps `cancel`) | 5, 6 |
| FE-3 | `VoiceLevelEvent`, `AudioDevicesEvent`, `AudioDeviceOption` | `src/bridge/types.ts` | No reference outside `types.ts`. Only the "ignored events" tests build them. The core stops publishing both (CO-1, CO-2) | Remove. Tests send them as unknown events | 4, 5 |
| FE-4 | `"locked_by_user"` in `AuthReason` | `src/bridge/types.ts` | The core stops producing it (CO-3). Tests: `reducer.test.ts`, `App.test.tsx` | Remove | 6 |
| FE-5 | `styles.css` selectors and custom properties | `src/styles.css` | 0 unused. The six classes that look unused are built dynamically (`chat-line-${kind}`, `resize-${edge}`). All 13 custom properties are referenced | No action | — |
| FE-6 | npm dependencies | `package.json` | `dompurify`/`marked` are used by `markdown.ts`. `@types/node` is used by `styles.test.ts` (`node:fs`, `node:path`). `@testing-library/dom` is a peer of `@testing-library/react` 16 | No action | — |
| FE-7 | `tsconfig.json`, `vite.config.ts`, `index.html` | — | No stale option. `dist/` and `*.tsbuildinfo` are gitignored | No action | — |
| FE-8 | Orb/theme/test leftovers (`fakeContext`, `three`, WebGL) | `src/` | 0 hits apart from the negative assertions in `styles.test.ts` | No action | — |

### Desktop host (`tony/apps/desktop/`)

| ID | Item | Location | Evidence | Action | Group |
|---|---|---|---|---|---|
| DH-1 | `PageBridge.auditToday` slot, `PageBridge` `root`/`now` parameters, `app._local_now`, `presenters/audit.py` (`audit_today`, `AuditRow`) | `page_bridge.py`, `app.py`, `presenters/audit.py` | Only consumer is the page API FE-1. `select_lines(local_day_of=…)` stays because `tony audit --today` uses it (`cli/main.py`) | Remove | 1 |
| DH-2 | `EventReplay` replay of `mcp_status` (`_servers`) | `page_protocol.py` | The page reducer ignores `mcp_status`. The replay fed the MCP panel only | Modify (spec `desktop-app` "Page event channel") | 2 |
| DH-3 | `Observable` base class | `presenters/observable.py` | One subclass left (`TrayPresenter`). The other presenters were removed earlier | Fold into `TrayPresenter` (keep `subscribe`) | 9 |
| DH-4 | Kept: `window_controls.py`, `hotkey_spec.py`, `instance_channel.py`, `system/*`, `page_policy.py`, `widgets/*`, `presenters/attention.py`, `presenters/tray.py`, fakes `FakeHotkeys`/`FakeNotifier`/`FakeWebView` | — | Every public symbol has at least one production or behaviour-test consumer | Keep | — |

### Core and CLI (`tony/core/`, `tony/apps/cli/`)

| ID | Item | Location | Evidence | Action | Group |
|---|---|---|---|---|---|
| CO-1 | `voice_level` stream: `voice/levels.py` (whole module), `_LevelTicker` and its wiring, the `meter` parameters of `Listener`/`Speaker`, `Speaker._play_metered` and the `clock` parameter it alone uses, `core_events.voice_level`, `VoiceLevelSource` | `voice/levels.py`, `voice/service.py`, `voice/listener.py`, `voice/speaker.py`, `events/core_events.py` | No consumer: the page reducer ignores it, the CLI has no voice, the tray ignores it. Only the orb read it. Costs a 20 Hz thread and Qt/JSON traffic | Remove (spec `core-events` "Voice level event") | 4 |
| CO-2 | Device discovery and hot-switching: `ListDevices`/`SetAudioDevice`, `runtime._publish_audio_devices`/`_publish_discovered`/`_set_audio_device`/`_track`/`_discovery`/`_fallback_warning`, `core_events.audio_devices`, `voice/engines/devices.py` (whole module), `VoiceService.set_input_device`/`set_output_device`, `Listener.set_device`, `Speaker.set_device`, `AudioInput`/`AudioOutput.set_device` ports, `SoundDevice*.set_device`, `DeviceChoice.matched` | `orchestrator/commands.py`, `orchestrator/runtime.py`, `events/core_events.py`, `voice/*`, `voice/engines/*` | No sender: neither the page, the CLI nor the core sends them. The only sender was the removed «Ajustes» device picker. `devices.py`'s only production importer is `runtime.py` | Remove (spec `audio-devices`). Keep start-up selection (`resolve_device`, folded with `_resolve_device` into one function returning the index) | 5 |
| CO-2b | `save_config` | `config/settings.py` | Only production caller is `_set_audio_device` (CO-2). After CO-2 only its own tests use it | Remove (Tony stops rewriting `config/tony.yaml`) | 5 |
| CO-3 | `Lock` command, runtime `Lock` branch, `EdithSession.lock()`, `"locked_by_user"` auth reason | `orchestrator/commands.py`, `orchestrator/runtime.py`, `guard/session.py`, `events/core_events.py` | Only sender was the removed `EdithSection`. No spec requirement names it. `_clear_expiry` stays because it is also used by `cancel`/idle relock | Remove | 6 |
| CO-4 | Start-up MCP probe: `runtime._probe`, `_status_publisher`, `_DiscardSink`, its `McpManager` import | `orchestrator/runtime.py` | Its `mcp_status` events go only to the page, which ignores them, and to the tray, which ignores them. `mcp_status` from `runner.py`/`config/reload.py` is unaffected | Remove (spec `desktop-app` "MCP status probe at start") | 3 |
| CO-5 | `to_sdk_name` | `orchestrator/claude_engine.py` | 0 production refs. Only the round-trip test uses it as an oracle for `from_sdk_name`. `build_options` builds wildcard names inline | Remove. The test asserts `from_sdk_name` against literals | 8 |
| CO-6 | `ORIGINAL_PHRASE` | `orchestrator/waiting_phrases.py` | 0 production refs. Same string as `WAITING_PHRASES[0]` | Remove. The test keeps the literal assertion on `WAITING_PHRASES` | 8 |
| CO-7 | `UtteranceAssembler.in_speech` | `voice/utterances.py` | 0 production refs. Only `test_utterances.py` uses it | Remove | 8 |
| CO-8 | `_stamp` defined twice (byte-identical) | `automation/store.py`, `memory/actions.py` | Same body: `moment.astimezone(UTC).isoformat(timespec="microseconds")` | Consolidate into `utc_stamp` in new `tony/core/clock.py` | 10 |
| CO-9 | Three identical null sinks (`_Discard`, `_Discard`, `_DiscardSink`) | `cli/main.py`, `config/reload.py`, `orchestrator/runtime.py` | Same single `emit(...) -> None` method each. The runtime copy goes with CO-4 | Consolidate into `DiscardSink` next to the `EventSink` port (`orchestrator/ports.py`) | 10 |
| CO-10 | Truncate-with-ellipsis implemented twice | `guard/audit.py` (`args_preview`), `guard/previews.py` (`_capped`) | Same `text[:N] + ELLIPSIS` logic. Only the limit differs | Consolidate into `capped(text, limit)` in `guard/audit.py` | 10 |
| CO-11 | `SecretMasker(variables.env_file_values.values())` repeated | `cli/chat.py`, `cli/main.py` (×2), `cli/shared.py` (×2), `config/reload.py`, `orchestrator/conversation.py`, `orchestrator/runner.py`, `orchestrator/runtime.py` | The same expression in 9 places | Consolidate into `masker_for(variables)` in `config/secrets.py` | 10 |

### Tests, docs and packaging

| ID | Item | Location | Evidence | Action | Group |
|---|---|---|---|---|---|
| TD-1 | Tests that only exercise removed code | `tests/apps/desktop/presenters/test_audit.py`, `tests/core/voice/test_levels.py`, `tests/core/voice/test_service_levels.py`, `tests/core/voice/test_devices.py`, `tests/core/orchestrator/test_runtime_discovery.py`, plus the matching cases in `test_page_bridge.py`, `test_page_protocol.py`, `test_core_events.py`, `test_commands.py`, `test_runtime.py`, `test_runtime_voice.py`, `test_session.py`, `test_listener.py`, `test_speaker.py`, `tests/voice/test_sounddevice_io.py`, `test_settings.py` (`save_config`), `test_claude_options.py`, `test_waiting_phrases.py`, `test_utterances.py` | Each one targets a symbol listed above | Remove with the code (same group) | 1–8 |
| TD-2 | Fake level meter and `set_device` on the voice fakes | `tests/fakes/voice.py` | Users disappear with CO-1/CO-2 | Remove | 4, 5 |
| TD-3 | `test_mcp_down_at_start_reaches_the_page_and_delegation_still_works` | `tests/apps/desktop/test_desktop_e2e.py` | Relies on the start-up probe (CO-4) | Rewrite: a down server is reported by `mcp_status` during the delegated task and delegation still works | 3 |
| TD-4 | Unreferenced diagram images | `docs/diagrams/*.png` (8 files, including `orb-states.png`) | `git grep` finds 0 references. The README uses Mermaid | Kept: documentation (user decision) | — |
| TD-5 | Design notes for the removed audio settings overlay | `docs/superpowers/plans/2026-11-06-audio-settings-and-persistent-unlock.md`, `docs/superpowers/specs/2026-11-06-audio-settings-and-persistent-unlock-design.md` | They describe the device picker and lock UI removed by `simple-chat-ui` and this change | Kept: documentation (user decision) | — |
| TD-6 | README device listing text | `README.md`: the Windows bullet «Los dispositivos de audio se listan…» and the paragraph «Los dispositivos de entrada/salida que se listan…» (PipeWire, `pw-dump`, fallback warnings) | Describes CO-2 | Rewrite: devices come from `voice.input_device`/`voice.output_device` at start, same matching, missing names fall back to the default | 11 |
| TD-7 | Flatpak manifest comment «Hardware WebGL for the orb…» | `packaging/io.github.renzoramosdev.Tony.yml` | Mentions the orb. `--device=dri` itself is required by `flatpak-packaging` and still gives QtWebEngine GPU compositing | Comment only | 11 |

### Deliberately kept

| Item | Reason |
|---|---|
| `cancel` command (core) | Required by `desktop-app` "Cancel command" and `voice-conversation`. It has no page sender today. Only the page type drops it |
| `answer_clarification`, `list_conversations`, `resume_conversation`, `delete_conversation` | Specified by completed changes (`clarification-and-evidence`, `phase1-conversations-doctor-policy`). The page cannot answer a clarification: that is a functional gap, not dead code (follow-up) |
| `mcp_status`, `token_alert`, `task_started` events | Required by `core-events` "Task event types", `mcp-connections`, `config-reload`, `subagents`. `task_started` drives the tray. The `token_alert` log event feeds the task log |
| TS `TaskStartedEvent`, `TokenAlertEvent`, `McpStatusEvent` | Still published by the core. They document the wire format behind the "Page ignores events it does not show" tests |
| `VoiceService.wait_silent` | Synchronisation seam used by 7 test modules (including the `-m voice` latency benchmark). Removing it needs an equivalent test helper, with no gain |
| `RoutineStore.runs()` | Assertion helper used about 25 times in the routine tests |
| `voice/timing.py` report helpers (`summarise`, `format_report`, `LoopLagSampler`, …) | Back the `voice-latency-metrics` benchmark (`tests/voice/test_latency.py`, marker `voice`) |
| `read_audit` vs `recovery/tasks._events` | They behave differently (strict count of malformed lines vs streaming with `errors="replace"`) |
| JSONL append in `guard/audit.py` vs `logging/task_log.py` | Only the final write line is shared. task_log masks and wraps the event first, so a helper would save one line |
| Inline `astimezone(UTC).isoformat()` in `core_events`, `task_log`, `history` | A stdlib one-liner in three different formats/contexts. The audit `…Z` format is deliberately different |
| `resolve_home`, `platform.expanduser`, `load_variables` HOME default | Three different purposes, not duplicates |
| pydantic validators, typer commands, `tony.core.music.__main__`, engine modules loaded by `importlib`, Protocol ports | Reached through registration, not imports |
| `docs/*.html` (release notes), `docs/assets/logo*.png` | Historical notes and branding. They describe no current behaviour |
| `docs/diagrams/*.png`, audio-settings notes under `docs/superpowers/` (TD-4, TD-5) | Kept: documentation. The user wants code cleaned and documentation kept |
| Flatpak `--device=dri` | Required by `flatpak-packaging`. Still used for QtWebEngine GPU compositing |

## Goals / Non-Goals

**Goals:**
- Delete every item in the inventory marked Remove/Fold/Consolidate/Modify. Each group becomes one atomic Conventional Commit and leaves the suite green.
- Keep every remaining public behaviour, CLI command, config key and specified event.

**Non-Goals:**
- New controls (cancel, lock, device picker, clarification answer) and timing/benchmark refactors.
- Consolidating near-duplicates whose behaviour differs (see "Deliberately kept").

## Decisions

1. **Remove protocol pieces that have no sender, even though they are cheap to keep.**
   - Applies to the `voice_level` stream, device discovery/selection and `lock`.
   - Reason: all three have runtime cost or side effects: a 20 Hz thread, `pw-dump` subprocesses, and `save_config` rewriting the user's `config/tony.yaml`.
   - Alternative rejected: "keep for a future UI", which `simple-chat-ui` chose for devices. Git history keeps them, and a future UI would be its own change with its own spec.
2. **Device selection survives only as configuration.**
   - `voice.input_device`/`voice.output_device` are read once at voice start through `resolve_device`, with the same matching rules (kind, exact match, then case-insensitive and trimmed).
   - `DeviceChoice.matched` loses its last reader, so `resolve_device` returns the index and absorbs the `_resolve_device` wrapper.
3. **Stop replaying `mcp_status` and stop the start-up probe as two separate commits.**
   - The replay change is page-facing and tiny. The probe removal changes start-up I/O, so it stays easy to revert on its own.
4. **Narrow the page's `Command` type to what the page sends.**
   - The page is the only TypeScript producer, so an unused variant only invites accidental use.
   - Event interfaces stay while the core still publishes the event (wire documentation).
5. **Consolidation homes.**
   - `utc_stamp` goes in a new `tony/core/clock.py`. The two users live in unrelated packages (`automation`, `memory`), so a neutral module avoids a cross-package dependency.
   - `DiscardSink` goes next to the `EventSink` port it implements.
   - `capped` goes in `guard/audit.py`, which already owns `ELLIPSIS` and is imported by `previews.py`.
   - `masker_for` goes in `config/secrets.py`, beside `load_variables`. It imports `SecretMasker` from `config/placeholders.py`. There is no cycle: today neither module imports the other.
6. **Fold `Observable` into `TrayPresenter`.** With one subclass, the base class is an unneeded abstraction. `subscribe` and the change notification stay on `TrayPresenter`, and `system/tray.py` is unchanged.
7. **TDD shape.**
   - Behaviour removals start with a failing test that proves the absence: the gate rejects the command, no event is published, the slot or attribute does not exist.
   - Consolidations start with a failing test of the shared helper that pins both original behaviours (boundary values at `limit-1`, `limit`, `limit+1`, and a golden stamp).
   - Pure deletions of code together with its own tests are grouped and end with the narrow test subset.

### Config key decisions

| Key | Consumer after this change | Decision |
|---|---|---|
| `desktop.theme` | None (the page theme lived in local storage, and Python never read it) | Keep accepting it silently: the schema forbids unknown keys, so removing it would break existing `config/tony.yaml` files, including the repository's own. Add a one-line code comment marking it as accepted for compatibility and unused. No spec change: `tony-config` still accepts it |
| `voice.input_device`, `voice.output_device` | Voice engine loader at start (`resolve_device`) | Keep, unchanged |
| `desktop.hotkey`, `desktop.tray` | `app.py` | Keep |
| policy `limits.token_alert` | Task supervisor | Keep |

Side effect: removing `save_config` means Tony never rewrites `config/tony.yaml`. Before, choosing a device dumped every default key into the file.

## Risks / Trade-offs

- [The audio-devices delta targets a spec that is not archived yet] → Archive order: `core-loop-fluidity` and `mcp-music-device-reliability` first. `openspec validate --strict` already passes, and archive prints the dependency.
- [MCP outages are now discovered only at the first task] → `tony doctor` and `tony mcp list` still probe on demand. A task that hits a down server still gets `mcp_status` `up: false` and an error in the chat.
- [A stale built page (`dist/`) might still send `lock`/`list_devices`] → The gate rejects them with an `error` event naming the command type. No crash. Rebuilding `dist/` removes the senders.
- [Hidden dynamic users] → Every candidate was checked against registration paths. Each group runs `ruff`, `tsc` (`npm run lint`) and the narrow pytest subset, so a dangling import fails fast.
- [Low memory] → Python tests run in narrow subsets per group and in chunks at the end. Mutation runs are scoped to the modified modules and capped at 3 minutes.

## Migration Plan

- Code-only. Ship by merging and rebuilding `dist/` (`npm --prefix tony/apps/desktop/web ci && npm --prefix tony/apps/desktop/web run build`).
- User configs: nothing to do. All keys stay accepted.
- Rollback: revert the group's commit. Each group is independent, except that groups 5 and 6 also touch `types.ts` lines next to group 4's.
- Archive: archive `core-loop-fluidity` and `mcp-music-device-reliability` first, then `simple-chat-ui`, then this change.
