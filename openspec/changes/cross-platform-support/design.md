# Design

## Context

Platform assumptions found at commit `17a7024`:

- `tony/core/loader/tool_json_writer.py:1` imports `fcntl`; `_locked` (lines 67–85) uses `fcntl.flock(LOCK_EX | LOCK_NB)` in a poll loop. `tony/apps/cli/main.py:58` imports the module at load, so the whole CLI fails on Windows.
- `tony/apps/desktop/app.py:179` calls `socket_name(environ, os.getuid())`; `instance_channel.socket_name` falls back to `tony-desktop-{uid}` when `XDG_RUNTIME_DIR` is unset. `QLocalServer`/`QLocalSocket` already map a bare name to a per-user named pipe on Windows.
- `tony/core/music/__main__.py:14` builds `/run/user/{os.getuid()}`; `mpv.py` spawns with `start_new_session=True`, `unlink`s the socket path and connects with `socket.AF_UNIX` (absent in Windows CPython).
- `tony/core/mcp/isolated_exec.py` uses `os.execvpe`; on Windows that spawns a new process and exits the parent immediately, so the MCP client sees its server die.
- `tony/core/mcp/isolation.py:10` `BASE_VARIABLES = ("PATH", "HOME", "LANG", "LC_ALL")`; Node and Python fail to start on Windows without `SYSTEMROOT`.
- `tony/core/config/secrets.py:24-27` merges `config/.env` and `os.environ`; Windows usually has no `HOME`, so every `${HOME}` connector in `agents/viernes/tool/tool.json` fails with an undefined variable.
- `tony/apps/desktop/hotkey_spec.py:67` registers the hotkey only for `XDG_SESSION_TYPE=x11`.
- `tony/core/voice/engines/devices.py` shells out to `pw-dump` and returns `()` on error.
- `chmod`/`0o600` calls in `memory/undo.py` and `guard/allow_always.py` do not fail on Windows (they are effectively no-ops for privacy).

## Goals / Non-Goals

**Goals:**
- Every entry point imports and runs on Windows 10/11 and Linux.
- Linux produces exactly the same paths, names, argv and environment as before.
- Platform branches are small, injectable and unit-testable on either OS.

**Non-Goals:**
- macOS verification, Windows installer, Flatpak changes, CI, Windows ACLs, WSL specifics, new dependencies on Linux.

## Decisions

