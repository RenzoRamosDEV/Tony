# Tasks

## 1. Platform foundation

- [x] 1.1 Add `tony/core/platform.py` with `IS_WINDOWS` and `user_id()` (uid on POSIX, sanitized `getpass.getuser()` on Windows) and verify unit tests cover `Renzo Ramos` → `Renzo_Ramos` and uid `1000` → `1000` with injected values
- [x] 1.2 Make `tool_json_writer._locked` use `msvcrt.locking` on Windows and `fcntl.flock` elsewhere, importing each only on its platform, and verify `python -c "import tony.apps.cli.main"` succeeds on Windows and the lock tests (busy → `could not lock <file> within <n> s`, file unmodified) pass on both OSes

## 2. Desktop

- [x] 2.1 Pass `user_id()` instead of `os.getuid()` to `socket_name` in `tony/apps/desktop/app.py` and verify instance-channel tests assert `tony-desktop-Renzo_Ramos` (Windows) and the unchanged Linux names
- [x] 2.2 Register the global hotkey on Windows as well as X11 (`windows=` flag in `register_hotkey`) and verify hotkey tests cover Windows-registered, X11-registered and Wayland-not-registered

## 3. Music

- [x] 3.1 Return `\\.\pipe\tony-mpv-<user-id>` from `default_socket_path` on Windows (Linux unchanged) and verify `tests/core/music/test_main.py` covers both
- [x] 3.2 Add the injectable connection factory to `MpvBackend` (AF_UNIX on POSIX, named-pipe file with 5 s threaded read timeout on Windows), skip `unlink` on Windows, and verify backend tests (including the silent-mpv timeout → `no pude hablar con mpv.`) pass on both OSes
- [x] 3.3 Use `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP` in `spawn_detached` on Windows and verify a test asserts the Popen kwargs per platform
- [x] 3.4 Make `find_ytdlp` fall back to `~/.local/bin/yt-dlp.exe` on Windows and verify `tests/core/music/test_ytdlp.py` covers both fallbacks

## 4. MCP connectors and config

- [x] 4.1 Resolve bare stdio commands with `shutil.which` on Windows in `stdio_command` (python mapping unchanged) and verify tests cover `npx` → resolved path on Windows, unresolved name kept, and Linux unchanged
- [x] 4.2 Launch isolated connectors with `subprocess.run` on Windows in `isolated_exec.py` (exit code propagated, 127 + message on not found) and verify isolated-exec tests pass on both OSes
- [x] 4.3 Make the isolated base variables platform-dependent (`base_variables(windows)`) and verify isolation tests assert the Windows and Linux sets
- [x] 4.4 Default `HOME` to `Path.home()` in `load_variables` when undefined in env and `config/.env`, and verify the three `${HOME}` resolution scenarios in `tests/core/config/test_secrets.py`

## 5. Voice devices

- [x] 5.1 Fall back to `sounddevice` device listing when `pw-dump` is not on PATH and verify `tests/core/voice/test_devices.py` covers default-host-API filtering, default flags and the missing-library → `()` case

## 6. Tests on both platforms and docs

- [x] 6.1 Install `uv`, run `uv run pytest` on Windows, and mark genuinely POSIX-only tests (permission bits, flock, AF_UNIX, exec) with `skipif(sys.platform == "win32")`, each paired with a Windows or platform-independent test; verify the default suite is green on Windows with no test deleted
- [x] 6.2 Add a "Windows" subsection under "Instalación" in README (prerequisites, `uv sync`/`uv run tony`, `TONY_HOME` in PowerShell, hotkey without X11, `chmod` privacy limitation) and update the hotkey note, and verify `tests/test_readme.py` passes
- [x] 6.3 Run `uv run ruff check .` and verify no lint errors
