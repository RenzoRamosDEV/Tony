# agent-definitions Specification

## Purpose
Defines how an agent is declared on disk (`agents/<name>/agent.md` and `agents/<name>/tool/tool.json`) and how Tony validates those files before any agent runs.

## Requirements

### Requirement: Agent file structure
An agent SHALL be declared by `agents/<name>/agent.md`, consisting of a YAML frontmatter block delimited by `---` lines followed by a Markdown body. The body SHALL be the agent's system prompt and MUST NOT be empty.

#### Scenario: Valid agent file is loaded
- **WHEN** `agents/viernes/agent.md` has valid frontmatter and a non-empty body
- **THEN** the loaded agent exposes the frontmatter fields and the body as its system prompt

#### Scenario: Missing frontmatter
- **WHEN** `agent.md` does not start with a `---` delimited YAML block
- **THEN** loading fails with an error naming the file

#### Scenario: Empty body
- **WHEN** the frontmatter is valid but the body is empty or whitespace only
- **THEN** loading fails with an error naming the file

### Requirement: Agent frontmatter schema
The frontmatter SHALL contain these required fields: `name` (string equal to the agent folder name), `role` (`front`, `worker` or `guard`), `model` (a model alias), `persona` (`language`: string, `tone`: string) and `voice` (`tts`: `kokoro/<voice>` or a comma-separated Kokoro voice blend `kokoro/<voice>,<voice>...`, each voice matching `[a-z]{2}_[a-z0-9]+`), plus the optional field `description` (non-empty string). Unknown fields at any level MUST be rejected.

#### Scenario: Name differs from folder
- **WHEN** `agents/viernes/agent.md` declares `name: friday`
- **THEN** loading fails with an error naming the file and the field `name`

#### Scenario: Invalid role
- **WHEN** the frontmatter declares `role: helper`
- **THEN** loading fails with an error naming the file and the field `role`

#### Scenario: Unknown field
- **WHEN** the frontmatter contains `max_steps: 20`
- **THEN** loading fails with an error naming the file and the field `max_steps`

#### Scenario: Missing required nested field
- **WHEN** `persona` omits `tone`
- **THEN** loading fails with an error naming the file and the field `persona.tone`

#### Scenario: Malformed voice
- **WHEN** `voice.tts` is `em_alex` (no `kokoro/` prefix), `kokoro/` (empty voice), `kokoro/ef_dora,` (empty blend element) or `kokoro/ef dora` (space)
- **THEN** loading fails with an error naming the file and the field `voice.tts`

#### Scenario: Voice blend accepted
- **WHEN** `voice.tts` is `kokoro/ef_dora,bf_emma`
- **THEN** loading succeeds and the agent's voice is the blend of `ef_dora` and `bf_emma`

#### Scenario: Model alias not configured
- **WHEN** `model` is `claude-opus` and that alias is not present in the configured `models`
- **THEN** loading fails with an error naming the file and the field `model`

#### Scenario: Optional description
- **WHEN** the frontmatter adds `description: Resume textos largos`
- **THEN** loading succeeds and the agent exposes that description

#### Scenario: Empty description
- **WHEN** the frontmatter declares `description: ""`
- **THEN** loading fails with an error naming the file and the field `description`

### Requirement: Tool declaration schema
Each agent whose role is not `guard` SHALL have `agents/<name>/tool/tool.json` with `mcpServers` (map of server name to a stdio entry `{command, args?, env?, cwd?}` or an HTTP entry `{url, headers?}`) and `native` (list of native tool names, default `[]`). Each server entry MUST define exactly one of `command` or `url`; unknown keys MUST be rejected. `cwd` applies only to stdio entries. Server names MUST match `^[A-Za-z0-9]+([-_][A-Za-z0-9]+)*$`.

#### Scenario: Stdio and HTTP servers accepted
- **WHEN** `tool.json` declares `{"mcpServers": {"filesystem": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem", "${HOME}/notas"]}, "remote": {"url": "https://example.test/mcp", "headers": {"Authorization": "Bearer ${REMOTE_TOKEN}"}}}}`
- **THEN** loading succeeds with one stdio server, one HTTP server and `native` equal to `[]`

