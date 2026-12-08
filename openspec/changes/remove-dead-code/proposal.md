# Proposal

## Why

`simple-chat-ui` reduced the desktop page to a minimal chat, but the code that only fed the removed orb, MCP panel, «Ajustes» overlay (device picker, theme, manual lock) and Edith audit view is still present in the page bridge, the desktop host and the core, and still runs (a 20 Hz `voice_level` stream, an MCP probe at every start, device discovery). A few genuinely dead helpers and duplicated one-liners also remain in the core. The user accepted the new front-end and wants every unused leftover removed now, while the context is fresh.

## What Changes

- **BREAKING (protocol, no remaining sender)**: the core stops publishing `voice_level`; the level meter, its ticker thread and the event builder are deleted.
- **BREAKING (protocol, no remaining sender)**: the `list_devices` and `set_audio_device` commands, the `audio_devices` event, runtime device discovery and hot-switching are deleted. Devices keep coming from `voice.input_device` / `voice.output_device` in `config/tony.yaml` at voice start, with the same matching rules.
- **BREAKING (protocol, no remaining sender)**: the `lock` command, the session's manual lock and the `locked_by_user` auth reason are deleted. Idle relock is unchanged.
- The desktop window no longer runs the start-up MCP status probe and no longer replays `mcp_status` to a freshly loaded page. `mcp_status` itself is still published during tasks and reloads (core-events, mcp-connections).
- The page channel's `auditToday` slot, its presenter and the page-side `auditToday`/`AuditRow` API are deleted. `tony audit` is unchanged.
- Page bridge types keep only the commands the page sends and drop the events the core no longer publishes.
- Dead core code removed: `to_sdk_name`, `ORIGINAL_PHRASE`, `UtteranceAssembler.in_speech`. Duplicates consolidated: the two identical `_stamp` helpers, the three identical discard sinks, the two "truncate with ellipsis" helpers and the nine copies of the masker-from-variables expression.
- `Observable` (one subclass left) is folded into `TrayPresenter`.
- Leftover docs corrected: README device-listing text and the Flatpak manifest's orb comment. The `docs/diagrams/*.png` images and the audio-settings design notes under `docs/superpowers/` are kept as documentation.
- Config compatibility: no key is removed; `desktop.theme` and `voice.input_device` / `voice.output_device` keep being accepted (see design).
- Out of scope: new UI controls (cancel, lock, device picker, clarification answers), the `cancel`, `answer_clarification` and conversation commands (specified, kept), `token_alert` and `task_started` (still consumed), timing benchmark code, `docs/*.html` release notes, logos.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `desktop-app`: "Page event channel" no longer replays `mcp_status`; "MCP status probe at start" is removed.
- `core-events`: "Voice level event" is removed.
- `audio-devices` (introduced by the completed, not yet archived changes `core-loop-fluidity` and `mcp-music-device-reliability`): the three discovery requirements are removed and "Honest device selection" is reduced to configured devices.

## Impact

- Front-end: `web/src/bridge/types.ts`, `bridge/channel.ts` and their tests, `App.test.tsx`, `state/reducer.test.ts`. No dependency, CSS or build-config change (audited: nothing unused).
- Desktop host: `page_bridge.py`, `page_protocol.py`, `app.py`, `presenters/audit.py` (deleted), `presenters/observable.py` (deleted), `presenters/tray.py`, and their tests.
- Core: `events/core_events.py`, `orchestrator/commands.py`, `orchestrator/runtime.py`, `guard/session.py`, `voice/levels.py` (deleted), `voice/engines/devices.py` (deleted), `voice/service.py`, `voice/listener.py`, `voice/speaker.py`, `voice/ports.py`, `voice/engines/sounddevice_io.py`, `voice/utterances.py`, `orchestrator/claude_engine.py`, `orchestrator/waiting_phrases.py`, `automation/store.py`, `memory/actions.py`, `guard/audit.py`, `guard/previews.py`, `config/placeholders.py`, `config/reload.py`, CLI `main.py`, `chat.py`, `shared.py`; their tests and `tests/fakes/voice.py`.
- Docs/packaging: `README.md`, `packaging/io.github.renzoramosdev.Tony.yml` (comment only).
- Archive order: archive `core-loop-fluidity` and `mcp-music-device-reliability` before this change, so `openspec/specs/audio-devices` exists.
