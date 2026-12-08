# Proposal

## Why

Tony was built and packaged for Linux only (Flatpak, KDE, PipeWire, `XDG_RUNTIME_DIR`, Unix sockets). On native Windows 10/11 it does not even start: `tony/apps/cli/main.py` imports `tony.core.loader.tool_json_writer`, which does `import fcntl` at module load, and the desktop app calls `os.getuid()`. The same codebase must run natively on Windows 10/11 (x64, CPython 3.12) and on Linux, with no behavior regression on Linux.

## What Changes

- Platform detection is `sys.platform == "win32"`; every other platform keeps today's POSIX code path byte-for-byte.
- The `tool.json` writer lock uses `msvcrt.locking` on Windows and `fcntl.flock` elsewhere; neither module is imported on the other platform, so `tony` starts on both. Timeout and message are unchanged.
- A single per-user identifier helper replaces `os.getuid()` call sites: numeric uid on POSIX, sanitized `getpass.getuser()` on Windows.
- Desktop single-instance channel on Windows is `tony-desktop-<user-id>` (a per-user Qt named pipe); Linux names unchanged.
- Music server on Windows talks to mpv over the named pipe `\\.\pipe\tony-mpv-<user-id>`, spawns mpv detached without a console, and looks for `yt-dlp.exe`; Linux unchanged.
- Isolated MCP connectors on Windows are launched as a child process (Windows has no process-replacing `exec`) with the same exit code 127 on launch failure; the isolated base environment on Windows adds the variables Windows processes need (`SYSTEMROOT`, `PATHEXT`, `USERPROFILE`, …).
- Bare stdio commands such as `npx` resolve to their real executable (`npx.cmd`) on Windows.
- `${HOME}` resolves to the user's profile directory when `HOME` is defined neither in the environment nor in `config/.env` (all platforms; an explicit `HOME` always wins).
- The global hotkey is also registered on Windows (still only on X11 under Linux).
- Audio device listing falls back to `sounddevice` when `pw-dump` is unavailable (always the case on Windows).
- Routines find the local time zone on Windows: two Windows-only dependencies (`tzdata` for the IANA database, `tzlocal` to map the Windows zone to its IANA name).
- Tests pass on both platforms; POSIX-only assertions are skipped on Windows and paired with a Windows or platform-independent test.
- README gains a Windows installation subsection.
- Out of scope: macOS verification, a Windows installer/package, Flatpak changes, CI, custom Windows ACLs (the `chmod` privacy calls stay and are a documented no-op on Windows), WSL-specific behavior, new runtime dependencies on Linux.

## Capabilities

### New Capabilities
- `platform-support`: the platform-dependent primitives Tony relies on — per-user identity, cross-process file lock, music player IPC endpoint and detached spawn, yt-dlp lookup, audio device discovery without PipeWire, and the guarantee that every entry point imports and runs on Windows and Linux.

### Modified Capabilities
- `desktop-integration`: the single-instance channel name on Windows, and the global hotkey requirement extends from "X11 only" to "X11 or Windows".
- `mcp-connections`: stdio launch on Windows (command resolution, isolated launch without `exec`, Windows base environment).
- `tony-config`: `HOME` defaults to the user's profile directory for placeholder resolution when undefined.

## Impact

- Code: `tony/core/loader/tool_json_writer.py`, `tony/apps/desktop/app.py`, `tony/apps/desktop/instance_channel.py`, `tony/apps/desktop/hotkey_spec.py`, `tony/core/music/__main__.py`, `tony/core/music/mpv.py`, `tony/core/music/ytdlp.py`, `tony/core/mcp/isolated_exec.py`, `tony/core/mcp/isolation.py`, `tony/core/mcp/manager.py`, `tony/core/config/secrets.py`, `tony/core/voice/engines/devices.py`, and a new small platform helper module.
- Tests: the suites for those modules gain platform-parametrized cases; POSIX-only tests get `skipif(sys.platform == "win32")`.
- Docs: README "Instalación" section.
- Dependencies: `tzdata` and `tzlocal`, both with `sys_platform == 'win32'` markers, so Linux installs and the Flatpak are unchanged. No network change, no change to `policy.yaml`, no change to Flatpak packaging. No permission, confirmation or PIN is granted or bypassed.