#### Scenario: Stdio working directory accepted
- **WHEN** a stdio entry declares `"cwd": "${HOME}/.config/tony/google/gmail"`
- **THEN** loading succeeds and the loaded entry keeps `cwd` unresolved as `${HOME}/.config/tony/google/gmail`

#### Scenario: Working directory on an HTTP entry
- **WHEN** an HTTP entry declares `cwd`
- **THEN** loading fails with an error naming the file and the field `mcpServers.<server>`

#### Scenario: Both command and url
- **WHEN** a server entry defines both `command` and `url`
- **THEN** loading fails with an error naming the file and the field `mcpServers.<server>`

#### Scenario: Neither command nor url
- **WHEN** a server entry defines neither `command` nor `url`
- **THEN** loading fails with an error naming the file and the field `mcpServers.<server>`

#### Scenario: Invalid JSON
- **WHEN** `tool.json` is not valid JSON
- **THEN** loading fails with an error naming the file

#### Scenario: Missing tool.json
- **WHEN** a `worker` or `front` agent folder has no `tool/tool.json`
- **THEN** loading fails with an error naming the expected file path

#### Scenario: Server name with a dot or double underscore
- **WHEN** `tool.json` declares a server named `my.server` or `my__server`
- **THEN** loading fails with an error naming the file and the field `mcpServers.<server>`

#### Scenario: Server name boundaries
- **WHEN** `tool.json` declares servers named `brave_search`, `gh-1` and `a`
- **THEN** loading succeeds, and a server named `-x`, `x-` or the empty string is rejected naming the file

### Requirement: Permissions are not declared in tool.json
The keys `allow` and `confirm` MUST be rejected at any depth of `tool.json`, with an error that names the file and the key and states that permissions belong to `agents/edith/policy.yaml`.

#### Scenario: Top-level confirm list
- **WHEN** `tool.json` contains `"confirm": ["filesystem.write_file"]`
- **THEN** loading fails with an error naming the file, the key `confirm`, and `agents/edith/policy.yaml`

#### Scenario: Nested allow key
- **WHEN** a server entry contains `"allow": ["read_file"]`
- **THEN** loading fails with an error naming the file, the key `mcpServers.<server>.allow`, and `agents/edith/policy.yaml`

### Requirement: Bundled Viernes agent
The repository SHALL ship `agents/viernes/` with `role: worker`, `model: claude-sonnet`, Spanish persona with tone `cercano, ágil y pragmático; humor sutil solo en el resumen`, voice `kokoro/ef_dora`, a system prompt instructing it to solve the structured task with its tools, to answer with the structured result and never to address the user outside `resumen`, and a `tool.json` declaring the filesystem MCP server and the natives `read_skill` and `run_subagent`.

#### Scenario: Bundled agent validates
- **WHEN** the bundled `agents/viernes/` is loaded with the default configuration
- **THEN** loading succeeds and the agent's role is `worker`, its model alias is `claude-sonnet` and its voice is `kokoro/ef_dora`

#### Scenario: Viernes persona
- **WHEN** the bundled `agents/viernes/agent.md` is loaded
- **THEN** its persona tone is `cercano, ágil y pragmático; humor sutil solo en el resumen`

#### Scenario: Viernes natives
- **WHEN** the bundled `agents/viernes/tool/tool.json` is loaded
- **THEN** its `native` is `["read_skill", "run_subagent"]` and its catalog identifies them as `tony.read_skill` and `tony.run_subagent`

### Requirement: Guard agent has no tools
An agent with role `guard` MUST NOT have a `tool/` folder; loading one that has it SHALL fail with an error naming `agents/<name>/tool/` and stating that a guard agent has no tools. A valid guard agent SHALL load with no MCP servers and no native tools.

