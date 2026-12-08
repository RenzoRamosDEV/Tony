# Spec Delta

## MODIFIED Requirements

### Requirement: Single instance
Only one desktop app SHALL run per user. A new `tony` (no subcommand) SHALL ask the running instance to show and raise its window and exit 0. The channel SHALL be a local socket accessible only to the user and SHALL accept only the messages `show` and `focus`; any other message SHALL be ignored. On Windows the channel SHALL be the per-user local endpoint named `tony-desktop-<user-id>`.

#### Scenario: Second launch
- **WHEN** the app is running hidden and the user runs `tony`
- **THEN** the running window is shown and raised, and the second process exits 0 without opening a window

#### Scenario: Unknown message
- **WHEN** a local client sends `record` to the running instance
- **THEN** nothing happens and the instance keeps running

#### Scenario: Stale socket
- **WHEN** a previous instance crashed leaving its socket behind and the user runs `tony`
- **THEN** the new process starts the app and serves the channel

#### Scenario: Second launch on Windows
- **WHEN** the app is running on Windows for user `Renzo Ramos` and the user runs `tony --focus`
- **THEN** the second process sends `focus` over `tony-desktop-Renzo_Ramos` and exits 0 without opening a second window

### Requirement: Global hotkey on X11
When `XDG_SESSION_TYPE` is `x11`, or when running on Windows, the app SHALL register `desktop.hotkey` (default `Super+J`) as a global hotkey that acts like `tony --focus`. On any other Linux session type no hotkey SHALL be registered. An invalid hotkey SHALL publish an `error` naming `desktop.hotkey` and the app SHALL keep working.

#### Scenario: X11 session
- **WHEN** the app starts with `XDG_SESSION_TYPE=x11` and the user presses Super+J
- **THEN** the window is raised and listening starts

#### Scenario: Wayland session
- **WHEN** the app starts with `XDG_SESSION_TYPE=wayland`
- **THEN** no global hotkey is registered

#### Scenario: Windows session
- **WHEN** the app starts on Windows, where `XDG_SESSION_TYPE` is unset, and the user presses Super+J
- **THEN** the window is raised and listening starts

#### Scenario: Hotkey syntax
- **WHEN** `desktop.hotkey` is `Ctrl+Alt+Space`, `Super+F2` or `Super+`
- **THEN** the first two are accepted and `Super+` is rejected naming `desktop.hotkey`
