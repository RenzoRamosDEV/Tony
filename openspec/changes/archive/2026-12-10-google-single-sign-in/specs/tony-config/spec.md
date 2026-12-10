# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Google client variables documented
`config/.env.example` SHALL document `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` as the one Google OAuth desktop client used by `tony google connect` and the Google MCP servers, and SHALL NOT mention `GDRIVE_CLIENT_ID` or `GDRIVE_CLIENT_SECRET`.

#### Scenario: Example env file
- **WHEN** `config/.env.example` is read
- **THEN** it contains commented `GOOGLE_CLIENT_ID=` and `GOOGLE_CLIENT_SECRET=` lines and no `GDRIVE_CLIENT_` variable
