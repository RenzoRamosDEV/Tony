import socket
import subprocess
import sys
import time
import uuid

import pytest

from tests.platforms import WINDOWS, posix_only
from tony.apps.desktop.system.single_instance import InstanceServer, send_to_running


@pytest.fixture
def name(tmp_path):
    if WINDOWS:  # a bare name, as in production: Qt maps it to a per-user named pipe
        return f"tony-desktop-test-{uuid.uuid4().hex}"
    return str(tmp_path / "tony-desktop.sock")


SEND = "import sys; from tony.apps.desktop.system.single_instance import send_to_running as s; "
SEND += "sys.exit(0 if s(sys.argv[1], sys.argv[2]) else 1)"


def send(name, message):
    """Start sending; call the result for the outcome once the server had its event loop.

    A Windows named-pipe client blocks until the server reads, so there it runs in its own
    process, as a second `tony` does in production.
    """
    if not WINDOWS:
        sent = send_to_running(name, message)
        return lambda: sent
    process = subprocess.Popen([sys.executable, "-c", SEND, name, message])
    return lambda: process.wait(timeout=10) == 0


@pytest.fixture
def server(qtbot):
    servers = []

    def serve(name):
        server = InstanceServer()
        server.serve(name)
        servers.append(server)
        return server

    yield serve
    for server in servers:
        server.close()


def test_a_served_channel_receives_focus(qtbot, name, server):
    running = server(name)
    with qtbot.waitSignal(running.message, timeout=5000) as received:
        sent = send(name, "focus")
    assert sent()
    assert received.args == ["focus"]


def test_show_is_received_too(qtbot, name, server):
    running = server(name)
    with qtbot.waitSignal(running.message, timeout=5000) as received:
        sent = send(name, "show")
    assert sent()
    assert received.args == ["show"]


def test_no_instance_answers_within_half_a_second(name):
    started = time.monotonic()
    assert send_to_running(name, "show") is False
    assert time.monotonic() - started < 0.5


@posix_only  # named pipes leave no file behind when their server dies
def test_a_stale_socket_file_is_replaced(qtbot, name, server):
    stale = socket.socket(socket.AF_UNIX)
    stale.bind(name)
    stale.close()
    running = server(name)
    with qtbot.waitSignal(running.message, timeout=5000):
        assert send_to_running(name, "focus")


def test_unknown_messages_are_ignored(qtbot, name, server):
    running = server(name)
    received = []
    running.message.connect(received.append)
    ignored = send(name, "record")
    with qtbot.waitSignal(running.message, timeout=5000):
        sent = send(name, "show")
    assert ignored() and sent()
    assert received == ["show"]
