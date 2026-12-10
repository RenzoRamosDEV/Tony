import logging
import socket
import threading
import time
import urllib.error
import urllib.request

import pytest

from tony.core.google.loopback import LoopbackListener
from tony.core.google.ports import Callback

STATE = "state-123"


def assert_socket_closed(connection):
    try:
        assert connection.recv(1) == b""
    except ConnectionResetError:
        pass


class Running:
    def __init__(self, timeout=2.0):
        self.listener = LoopbackListener()
        self.port = self.listener.bind("127.0.0.1")
        self.result = "unset"
        self.thread = threading.Thread(target=self._wait, args=(timeout,))
        self.thread.start()

    def _wait(self, timeout):
        try:
            self.result = self.listener.wait(STATE, timeout)
        finally:
            self.listener.close()

    def get(self, query):
        url = f"http://127.0.0.1:{self.port}/{query}"
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    def join(self):
        self.thread.join(3)
        assert not self.thread.is_alive()
        return self.result


def test_binds_loopback_on_an_ephemeral_port():
    listener = LoopbackListener()
    port = listener.bind("127.0.0.1")
    try:
        assert port > 0
        assert listener.address == ("127.0.0.1", port)
    finally:
        listener.close()


def test_valid_callback_returns_code_and_spanish_page():
    running = Running()

    status, page = running.get(f"?state={STATE}&code=the-code&scope=x")

    assert status == 200
    assert "vuelve a Tony" in page
    assert running.join() == Callback(code="the-code")


@pytest.mark.parametrize("bad", ["?state=other&code=evil", "?code=evil", "favicon.ico"])
def test_wrong_or_missing_state_gets_error_page_then_valid_one_completes(bad):
    running = Running()

    bad_status, bad_page = running.get(bad)
    status, _ = running.get(f"?state={STATE}&code=good")

    assert bad_status == 400
    assert "vuelve a Tony" not in bad_page
    assert "no válida" in bad_page
    assert status == 200
    assert running.join() == Callback(code="good")


@pytest.mark.parametrize("error", ["access_denied", "invalid_scope"])
def test_error_callback_is_reported(error):
    running = Running()

    status, page = running.get(f"?state={STATE}&error={error}")

    assert status == 200
    assert "vuelve a Tony" in page
    assert running.join() == Callback(error=error)


def test_times_out_without_valid_callback():
    running = Running(timeout=0.2)

    assert running.join() is None


def test_times_out_even_while_receiving_invalid_requests():
    running = Running(timeout=0.5)
    for _ in range(3):
        running.get("?state=wrong")

    assert running.join() is None


def test_socket_closed_afterwards():
    running = Running()
    running.get(f"?state={STATE}&code=c")
    running.join()

    with pytest.raises(OSError), socket.create_connection(("127.0.0.1", running.port), 3):
        pass


def test_no_request_logging(capfd, caplog):
    caplog.set_level(logging.DEBUG)
    running = Running()

    running.get("?state=wrong&code=leak-a")
    running.get(f"?state={STATE}&error=leak-b")
    running.join()
    other = Running()
    other.get(f"?state={STATE}&code=leak-c")
    other.join()

    out, err = capfd.readouterr()
    logged = caplog.text
    for secret in ("leak-a", "leak-b", "leak-c", STATE, "GET"):
        assert secret not in out
        assert secret not in err
        assert secret not in logged


def test_pages_declare_utf8_html():
    running = Running()
    url = f"http://127.0.0.1:{running.port}/?state={STATE}&code=c"
    with urllib.request.urlopen(url, timeout=5) as response:
        content_type = response.headers["Content-Type"]
    running.join()

    assert content_type == "text/html; charset=utf-8"


def test_close_before_bind_is_harmless():
    LoopbackListener().close()


def test_each_listener_gets_its_own_ephemeral_port():
    first, second = LoopbackListener(), LoopbackListener()
    try:
        assert first.bind("127.0.0.1") != second.bind("127.0.0.1")
    finally:
        first.close()
        second.close()


def test_valid_callback_within_a_sub_second_timeout():
    running = Running(timeout=0.9)

    running.get(f"?state={STATE}&code=quick")

    assert running.join() == Callback(code="quick")


@pytest.mark.parametrize("partial_request", [b"", b"GET / HTTP/1.1\r\nHost: localhost\r\n"])
def test_idle_connection_does_not_block_valid_callback(partial_request):
    running = Running(timeout=0.8)
    idle = socket.create_connection(("127.0.0.1", running.port), timeout=1)
    try:
        idle.sendall(partial_request)
        started = time.monotonic()

        status, _ = running.get(f"?state={STATE}&code=after-idle")

        assert status == 200
        assert running.join() == Callback(code="after-idle")
        assert time.monotonic() - started < 0.6
        assert_socket_closed(idle)
    finally:
        idle.close()
        running.join()


def test_idle_connection_does_not_extend_global_timeout(capfd, caplog):
    caplog.set_level(logging.DEBUG)
    started = time.monotonic()
    running = Running(timeout=0.2)
    idle = socket.create_connection(("127.0.0.1", running.port), timeout=1)
    try:
        running.thread.join(0.6)

        assert not running.thread.is_alive()
        assert running.result is None
        assert 0.15 <= time.monotonic() - started < 0.7
        assert_socket_closed(idle)
        with pytest.raises(OSError), socket.create_connection(("127.0.0.1", running.port), 1):
            pass
        assert capfd.readouterr() == ("", "")
        assert caplog.text == ""
    finally:
        idle.close()
        running.join()


def test_close_releases_idle_connection_and_pending_wait():
    running = Running(timeout=2)
    running.get("?state=wrong")
    idle = socket.create_connection(("127.0.0.1", running.port), timeout=1)
    try:
        started = time.monotonic()

        running.listener.close()
        running.thread.join(0.5)

        assert not running.thread.is_alive()
        assert running.result is None
        assert time.monotonic() - started < 0.6
        assert_socket_closed(idle)
        running.listener.close()
    finally:
        idle.close()
        running.join()