#### Scenario: Guard with tool folder rejected
- **WHEN** `agents/edith/agent.md` declares `role: guard` and `agents/edith/tool/` exists
- **THEN** loading fails with an error naming `agents/edith/tool/`

#### Scenario: Guard without tool folder loads
- **WHEN** `agents/edith/agent.md` declares `role: guard` and there is no `agents/edith/tool/`
- **THEN** loading succeeds with no MCP servers and no native tools

### Requirement: Bundled Jarvis agent
The repository SHALL ship `agents/jarvis/` with `role: front`, `model: claude-haiku`, persona `language: es` and tone `formal, irónico, mayordomo británico; se dirige al usuario como «señor»`, voice `kokoro/em_alex`, a system prompt for conversing and delegating tasks, and a `tool.json` with no MCP servers and no native tools.

#### Scenario: Bundled Jarvis validates
- **WHEN** `agents/jarvis/` is loaded with the default configuration
- **THEN** loading succeeds with role `front`, model alias `claude-haiku`, voice `kokoro/em_alex`, no MCP servers and no native tools

#### Scenario: Jarvis prompt covers delegation
- **WHEN** the bundled Jarvis system prompt is read
- **THEN** it names the tools `delegate`, `remember` and `set_reply_mode` and instructs to address the user as «señor»

### Requirement: Bundled Google servers use Tony-managed credentials
The bundled Viernes `tool.json` SHALL declare `google-calendar` (`@cocal/google-calendar-mcp@2.8.1`), `gmail` (`@gongrzhe/server-gmail-autoauth-mcp@1.1.11`) and `gdrive` (`@isaacphi/mcp-gdrive@0.2.0`), all pinned, reading only files under `${HOME}/.config/tony/google/` and the client from `${GOOGLE_CLIENT_ID}` / `${GOOGLE_CLIENT_SECRET}`; `google-calendar` SHALL run with `cwd` `${HOME}/.config/tony/google/calendar` and `gmail` with `cwd` `${HOME}/.config/tony/google/gmail`.

#### Scenario: Calendar wiring
- **WHEN** the bundled `agents/viernes/tool/tool.json` is loaded
- **THEN** `google-calendar.env` is exactly `{"GOOGLE_OAUTH_CREDENTIALS": "${HOME}/.config/tony/google/oauth-client.json", "GOOGLE_CALENDAR_MCP_TOKEN_PATH": "${HOME}/.config/tony/google/calendar/tokens.json"}` and `google-calendar.cwd` is `${HOME}/.config/tony/google/calendar`

#### Scenario: Gmail wiring
- **WHEN** the bundled `agents/viernes/tool/tool.json` is loaded
- **THEN** `gmail.env` is exactly `{"GMAIL_OAUTH_PATH": "${HOME}/.config/tony/google/oauth-client.json", "GMAIL_CREDENTIALS_PATH": "${HOME}/.config/tony/google/gmail/credentials.json"}` and `gmail.cwd` is `${HOME}/.config/tony/google/gmail`

#### Scenario: Drive wiring
- **WHEN** the bundled `agents/viernes/tool/tool.json` is loaded
- **THEN** `gdrive.args` is `["-y", "@isaacphi/mcp-gdrive@0.2.0"]` and `gdrive.env` is exactly `{"GDRIVE_CREDS_DIR": "${HOME}/.config/tony/google/gdrive", "CLIENT_ID": "${GOOGLE_CLIENT_ID}", "CLIENT_SECRET": "${GOOGLE_CLIENT_SECRET}"}`

#### Scenario: No old per-server paths or variables
- **WHEN** the bundled Viernes `tool.json` is read
- **THEN** it contains neither `GDRIVE_CLIENT_ID`, `GDRIVE_CLIENT_SECRET`, `.gmail-mcp`, `google-calendar-credentials.json` nor `gdrive-mcp`

#### Scenario: Every Google package pinned
- **WHEN** the bundled Viernes `tool.json` is read
- **THEN** each of the three Google package arguments ends with `@<version>`
