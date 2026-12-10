# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
