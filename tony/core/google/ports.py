from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class Callback:
    code: str | None = None
    error: str | None = None


class CallbackListener(Protocol):
    def bind(self, host: str) -> int: ...

    def wait(self, state: str, timeout: float) -> Callback | None: ...

    def close(self) -> None: ...


class TokenEndpointError(Exception):
    """Google answered with a failure; only its `error` code is kept, never the body."""

    def __init__(self, code: str | None = None) -> None:
        super().__init__(code or "token endpoint error")
        self.code = code


class EndpointUnreachable(Exception):
    pass


class TokenEndpoint(Protocol):
    def token(self, form: Mapping[str, str]) -> dict[str, Any]: ...

    def revoke(self, token: str) -> None: ...


BrowserOpener = Callable[[str], bool]
# (url, limit) -> (content type, body of at most limit + 1 bytes), or None when unavailable.
PictureDownloader = Callable[[str, int], tuple[str, bytes] | None]


@dataclass(frozen=True)
class GooglePorts:
    listener: Callable[[], CallbackListener]
    browser: BrowserOpener
    endpoint: TokenEndpoint
    pictures: PictureDownloader
