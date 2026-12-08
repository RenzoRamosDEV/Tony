# Spec Delta

## ADDED Requirements

### Requirement: Stdio command resolution on Windows
On Windows, a stdio server `command` that is a bare name SHALL be resolved through PATH and PATHEXT before launch, so wrapper scripts such as `npx` (`npx.cmd`) start. A bare `python` or `python3` SHALL keep running with Tony's own interpreter on every platform. Linux launch commands SHALL be unchanged.

#### Scenario: npx on Windows
- **WHEN** an agent declares a stdio server with `"command": "npx"` on Windows and Node is installed
- **THEN** the server starts and its tools are listed

#### Scenario: Bare python
- **WHEN** a server declares `"command": "python"`
- **THEN** it is launched with Tony's own interpreter on both platforms

### Requirement: Isolated connector launch on Windows
On Windows, where a process cannot replace itself, an isolated stdio connector SHALL run as a child of the isolation launcher with exactly the isolated environment, inheriting its standard streams, and the launcher SHALL exit with the child's exit code. A command that cannot be found or launched SHALL print `tony: cannot launch '<command>': <reason>` to stderr and exit 127, as on Linux.

#### Scenario: Isolated connector not found on Windows
- **WHEN** a connector with `isolation` declares command `nope`, absent from the isolated PATH, on Windows
- **THEN** the launcher prints `tony: cannot launch 'nope': <reason>` to stderr and exits 127, and only that server is marked down

#### Scenario: Exit code propagated
- **WHEN** an isolated connector exits with code 3 on Windows
- **THEN** the launcher exits with code 3

### Requirement: Isolated base environment on Windows
On Windows the host variables an isolated connector always inherits, when present, SHALL be `PATH`, `PATHEXT`, `SYSTEMROOT`, `SYSTEMDRIVE`, `WINDIR`, `COMSPEC`, `TEMP`, `TMP`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, `HOME`, `LANG` and `LC_ALL`, because Windows processes need them to start. On Linux the set SHALL stay `PATH`, `HOME`, `LANG`, `LC_ALL`.

#### Scenario: SYSTEMROOT kept on Windows
- **WHEN** an isolated connector with an empty `env_allow` starts on Windows
- **THEN** its environment contains the host `SYSTEMROOT` and `PATHEXT` and no non-listed host variable such as `USERNAME`

#### Scenario: Linux set unchanged
- **WHEN** an isolated connector with an empty `env_allow` starts on Linux
- **THEN** the only inherited host variables are `PATH`, `HOME`, `LANG` and `LC_ALL`
