# mcp-connections Specification

## Purpose
Defines how Tony connects the MCP servers an agent declares, isolates failures between servers, and names the resulting tools.

## Requirements

### Requirement: Supported transports
Tony SHALL connect stdio servers (launched from `command`, `args`, `env`) and streamable-HTTP servers (`url`, `headers`) declared in an agent's `tool.json`, and list each server's tools.

#### Scenario: Stdio server tools listed
- **WHEN** an agent declares a stdio filesystem server exposing `list_directory` and `read_file`
- **THEN** the agent's tool catalog contains `filesystem.list_directory` and `filesystem.read_file`

#### Scenario: HTTP server tools listed
- **WHEN** an agent declares a streamable-HTTP server named `remote` exposing `ping`
- **THEN** the agent's tool catalog contains `remote.ping`

### Requirement: Connect timeout per server
Each server connection, including its initialization handshake and tool listing, SHALL be bounded by a 30 second timeout (configurable per manager), applied independently per server.

#### Scenario: Server hangs on connect
- **WHEN** a server does not finish initializing within 30 seconds
- **THEN** that server is marked down with a timeout reason and the remaining servers are unaffected

### Requirement: Failure isolation
A server that fails to connect SHALL be marked down, logged to the task log as an `error` event and to stderr with the server name and reason, and skipped; the tools of the other servers SHALL remain available and the task SHALL continue.

#### Scenario: MCP down at start
- **WHEN** `tool.json` declares a stdio server whose command does not exist, alongside a working filesystem server
- **THEN** the broken server is marked down, an `error` event naming it is written to the task log and stderr, the filesystem tools are callable, and the run continues to completion

### Requirement: Background reconnect of failed servers
A server marked down because its connection failed or timed out SHALL be retried in the background up to 3 times, after delays of 5, 15 and 30 seconds (injectable), stopping at the first success. Each real status transition SHALL be published through the status callback exactly once (a repeated identical failure reason is not republished); after the last failed attempt the server SHALL stay down with the last reason. A server that is up SHALL NOT be retried, and pending retries SHALL be cancelled when the manager exits, leaving no running tasks.

#### Scenario: Server recovers after a failed start
- **WHEN** a server fails on its first connection attempt and succeeds on a retry
- **THEN** it is published down and then up, its tools join the catalog, and no further retries run

#### Scenario: Server never recovers
- **WHEN** every attempt fails
- **THEN** exactly 3 retries run, and the server stays down with the last failure reason

#### Scenario: Shutdown during backoff
- **WHEN** the manager exits while a retry is waiting
- **THEN** the retry is cancelled and no task remains

### Requirement: Tool identifiers
MCP tools SHALL be identified as `<server>.<tool>` and native tools as `tony.<name>`. Server names `tony` MUST be rejected to avoid collisions. Tony SHALL provide exactly the native tools `read_skill` and `run_subagent`, bound to the calling agent at each run.

#### Scenario: Native tool id
- **WHEN** Tony provides a native tool named `now` and an agent's `tool.json` declares `"native": ["now"]`
- **THEN** the catalog identifies that tool as `tony.now`

#### Scenario: Reserved server name
- **WHEN** `tool.json` declares a server named `tony`
- **THEN** loading fails with an error naming the file and the field `mcpServers.tony`

#### Scenario: Unknown native tool
- **WHEN** `native` lists a name Tony does not provide
- **THEN** loading fails with an error naming the file and the field `native`

#### Scenario: Production natives
- **WHEN** the production native tool names are listed
- **THEN** they are exactly `read_skill` and `run_subagent`

#### Scenario: Natives bound per agent
- **WHEN** Viernes and its subagent `resumidor` both declare `read_skill` and each calls it with a skill name of its own folder
- **THEN** each receives the body from its own `skills/` folder

### Requirement: Connections are closed
All server connections opened for a task SHALL be closed when the task finishes, fails or times out, and no stdio server process SHALL outlive the task.

#### Scenario: Process cleanup after task
- **WHEN** a task using a stdio server finishes
- **THEN** the server process has exited

### Requirement: Masked server stderr log
The standard error of each stdio MCP server SHALL be appended to `logs/mcp/<server>.log` line by line after replacing every secret value known to the task with `***`; non-secret text SHALL be written unchanged. All output written before the server exits SHALL reach the file by the time the task's connections are closed.

#### Scenario: Server echoes a secret on stderr
- **WHEN** `config/.env` defines `GITHUB_TOKEN=s3cr3t`, a stdio server receives it through `env` and writes `auth with s3cr3t` to stderr
- **THEN** `logs/mcp/<server>.log` contains `auth with ***` and not `s3cr3t`

#### Scenario: Ordinary stderr kept
- **WHEN** a stdio server writes `listening on /home/renzo/notas` to stderr and `HOME` comes only from the process environment
- **THEN** the log contains that line unchanged

### Requirement: Server status published
Each connection attempt SHALL publish one `mcp_status` event with the agent name, the server name, `up` and, when down, the masked reason.

#### Scenario: Down server status
- **WHEN** a stdio server's command does not exist
- **THEN** an `mcp_status` event with `up: false` and a reason naming the failure is published, and the other servers' events have `up: true`

### Requirement: Stdio working directory
A stdio server that declares `cwd` SHALL be launched with that resolved directory as its working directory, both with and without connector isolation; a server without `cwd` SHALL keep inheriting Tony's working directory. A `cwd` that does not exist SHALL make only that server fail to connect, reported like any other connection failure.

#### Scenario: Declared working directory
- **WHEN** a stdio server declares a `cwd` that exists and its process reports its working directory
- **THEN** the reported directory is the resolved `cwd`

#### Scenario: Isolated server keeps its working directory
- **WHEN** a stdio server with `isolation` declares an existing `cwd`
- **THEN** the server process runs in that `cwd` with the isolated environment

#### Scenario: Missing working directory
- **WHEN** a stdio server declares a `cwd` that does not exist, alongside a working filesystem server
- **THEN** that server is marked down with a reason naming the server, and the filesystem tools stay callable

### Requirement: Google servers need usable credentials
Before starting `google-calendar`, `gmail` or `gdrive`, Tony SHALL check, without contacting Google, that `connection.json` exists and the Tony-managed Google files are well-formed and valid. Otherwise it SHALL NOT start that server and SHALL mark it down with the fixed reason `Google credentials are not usable (<problem>); run \`tony google connect\``, containing no file content. Each retry SHALL check again.

#### Scenario: Interrupted reconnect
- **WHEN** a reconnect wrote new tokens but failed before writing `connection.json`
- **THEN** none of the three Google servers is started, each is marked down with problem `incomplete`, and no server log file is created

#### Scenario: Malformed credential file
- **WHEN** a Google token file holds malformed JSON
- **THEN** the Google servers are not started and the reason names no fragment of the file