1. **One platform module.** Add `tony/core/platform.py` with `IS_WINDOWS = sys.platform == "win32"` and `user_id(*, windows: bool = IS_WINDOWS, getuid=..., getuser=getpass.getuser) -> str`. Call sites take a `windows: bool` parameter defaulting to `IS_WINDOWS`, so tests exercise both branches on any OS without monkeypatching `sys.platform`. Alternative (scattered `sys.platform` checks) rejected: untestable and repetitive.
2. **Lock: stdlib per platform.** A tiny `_try_lock(handle)` / `_unlock(handle)` pair chosen at import: `fcntl.flock` on POSIX; on Windows `msvcrt.locking(fd, LK_NBLCK, 1)` at offset 0 after `seek(0)`, mapping its `OSError` to the same "busy" outcome as `BlockingIOError`. Imports happen inside the platform branch. Rejected `filelock` package: a new dependency for ~10 lines. The lock file is opened `"a"`; on Windows locking 1 byte beyond EOF is allowed, so an empty file works. The OS releases both lock kinds when the process dies.
3. **Local IPC names.** `socket_name(environ, user)` keeps its logic; the caller passes `user_id()` instead of `os.getuid()`. On Windows `XDG_RUNTIME_DIR` is unset, giving `tony-desktop-<user-id>`. On Linux `user_id()` returns `str(os.getuid())`, so the fallback string is unchanged.
4. **mpv over a named pipe.** `default_socket_path` returns `Path(r"\\.\pipe\tony-mpv-<user-id>")` on Windows. `MpvBackend` gains an injectable `connect` factory returning a small connection object with `sendall`/`recv`/`close`/`settimeout`: on POSIX it is today's `AF_UNIX` socket; on Windows it opens the pipe with `open(path, "r+b", buffering=0)` and runs reads on a worker thread joined with the 5 s timeout, raising `TimeoutError` (an `OSError`, so existing error mapping to `no pude hablar con mpv.` holds). The `unlink` is skipped on Windows. On Windows `spawn_detached` uses `creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP`; a detached process has no console, so no window appears (`CREATE_NO_WINDOW` is not combined because it is mutually exclusive with `DETACHED_PROCESS`).
5. **Isolated launch.** `isolated_exec.main` keeps `os.execvpe` on POSIX. On Windows: resolve with `shutil.which(command, path=env.get("PATH"))`; if `None`, print the existing message with reason `not found` and return 127; else `subprocess.run([resolved, *args], env=environment).returncode`, catching `OSError` → 127. Stdin/stdout/stderr are inherited by default. Still stdlib-only.
6. **Base variables** become a function `base_variables(windows: bool)` returning the Linux tuple or the Windows tuple listed in the spec.
7. **Command resolution.** The pinned MCP SDK (`mcp==2.3.0`) already resolves stdio commands on Windows (`mcp/client/stdio.py` calls `get_windows_executable_command`, which tries `shutil.which` and then `.cmd`, `.bat`, `.exe`, `.ps1`). Tony does not duplicate it: `stdio_command` keeps only the bare-python mapping, and a Windows-only manager test launches a server through a bare-named `.cmd` wrapper so an SDK regression is caught. Isolated connectors resolve inside the launcher against the isolated `PATH` (decision 5).
8. **HOME default.** In `load_variables`, after the merge, `values.setdefault("HOME", str(Path.home()))`. Not added to `env_file_values` or secrets. Applies on all OSes; on Linux `HOME` is always set, so nothing changes.
8b. **`~` follows `HOME`.** Windows' `os.path.expanduser` ignores `HOME` (Python ≥ 3.8 uses `USERPROFILE`), so with `HOME` set (Git Bash sets it) a policy's `~/notas` and a connector's `${HOME}/notas` would name different folders. `platform.expand_user(path)` replaces a leading `~`, `~/` or `~\` with `HOME` when set and otherwise defers to `os.path.expanduser`; the guard's path conditions and both undo stores use it. On POSIX it is equivalent to `expanduser`.
8c. **Explicit UTF-8.** Agent, skill, subagent, `tool.json` and `tony.yaml` reads now pass `encoding="utf-8"`; Windows' default code page (cp1252) garbled the Spanish prompts. `tool.json` is written with `newline="\n"` so Windows does not turn it into CRLF.
8d. **Routine time zone on Windows.** `zoneinfo` needs an IANA database Windows lacks, and there is no `/etc/localtime`; without them every routine fails (`unknown timezone 'UTC'`) or would run on UTC. Two Windows-only dependencies (`tzdata`, `tzlocal`, marker `sys_platform == 'win32'`) fix it: `local_zone_name` keeps `TZ` first, then on Windows maps the system zone with `tzlocal.get_localzone_name()`, then UTC. Rejected: hand-maintaining the CLDR Windows→IANA table.
9. **Hotkey.** `register_hotkey(..., windows=IS_WINDOWS)` proceeds when `windows or XDG_SESSION_TYPE == "x11"`.
10. **Devices.** `list_devices(query=..., fallback=_sounddevice_devices, has_pw_dump=lambda: shutil.which("pw-dump") is not None)`. If `pw-dump` is missing, use the fallback: `sounddevice.query_devices()`, keep devices whose `hostapi == sounddevice.default.hostapi`, emit input/output entries by channel counts, default flags from `sounddevice.default.device` indices. Any exception → `()`.
11. **Tests.** Pure-logic tests use the injected `windows=` flags on both OSes. Tests that need real POSIX primitives (Unix permission bits, `flock` across processes, AF_UNIX fake mpv, `exec`) get `pytest.mark.skipif(sys.platform == "win32", ...)`; real Windows counterparts (msvcrt lock across processes, named pipe fake mpv where practical, isolated launch exit code) get `skipif(sys.platform != "win32")`.

## Risks / Trade-offs

- [Named-pipe reads cannot use a socket timeout] → worker-thread read with join timeout; a stuck read leaks one daemon thread until mpv closes the pipe. Acceptable for a 5 s error path.
- [Windows `Path.home()` style `C:\Users\x` mixed with `/` in `${HOME}/notas`] → Windows APIs and Node accept mixed separators.
- [mpv on Windows may not be detected by `shutil.which` if installed outside PATH] → existing "instala mpv" error and `tony doctor` cover it; README documents winget/scoop.
- [Tests not runnable on Windows in this machine without `uv`] → install `uv` to run the suite on Windows; Linux non-regression relies on the platform-injected tests plus the unchanged POSIX branches.
- [`chmod` privacy is a no-op on Windows] → documented limitation; user profile ACLs apply.
