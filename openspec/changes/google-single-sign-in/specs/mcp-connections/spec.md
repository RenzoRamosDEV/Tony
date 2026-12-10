# Spec Delta

## ADDED Requirements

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
