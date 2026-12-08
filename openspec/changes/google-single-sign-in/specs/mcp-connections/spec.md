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
