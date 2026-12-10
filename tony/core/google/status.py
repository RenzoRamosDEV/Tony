from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from tony.core.google.client import GoogleClient, MissingClient
from tony.core.google.files import GoogleFiles
from tony.core.google.ports import EndpointUnreachable, TokenEndpoint, TokenEndpointError
from tony.core.google.scopes import missing_by_service


@dataclass(frozen=True)
class GoogleStatus:
    state: str
    lacking: tuple[str, ...] = ()
    problem: str | None = None
    connected_at: str | None = None
    missing_scopes: dict[str, list[str]] = field(default_factory=dict)
    strays: tuple[Path, ...] = ()

    @property
    def healthy(self) -> bool:
        return self.state == "valid" and not self.missing_scopes and not self.strays


@dataclass(frozen=True)
class Disconnected:
    removed: tuple[Path, ...]
    revoke_failed: bool
    failed: tuple[Path, ...] = ()


def inspect(
    files: GoogleFiles, client: GoogleClient | MissingClient, endpoint: TokenEndpoint
) -> GoogleStatus:
    """Connection health from Tony's files, confirmed by one refresh whose result is dropped."""
    strays = tuple(files.strays())
    tokens = {service: files.read_token(service) for service in files.token_files}
    lacking = tuple(s for s, t in tokens.items() if not (t and t.get("refresh_token")))
    if lacking:
        return GoogleStatus("not_connected", lacking=lacking, strays=strays)
    connection = files.read_connection()
    if connection is None:
        return GoogleStatus("incomplete", strays=strays)
    known = GoogleStatus(
        "valid",
        connected_at=connection.connected_at,
        missing_scopes=missing_by_service(connection.scopes),
        strays=strays,
    )
    if isinstance(client, MissingClient):
        return replace(known, state="not_configured", problem=client.detail)
    if client.fingerprint != connection.client_fingerprint:
        return replace(known, state="client_changed")
    problem = _problem(files.read_client_file(), client, tokens)
    if problem:
        return replace(known, state="invalid", problem=problem)
    form = {
        "grant_type": "refresh_token",
        "refresh_token": tokens["gmail"]["refresh_token"],  # type: ignore[index]
        "client_id": client.id,
        "client_secret": client.secret,
    }
    try:
        response = endpoint.token(form)
    except TokenEndpointError as error:
        return replace(known, state="expired" if error.code == "invalid_grant" else "unverified")
    except EndpointUnreachable:
        return replace(known, state="unverified")
    if (
        not isinstance(response, dict)
        or not isinstance(response.get("access_token"), str)
        or not response["access_token"]
    ):
        return replace(known, state="unverified")
    return known


def _problem(
    client_file: dict[str, Any] | None,
    client: GoogleClient,
    tokens: dict[str, dict[str, Any] | None],
) -> str | None:
    installed = (client_file or {}).get("installed")
    if not isinstance(installed, dict) or any(
        not isinstance(installed.get(field), str)
        or not installed[field]
        or installed[field] != expected
        for field, expected in (("client_id", client.id), ("client_secret", client.secret))
    ):
        return "client_file"
    calendar, gmail, drive = (tokens[s] or {} for s in ("calendar", "gmail", "drive"))
    if not _text(calendar.get("access_token")):
        return "calendar_access_token"
    expiry = drive.get("expiry_date")
    if not isinstance(expiry, int) or isinstance(expiry, bool):
        return "drive_expiry_date"
    refresh = [token["refresh_token"] for token in (calendar, gmail, drive)]
    if not all(_text(value) for value in refresh):
        return "refresh_token"
    if len(set(refresh)) > 1:
        return "refresh_token_mismatch"
    return None


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value)


def disconnect(files: GoogleFiles, endpoint: TokenEndpoint, *, revoke: bool) -> Disconnected:
    revoke_failed = False
    refresh = next(
        (
            t["refresh_token"]
            for s in files.token_files
            if (t := files.read_token(s)) and _text(t.get("refresh_token"))
        ),
        None,
    )
    if revoke and refresh:
        try:
            endpoint.revoke(refresh)
        except (TokenEndpointError, EndpointUnreachable):
            revoke_failed = True
    removal = files.remove()
    return Disconnected(removed=removal.removed, revoke_failed=revoke_failed, failed=removal.failed)
