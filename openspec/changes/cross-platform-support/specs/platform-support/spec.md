# Spec Delta

## Purpose

Defines the platform-dependent primitives Tony relies on so that the same codebase runs natively on Windows 10/11 and on Linux, with Linux behavior unchanged.

## ADDED Requirements

### Requirement: Supported platforms
Tony SHALL run from source with `uv` on Linux and on native Windows 10/11 (x64, CPython 3.12). Every CLI subcommand and the desktop app SHALL import and start on both. Windows is detected as `sys.platform == "win32"`; every other platform SHALL keep the POSIX behavior, producing the same paths, names, argv and environments as before this change.

#### Scenario: CLI starts on Windows
- **WHEN** a user on Windows 11 with Python 3.12 runs `uv run tony --help` after `uv sync`
- **THEN** the command exits 0 and prints the command list, with no `ModuleNotFoundError`

#### Scenario: Linux unchanged
- **WHEN** Tony runs on Linux with `XDG_RUNTIME_DIR=/run/user/1000` and uid 1000
- **THEN** the desktop channel is `/run/user/1000/tony-desktop.sock` and the mpv IPC socket is `/run/user/1000/tony-mpv.sock`

### Requirement: Per-user identifier
Tony SHALL derive a per-user identifier for local IPC names: the numeric uid on POSIX, and on Windows the login name with every character outside `[A-Za-z0-9_-]` replaced by `_`. Tony SHALL NOT query a numeric uid on Windows.

#### Scenario: Windows user with a space
- **WHEN** the Windows login name is `Renzo Ramos`
- **THEN** the identifier is `Renzo_Ramos`

#### Scenario: POSIX user
- **WHEN** the POSIX uid is 1000
- **THEN** the identifier is `1000`

### Requirement: Cross-process lock for tool.json writes
Writes to an agent's `tool.json` SHALL hold an exclusive, non-blocking cross-process lock, retried until a timeout, on both Windows and Linux. A writer that cannot obtain the lock within the timeout SHALL fail with `could not lock <file> within <n> s` and leave `tool.json` unmodified. A lock held by a process that dies SHALL be released by the operating system.

#### Scenario: Concurrent add on Windows
- **WHEN** process A holds the `tool.json` lock on Windows and process B tries to add a server with a 0.2 s timeout
- **THEN** B fails with `could not lock <file> within 0.2 s` and `tool.json` is not modified

#### Scenario: Lock free
- **WHEN** no other process holds the lock
- **THEN** the write succeeds and the lock is released afterwards

### Requirement: Music player IPC endpoint
The music server SHALL control mpv over a per-user local endpoint: on Linux the Unix socket `tony-mpv.sock` under `XDG_RUNTIME_DIR` (fallback `/run/user/<uid>`); on Windows the named pipe `\\.\pipe\tony-mpv-<user-id>`. The JSON IPC protocol, the 5 s request timeout and its error messages SHALL be the same on both. On Windows the endpoint SHALL NOT be deleted before starting mpv.

#### Scenario: Windows endpoint
- **WHEN** the music server starts on Windows for user `Renzo Ramos`
- **THEN** mpv is started with `--input-ipc-server=\\.\pipe\tony-mpv-Renzo_Ramos`

#### Scenario: mpv silent
- **WHEN** mpv accepts the connection but sends no reply within 5 s
- **THEN** the tool fails with `no pude hablar con mpv.`

#### Scenario: mpv missing on Windows
- **WHEN** `mpv` is not on PATH and Viernes asks to play a track
- **THEN** the tool fails with `mpv no está instalado: instala mpv`

### Requirement: Detached mpv process
mpv SHALL be started detached from Tony's process: in a new session on Linux, and on Windows as a detached process in its own process group with no console window, so that closing Tony's terminal does not stop playback mid-command and no window appears.

#### Scenario: Windows spawn
- **WHEN** the music server starts mpv on Windows
- **THEN** the process is created detached, in a new process group, without a console window

### Requirement: yt-dlp lookup
The music server SHALL find `yt-dlp` on PATH first. If absent, it SHALL fall back to `~/.local/bin/yt-dlp` on Linux and `~/.local/bin/yt-dlp.exe` on Windows; if neither exists it SHALL report that yt-dlp is not installed.

#### Scenario: Windows fallback
- **WHEN** `yt-dlp` is not on PATH on Windows and `~/.local/bin/yt-dlp.exe` exists
- **THEN** that file is used

### Requirement: Audio device discovery without PipeWire
When `pw-dump` is not available, including always on Windows, the input and output device list SHALL come from the audio library already used for voice, restricted to the default host API: one input entry per device with input channels and one output entry per device with output channels, flagging the system default input and output. If that library is missing or fails, the list SHALL be empty.

#### Scenario: No PipeWire on Windows
- **WHEN** the desktop asks for the device list on Windows with the `voice` extra installed
- **THEN** the list contains the default-host-API input and output devices, with the system default input and default output flagged

#### Scenario: Voice extra missing
- **WHEN** `pw-dump` is unavailable and the voice extra is not installed
- **THEN** the device list is empty and no error is raised

### Requirement: Home folder for `~`
Wherever Tony expands a leading `~` in a path (guard path conditions, undo pre-images, undo restores), `~` SHALL be the `HOME` variable when it is set, on every platform, so it names the same folder as `${HOME}` in `tool.json`; when `HOME` is unset the operating system's own rule applies. Linux behavior is unchanged.

#### Scenario: HOME set on Windows
- **WHEN** `HOME` is `D:\home` on Windows and the policy holds `path_outside: ["~/notas"]`
- **THEN** a write to `D:\home\notas\a.md` is inside the allowed folder

#### Scenario: HOME unset on Windows
- **WHEN** `HOME` is unset on Windows for user profile `C:\Users\renzo`
- **THEN** `~/notas` is `C:\Users\renzo\notas`

### Requirement: Local time zone for routines
Routines SHALL be scheduled in the system time zone on Windows as on Linux: a valid `TZ` first, then the system setting (the `/etc/localtime` link on Linux, the Windows time zone mapped to its IANA name on Windows), then UTC.

#### Scenario: Windows zone
- **WHEN** `TZ` is unset and Windows is set to Romance Standard Time
- **THEN** routines use the IANA zone `Europe/Paris`

#### Scenario: Unmappable zone
- **WHEN** the Windows zone cannot be mapped
- **THEN** routines use UTC

### Requirement: File privacy on Windows
Files Tony keeps private on Linux with owner-only permissions (undo pre-images, allow-always policy writes) SHALL still be written on Windows; owner-only permission bits are not enforced there and Tony SHALL rely on the per-user profile directory permissions instead. This limitation SHALL be documented in the README.

#### Scenario: Undo pre-image on Windows
- **WHEN** a file write that keeps an undo pre-image runs on Windows
- **THEN** the pre-image is stored and can be restored, without failing on permission calls
