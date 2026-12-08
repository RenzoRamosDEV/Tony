import base64
import random
import threading
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any

from tony.core.google.ports import Callback, GooglePorts

DEFAULT_CALLBACK = Callback(code="fake-code")


class FakeListener:
    """Loopback listener whose callback is scripted; optionally blocks until `gate` is set."""

    def __init__(
        self,
        callback: Callback | None = DEFAULT_CALLBACK,
        *,
        port: int = 53682,
        gate: threading.Event | None = None,
    ) -> None:
        self.callback = callback
        self.port = port
        self.gate = gate
        self.bound_host: str | None = None
        self.states: list[str] = []
        self.timeouts: list[float] = []
        self.closed = False
        self.waiting = threading.Event()

    def bind(self, host: str) -> int:
        self.bound_host = host
        return self.port

    def wait(self, state: str, timeout: float) -> Callback | None:
        self.states.append(state)
        self.timeouts.append(timeout)
        self.waiting.set()
        if self.gate is not None:
            self.gate.wait()
        return self.callback

    def close(self) -> None:
        self.closed = True


class FakeBrowser:
    def __init__(self, *, opens: bool = True) -> None:
        self.opens = opens
        self.urls: list[str] = []

    def __call__(self, url: str) -> bool:
        self.urls.append(url)
        return self.opens


class FakeTokenEndpoint:
    """Answers token requests from a script of responses or exceptions, recording each form."""

    def __init__(
        self,
        responses: list[dict[str, Any] | Exception] | None = None,
        *,
        revoke_error: Exception | None = None,
    ) -> None:
        self.responses = list(responses or [])
        self.revoke_error = revoke_error
        self.forms: list[dict[str, str]] = []
        self.revoked: list[str] = []

    def token(self, form: Mapping[str, str]) -> dict[str, Any]:
        self.forms.append(dict(form))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def revoke(self, token: str) -> None:
        self.revoked.append(token)
        if self.revoke_error is not None:
            raise self.revoke_error


def fixed_clock(moment: datetime) -> Callable[[], datetime]:
    return lambda: moment


def seeded_tokens(seed: int) -> Callable[[int], str]:
    """Deterministic stand-in for `secrets.token_urlsafe`."""
    source = random.Random(seed)

    def token(nbytes: int) -> str:
        return base64.urlsafe_b64encode(source.randbytes(nbytes)).rstrip(b"=").decode()

    return token


def fake_ports(
    listener: FakeListener | None = None,
    browser: FakeBrowser | None = None,
    endpoint: FakeTokenEndpoint | None = None,
) -> GooglePorts:
    chosen = listener or FakeListener()
    return GooglePorts(
        listener=lambda: chosen,
        browser=browser or FakeBrowser(),
        endpoint=endpoint or FakeTokenEndpoint(),
    )
