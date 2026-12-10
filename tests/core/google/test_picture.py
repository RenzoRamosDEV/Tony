import contextlib
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from tony.core.google.picture import DEFAULT_TIMEOUT, download_picture

JPEG_TYPE = {"Content-Type": "image/jpeg"}


@contextlib.contextmanager
def serving(status=200, body=b"img", headers=None, stall=0.0):
    requests: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(self.path)
            time.sleep(stall)
            self.send_response(status)
            for name, value in (headers if headers is not None else JPEG_TYPE).items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            with contextlib.suppress(OSError):
                self.wfile.write(body)

        def log_message(self, format, *args) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_download_returns_content_type_and_body():
    with serving(body=b"jpeg-bytes") as (url, requests):
        assert download_picture(f"{url}/a/photo", 100) == ("image/jpeg", b"jpeg-bytes")
    assert requests == ["/a/photo"]


def test_read_stops_one_byte_past_the_limit():
    with serving(body=b"x" * 50) as (url, _):
        assert download_picture(url, 10) == ("image/jpeg", b"x" * 11)


def test_missing_content_type_is_empty():
    with serving(headers={}) as (url, _):
        assert download_picture(url, 100) == ("", b"img")


@pytest.mark.parametrize("status", [201, 203, 206])
def test_success_status_other_than_200_is_unavailable(status):
    with serving(status=status) as (url, _):
        assert download_picture(url, 100) is None


def test_error_status_is_unavailable():
    with serving(status=404) as (url, _):
        assert download_picture(url, 100) is None


def test_redirects_are_not_followed():
    with serving(status=302, headers={"Location": "http://127.0.0.1:1/x"}) as (url, requests):
        assert download_picture(url, 100) is None
    assert len(requests) == 1


def test_unreachable_host_is_unavailable():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    assert download_picture(f"http://127.0.0.1:{port}/", 100) is None


def test_stalled_server_times_out():
    with serving(stall=1.0) as (url, _):
        assert download_picture(url, 100, timeout=0.2) is None


def test_default_timeout_is_short():
    assert DEFAULT_TIMEOUT == 10.0
