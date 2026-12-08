# Spec Delta

## ADDED Requirements

### Requirement: HOME default for placeholders
When `HOME` is defined neither in the process environment nor in `config/.env`, the variables available to placeholder resolution SHALL include `HOME` set to the current user's home directory. An explicitly defined `HOME`, from the environment or from `config/.env`, SHALL always win.

#### Scenario: HOME unset on Windows
- **WHEN** `HOME` is unset, `config/.env` does not define it and the user profile is `C:\Users\renzo`
- **THEN** `${HOME}/notas` resolves to `C:\Users\renzo/notas`

#### Scenario: HOME in the environment
- **WHEN** the environment defines `HOME=D:\home`
- **THEN** `${HOME}` resolves to `D:\home`

#### Scenario: HOME only in config/.env
- **WHEN** `HOME` is unset in the environment and `config/.env` defines `HOME=E:\tony-home`
- **THEN** `${HOME}` resolves to `E:\tony-home`
