# tony-config Specification

## Purpose
Defines Tony's global configuration in `config/tony.yaml`, its defaults and model aliases, and how secrets from `config/.env` are kept out of everything except MCP server processes and connections.

## Requirements

### Requirement: Configuration schema and defaults
`config/tony.yaml` SHALL accept `front`, `worker`, `guard` (agent folder names), `reply_mode` (`auto|voice|text|both`), `models` (alias to model id), `voice` (`stt`, `vad`, `tts_default`) and `desktop` (`hotkey`, `tray`, `theme`). Missing keys or a missing file SHALL take the defaults; unknown keys MUST be rejected.

#### Scenario: Missing file uses defaults
- **WHEN** `config/tony.yaml` does not exist
- **THEN** the configuration is `front: jarvis`, `worker: viernes`, `guard: edith`, `reply_mode: auto`, `models: {claude-haiku: claude-haiku-5-5, claude-sonnet: claude-sonnet-5-5}`, `voice: {stt: faster-whisper/small, vad: silero, tts_default: kokoro/em_alex}`, `desktop: {hotkey: "Super+J", tray: true, theme: system}`

#### Scenario: Partial file merges with defaults
- **WHEN** `config/tony.yaml` contains only `reply_mode: text`
- **THEN** `reply_mode` is `text` and every other key has its default value

#### Scenario: Invalid reply mode
- **WHEN** `reply_mode` is `loud`
- **THEN** loading fails with an error naming `config/tony.yaml` and the field `reply_mode`

#### Scenario: Unknown key
- **WHEN** `config/tony.yaml` contains `engine: litellm`
- **THEN** loading fails with an error naming `config/tony.yaml` and the field `engine`

### Requirement: Model alias resolution
Agents SHALL reference models only by alias; the alias SHALL be resolved to a model id through `models` when the agent runs.

#### Scenario: Default alias resolves
- **WHEN** an agent with `model: claude-sonnet` runs with default configuration
- **THEN** the model id used is `claude-sonnet-5-5`

### Requirement: Secrets source
Placeholder variables SHALL be read from `config/.env` and the process environment, the process environment taking precedence. A secret SHALL be any non-empty value defined in `config/.env`, plus the value of any placeholder variable whose name matches `(?i)(token|key|secret|password|passwd|authorization|pin)`. Other process variables (e.g. `HOME`) MUST NOT be treated as secrets. `config/.env` MUST NOT be required to exist for offline runs.

#### Scenario: Missing env file
- **WHEN** `config/.env` does not exist and no placeholder needs a missing variable
- **THEN** configuration loads without error

#### Scenario: Env file values are secrets
- **WHEN** `config/.env` defines `GITHUB_TOKEN=s3cr3t` and `NOTAS_DIR=/srv/notas`
- **THEN** both `s3cr3t` and `/srv/notas` are secrets

#### Scenario: Secret-looking process variable
- **WHEN** `API_KEY=k3y` comes only from the process environment and a server uses `${API_KEY}`
- **THEN** `k3y` is a secret

#### Scenario: Ordinary process variable
- **WHEN** `HOME=/home/renzo` comes only from the process environment and a server uses `${HOME}`
- **THEN** `/home/renzo` is not a secret

### Requirement: Placeholder resolution at MCP start
`${VAR}` placeholders in `tool.json` `command`, `args`, `env`, `cwd`, `url` and `headers` SHALL be resolved only when the MCP server is started. A placeholder whose variable is undefined SHALL make only that server fail to start, with an error naming the server and the variable but not any value.

#### Scenario: Placeholder resolved for the server only
- **WHEN** `tool.json` declares `"env": {"TOKEN": "${GITHUB_TOKEN}"}` and `config/.env` defines `GITHUB_TOKEN=s3cr3t`
- **THEN** the server process receives `TOKEN=s3cr3t` and the loaded agent definition still contains `${GITHUB_TOKEN}`

#### Scenario: Working directory resolved at start
- **WHEN** a stdio server declares `"cwd": "${HOME}/.config/tony/google/gmail"` and `HOME=/home/renzo`
- **THEN** the server process is started in `/home/renzo/.config/tony/google/gmail` and the loaded agent definition still contains `${HOME}`

#### Scenario: Undefined variable
- **WHEN** a server references `${MISSING_VAR}` and the variable is not defined
- **THEN** that server is reported as failed with a message naming `MISSING_VAR` and the other servers still start

### Requirement: Secrets never leak
No agent prompt, tool result returned to an agent, task log line, audit line or CLI output SHALL contain a secret value; every occurrence of a secret MUST be replaced by `***` before it leaves the core. Values that are not secrets SHALL be left unchanged.

#### Scenario: Tool echoes a secret
- **WHEN** a tool result contains the value `s3cr3t` of `GITHUB_TOKEN` defined in `config/.env`
- **THEN** the result passed to the agent and the `tool_result` log event contain `***` instead of `s3cr3t`

#### Scenario: Home path resolved but not masked
- **WHEN** `tool.json` declares `"args": ["${HOME}/notas"]`, `HOME=/home/renzo` comes only from the process environment, and a tool result contains `/home/renzo/notas/a.md`
- **THEN** the server receives the argument `/home/renzo/notas`, and the result passed to the agent and the `tool_result` log event contain `/home/renzo/notas/a.md` unmasked

#### Scenario: Env value masked even when unused
- **WHEN** `config/.env` defines `GITHUB_TOKEN=s3cr3t`, no server uses `${GITHUB_TOKEN}`, and a tool result contains `s3cr3t`
- **THEN** the result passed to the agent contains `***` instead of `s3cr3t`

### Requirement: Google client variables documented
`config/.env.example` SHALL document `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` as the one Google OAuth desktop client used by `tony google connect` and the Google MCP servers, and SHALL NOT mention `GDRIVE_CLIENT_ID` or `GDRIVE_CLIENT_SECRET`.

#### Scenario: Example env file
- **WHEN** `config/.env.example` is read
- **THEN** it contains commented `GOOGLE_CLIENT_ID=` and `GOOGLE_CLIENT_SECRET=` lines and no `GDRIVE_CLIENT_` variable
