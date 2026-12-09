import base64
import contextlib
import json
import os
import random
import stat
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

from tony.core.google.ports import Callback, GooglePorts

DEFAULT_CALLBACK = Callback(code="fake-code")
PICTURE = "https://lh3.googleusercontent.com/a/photo=s96-c"
JPEG = b"\xff\xd8\xff\xe0fake-jpeg"


def id_token(claims: Mapping[str, Any]) -> str:
    """An unsigned-looking JWT whose payload carries `claims`, as Google's token endpoint sends."""

    def segment(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

    header = segment(b'{"alg":"RS256"}')
    payload = segment(json.dumps(claims).encode())
    return f"{header}.{payload}.{segment(b'signature')}"


class FakePictures:
    """Picture downloader answering every URL with one scripted (content type, body) or None."""

    def __init__(self, answer: tuple[str, bytes] | None = ("image/jpeg", JPEG)) -> None:
        self.answer = answer
        self.calls: list[tuple[str, int]] = []

    def __call__(self, url: str, limit: int) -> tuple[str, bytes] | None:
        self.calls.append((url, limit))
        return self.answer


class FakeListener:
    """Loopback listener whose callback is scripted; optionally blocks until `gate` is set."""

    def __init__(
        self,
        callback: Callback | None = DEFAULT_CALLBACK,
        *,
        port: int = 53682,
        gate: threading.Event | None = None,
        bind_error: Exception | None = None,
        wait_error: Exception | None = None,
    ) -> None:
        self.callback = callback
        self.bind_error = bind_error
        self.wait_error = wait_error
        self.port = port
        self.gate = gate
        self.bound_host: str | None = None
        self.states: list[str] = []
        self.timeouts: list[float] = []
        self.closed = False
        self.waiting = threading.Event()

    def bind(self, host: str) -> int:
        self.bound_host = host
        if self.bind_error is not None:
            raise self.bind_error
        return self.port

    def wait(self, state: str, timeout: float) -> Callback | None:
        self.states.append(state)
        self.timeouts.append(timeout)
        self.waiting.set()
        if self.wait_error is not None:
            raise self.wait_error
        if self.gate is not None:
            self.gate.wait()
        return self.callback

    def close(self) -> None:
        self.closed = True


class FakeBrowser:
    def __init__(self, *, opens: bool = True, error: Exception | None = None) -> None:
        self.opens = opens
        self.error = error
        self.urls: list[str] = []

    def __call__(self, url: str) -> bool:
        self.urls.append(url)
        if self.error is not None:
            raise self.error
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
    pictures: FakePictures | None = None,
) -> GooglePorts:
    chosen = listener or FakeListener()
    return GooglePorts(
        listener=lambda: chosen,
        browser=browser or FakeBrowser(),
        endpoint=endpoint or FakeTokenEndpoint(),
        pictures=pictures or FakePictures(),
    )


class Misbehaving:
    """A scripted answer that announces `declared` body bytes, optionally stalling first."""

    def __init__(self, status: int, body: bytes, *, declared: int, stall: float = 0) -> None:
        self.status = status
        self.body = body
        self.declared = declared
        self.stall = stall


class RecordingEndpoint:
    """Local stdlib HTTP server answering POSTs from a script of (status, body) pairs."""

    def __init__(self, responses: list[tuple[int, bytes] | Misbehaving]) -> None:
        self.responses = list(responses)
        self.requests: list[tuple[str, str, str]] = []
        recorder = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length).decode()
                recorder.requests.append((self.path, self.headers.get("Content-Type", ""), body))
                answer = recorder.responses.pop(0)
                if not isinstance(answer, Misbehaving):
                    answer = Misbehaving(*answer, declared=len(answer[1]))
                self.send_response(answer.status)
                self.send_header("Content-Length", str(answer.declared))
                self.end_headers()
                self.wfile.flush()
                time.sleep(answer.stall)
                with contextlib.suppress(OSError):
                    self.wfile.write(answer.body)
                self.close_connection = True

            def log_message(self, format: str, *args: Any) -> None:
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self) -> "RecordingEndpoint":
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()


@contextlib.contextmanager
def undeletable(path: Path) -> Iterator[None]:
    """Make `path` fail to delete: read-only on Windows, locked parent directory on POSIX."""
    target = path if os.name == "nt" else path.parent
    mode = stat.S_IREAD if os.name == "nt" else stat.S_IRUSR | stat.S_IXUSR
    original = target.stat().st_mode
    os.chmod(target, mode)
    try:
        yield
    finally:
        os.chmod(target, original)
