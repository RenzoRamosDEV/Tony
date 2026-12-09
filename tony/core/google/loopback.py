import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

from tony.core.google.ports import Callback

_DONE_PAGE = "<!doctype html><meta charset='utf-8'><p>Listo: vuelve a Tony.</p>"
_INVALID_PAGE = "<!doctype html><meta charset='utf-8'><p>Solicitud no válida.</p>"


class _CallbackHandler(BaseHTTPRequestHandler):
    server: "_CallbackServer"
    timeout = 1.0

    def do_GET(self) -> None:
        query = {key: values[0] for key, values in parse_qs(urlsplit(self.path).query).items()}
        if not secrets.compare_digest(query.get("state", ""), self.server.expected_state):
            self._answer(400, _INVALID_PAGE)
            return
        with self.server.result_lock:
            first = self.server.result is None
            if first:
                self.server.result = Callback(code=query.get("code"), error=query.get("error"))
        try:
            self._answer(200, _DONE_PAGE)
        finally:
            if first:
                self.server.completed.set()

    def _answer(self, status: int, page: str) -> None:
        body = page.encode()
        try:
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            # A browser may disconnect while the listener is being closed.
            pass

    # The request line carries the authorization code and state: never log it.
    def log_message(self, format: str, *args: Any) -> None:
        pass


class _CallbackServer(ThreadingHTTPServer):
    daemon_threads = True
    expected_state: str

    def __init__(self, address: tuple[str, int]) -> None:
        self.result: Callback | None = None
        self.completed = threading.Event()
        self.result_lock = threading.Lock()
        self._workers: dict[threading.Thread, socket.socket] = {}
        self._workers_lock = threading.Lock()
        super().__init__(address, _CallbackHandler)

    def process_request(self, request: socket.socket, client_address: Any) -> None:
        worker = threading.Thread(
            target=self.process_request_thread,
            args=(request, client_address),
            daemon=self.daemon_threads,
        )
        with self._workers_lock:
            self._workers[worker] = request
        worker.start()

    def process_request_thread(self, request: socket.socket, client_address: Any) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self._workers_lock:
                self._workers.pop(threading.current_thread())

    def server_close(self) -> None:
        super().server_close()
        # shutdown() has stopped accepting requests; unblock and join every handler.
        with self._workers_lock:
            workers = list(self._workers.items())
        for _, request in workers:
            try:
                request.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            # On Windows shutdown() alone leaves a blocked recv waiting for its timeout, and
            # close() is deferred while the handler's file objects exist: close the OS handle.
            handle = request.detach()
            if handle >= 0:
                socket.close(handle)
        for worker, _ in workers:
            worker.join()

    def shutdown_request(self, request: Any) -> None:
        try:
            super().shutdown_request(request)
        except OSError:
            # Already closed by server_close().
            pass

    def handle_error(self, request: Any, client_address: Any) -> None:
        # Handlers cut off by server_close() fail on purpose; never print their tracebacks.
        pass


class LoopbackListener:
    """One-shot HTTP listener that waits for Google's redirect with the expected state."""

    def __init__(self) -> None:
        self._server: _CallbackServer | None = None
        self._thread: threading.Thread | None = None

    def bind(self, host: str) -> int:
        self._server = _CallbackServer((host, 0))
        return self.address[1]

    @property
    def address(self) -> tuple[str, int]:
        assert self._server is not None
        host, port = self._server.server_address[:2]
        return str(host), int(port)

    def wait(self, state: str, timeout: float) -> Callback | None:
        assert self._server is not None
        server = self._server
        deadline = time.monotonic() + timeout
        server.expected_state = state
        self._thread = threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
        )
        self._thread.start()
        return server.result if server.completed.wait(max(0, deadline - time.monotonic())) else None

    def close(self) -> None:
        server, self._server = self._server, None
        if server is None:
            return
        if self._thread is not None:
            server.shutdown()
            self._thread.join()
            self._thread = None
        server.server_close()
        server.completed.set()
