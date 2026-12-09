from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from tony.core.config.secrets import Variables
from tony.core.google.client import GoogleClient, MissingClient, client_from
from tony.core.google.files import GoogleFiles
from tony.core.google.ports import EndpointUnreachable
from tony.core.google.status import GoogleStatus, inspect

GOOGLE_SERVERS = ("google-calendar", "gmail", "gdrive")


class _Offline:
    """Endpoint that never leaves the machine, so `inspect` judges the files alone."""

    def token(self, form: Mapping[str, str]) -> dict[str, Any]:
        raise EndpointUnreachable()

    def revoke(self, token: str) -> None:
        raise EndpointUnreachable()


# Offline, files that pass every local check can only end as "unverified".
_LOCALLY_USABLE = "unverified"


def _local_status(files: GoogleFiles, client: GoogleClient | MissingClient) -> GoogleStatus:
    return inspect(files, client, _Offline())


def locally_usable(files: GoogleFiles, client: GoogleClient | MissingClient) -> bool:
    return _local_status(files, client).state == _LOCALLY_USABLE


def credentials_precondition(variables: Variables) -> str | None:
    status = _local_status(
        GoogleFiles.under_home(Path(variables.values["HOME"])), client_from(variables)
    )
    if status.state == _LOCALLY_USABLE:
        return None
    problem = status.problem if status.state == "invalid" else status.state
    return f"Google credentials are not usable ({problem}); run `tony google connect`"


def google_preconditions() -> dict[str, Callable[[Variables], str | None]]:
    return dict.fromkeys(GOOGLE_SERVERS, credentials_precondition)
