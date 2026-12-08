import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

from tony.core.google.ports import Callback

_DONE_PAGE = "<!doctype html><meta charset='utf-8'><p>Listo: vuelve a Tony.</p>"
_INVALID_PAGE = "<!doctype html><meta charset='utf-8'><p>Solicitud no válida.</p>"


class _CallbackHandler(BaseHTTPRequestHandler):
    server: "_CallbackServer"

    def do_GET(self) -> None:
        query = {key: values[0] for key, values in parse_qs(urlsplit(self.path).query).items()}
        if not secrets.compare_digest(query.get("state", ""), self.server.expected_state):
            self._answer(400, _INVALID_PAGE)
            return
        self.server.result = Callback(code=query.get("code"), error=query.get("error"))
        self._answer(200, _DONE_PAGE)

    def _answer(self, status: int, page: str) -> None:
        body = page.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    # The request line carries the authorization code and state: never log it.
    def log_message(self, format: str, *args: Any) -> None:
        pass


class _CallbackServer(HTTPServer):
    expected_state: str
    result: Callback | None = None


class LoopbackListener:
    """One-shot HTTP listener that waits for Google's redirect with the expected state."""

    def __init__(self) -> None:
        self._server: _CallbackServer | None = None

    def bind(self, host: str) -> int:
        self._server = _CallbackServer((host, 0), _CallbackHandler)
        return self.address[1]

    @property
    def address(self) -> tuple[str, int]:
        assert self._server is not None
        host, port = self._server.server_address[:2]
        return str(host), int(port)

    def wait(self, state: str, timeout: float) -> Callback | None:
        assert self._server is not None
        self._server.expected_state = state
        deadline = time.monotonic() + timeout
        while self._server.result is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            self._server.timeout = remaining
            self._server.handle_request()
        return self._server.result

    def close(self) -> None:
        if self._server is not None:
            self._server.server_close()
