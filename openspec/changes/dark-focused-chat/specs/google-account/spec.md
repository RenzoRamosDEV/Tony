# Spec Delta

## MODIFIED Requirements

### Requirement: Combined Google scopes
A connect attempt SHALL request exactly `openid`, `profile` and these scopes, each prefixed with `https://www.googleapis.com/auth/`: `calendar`, `gmail.modify`, `gmail.settings.basic`, `drive.readonly`, `spreadsheets`. They SHALL map to services as: `calendar` → `calendar`; `gmail` → `gmail.modify`, `gmail.settings.basic`; `drive` → `drive.readonly`, `spreadsheets`. `openid` and `profile` belong to no service and SHALL never be reported as missing.

#### Scenario: Requested scopes
- **WHEN** the authorization request is built
- **THEN** its `scope` parameter contains exactly `openid`, `profile` and the five service scopes, space separated, and no other scope

#### Scenario: Service mapping
- **WHEN** the granted scopes are `https://www.googleapis.com/auth/calendar https://www.googleapis.com/auth/drive.readonly`
- **THEN** `calendar` is missing nothing, `gmail` is missing `gmail.modify` and `gmail.settings.basic`, and `drive` is missing `spreadsheets`

#### Scenario: Identity scopes not reported
- **WHEN** the granted scopes contain the five service scopes but neither `openid` nor `https://www.googleapis.com/auth/userinfo.profile`
- **THEN** the missing-scopes report is empty

### Requirement: Google disconnection
Disconnect SHALL delete the Tony-written files that exist, `connection.json` first, then `oauth-client.json`, the three token files and `profile.json`, attempting each independently and reporting each one it cannot delete, and SHALL NOT touch any other file. With revocation requested it SHALL first send a string refresh token to `https://oauth2.googleapis.com/revoke`; a failed revocation SHALL be reported and the local files SHALL still be deleted.

#### Scenario: Local disconnect
- **WHEN** Tony is connected with a stored profile and disconnect runs without revocation
- **THEN** the five Tony-written credential files and `profile.json` no longer exist, no request is sent, and `~/.gmail-mcp/credentials.json` is unchanged if present

#### Scenario: Revoke
- **WHEN** disconnect runs with revocation and the revoke endpoint answers 200
- **THEN** the refresh token was posted to the revoke endpoint and the five files no longer exist

#### Scenario: Revoke fails
- **WHEN** disconnect runs with revocation and the revoke endpoint cannot be reached
- **THEN** the revocation failure is reported and the five files no longer exist

#### Scenario: Revoke answer truncated or stalled
- **WHEN** the revoke endpoint closes before the announced body ends, or stalls while sending an error body past the timeout
- **THEN** the endpoint is treated as unreachable, the revocation failure is reported and the files are still deleted

#### Scenario: One file cannot be deleted
- **WHEN** one Tony-written file cannot be deleted
- **THEN** `connection.json` and every other file are deleted and that file is reported as not deleted

#### Scenario: Profile file only
- **WHEN** only `profile.json` exists and disconnect runs
- **THEN** `profile.json` is deleted and reported as removed

#### Scenario: Nothing to disconnect
- **WHEN** none of the Tony-written files exist
- **THEN** disconnect reports that Tony was not connected and changes nothing

## ADDED Requirements

### Requirement: Google profile from the id_token
After a successful exchange Tony SHALL read `name` and `picture` from the payload of the `id_token` in the token response, decoding it as base64url JSON without verifying its signature (it comes directly from Google's token endpoint over TLS). A missing, malformed or non-string claim SHALL be treated as absent, and a missing or malformed `id_token` SHALL NOT fail the connection.

#### Scenario: Claims read
- **WHEN** the token response has an `id_token` whose payload holds `name: "Ada Prueba"` and `picture: "https://lh3.googleusercontent.com/a/x"`
- **THEN** the profile name is `Ada Prueba` and the picture URL is used for the download

#### Scenario: No id_token
- **WHEN** the token response has no `id_token`
- **THEN** the attempt still ends connected and no profile name or picture is stored

#### Scenario: Malformed id_token
- **WHEN** the `id_token` has fewer than three parts, invalid base64url, a non-object payload, or a `name` that is a number
- **THEN** the attempt still ends connected and each unusable claim is treated as absent

### Requirement: Google profile picture download
The picture SHALL be downloaded once per connect with a single HTTPS GET to a host equal to or ending in `.googleusercontent.com`, without following redirects, with a timeout of at most 5 seconds, accepting only a 200 response of type `image/png`, `image/jpeg` or `image/webp` of at most 1 MiB. Any other case SHALL store no picture and SHALL NOT fail the connection.

#### Scenario: Picture stored
- **WHEN** the picture URL is `https://lh3.googleusercontent.com/a/x` and it answers 200 `image/png` with 20 KiB
- **THEN** the stored profile holds that image

#### Scenario: Disallowed URL
- **WHEN** the picture URL uses `http`, or its host is `example.com` or `googleusercontent.com.evil.test`
- **THEN** no request is sent and no picture is stored

#### Scenario: Too large, wrong type, redirect or timeout
- **WHEN** the download returns more than 1 MiB, type `text/html`, a 302 redirect, or does not finish within the timeout
- **THEN** no picture is stored and the attempt still ends connected

### Requirement: Google profile file
A successful connect SHALL replace `<HOME>/.config/tony/google/profile.json` with `{name, picture}`, where `name` is the claim or `null` and `picture` is a `data:<type>;base64,` URL or `null`, written atomically and owner-only like the credential files. It SHALL hold no token, email, subject id or remote URL. Status and server start checks SHALL NOT depend on it.

#### Scenario: Profile written
- **WHEN** a connect succeeds with name `Ada Prueba` and a stored PNG
- **THEN** `profile.json` holds `"name": "Ada Prueba"` and a `picture` starting with `data:image/png;base64,`

#### Scenario: Reconnect without picture replaces the old one
- **WHEN** `profile.json` holds a picture and a new connect succeeds whose download fails
- **THEN** `profile.json` holds the new name and `"picture": null`

#### Scenario: Status ignores the profile
- **WHEN** Tony is connected and `profile.json` is missing or malformed
- **THEN** status and the Google server start checks report the same result as with a valid profile
