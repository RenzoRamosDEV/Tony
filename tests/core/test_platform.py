import os
import subprocess
import sys
import textwrap
import time

import pytest

from tony.core.platform import expand_user, try_lock_file, unlock_file, user_id


@pytest.mark.parametrize(
    ("login", "expected"),
    [("renzo", "renzo"), ("Renzo Ramos", "Renzo_Ramos"), ("dom\\ana.b", "dom_ana_b")],
)
def test_windows_identifier_is_the_sanitized_login(login, expected):
    assert user_id(windows=True, getuser=lambda: login) == expected


def test_posix_identifier_is_the_uid():
    assert user_id(windows=False, getuid=lambda: 1000) == "1000"


HOLD = textwrap.dedent(
    """
    import sys, time
    from tony.core.platform import try_lock_file
    handle = open(sys.argv[1], "a")
    assert try_lock_file(handle)
    print("locked", flush=True)
    time.sleep(10)
    """
)


def test_lock_is_exclusive_across_processes_and_released(tmp_path):
    path = tmp_path / "x.lock"
    holder = subprocess.Popen([sys.executable, "-c", HOLD, str(path)], stdout=subprocess.PIPE)
    try:
        assert holder.stdout.readline().strip() == b"locked"
        with open(path, "a") as handle:
            assert not try_lock_file(handle)
    finally:
        holder.kill()
        holder.wait()

    # Windows drops a dead process's byte-range locks asynchronously (LockFileEx docs),
    # so the release is only observable after a short delay, not right after wait().
    with open(path, "a") as handle:
        deadline = time.monotonic() + 5
        while not try_lock_file(handle):
            assert time.monotonic() < deadline, "lock was not released after the holder died"
            time.sleep(0.01)
        unlock_file(handle)


@pytest.mark.parametrize(
    ("path", "expected"),
    [("~", "/h"), ("~/notas", "/h/notas"), (r"~\notas", r"/h\notas"), ("/abs/~x", "/abs/~x")],
)
def test_tilde_is_home_when_home_is_set(path, expected):
    assert expand_user(path, {"HOME": "/h"}) == expected


def test_other_users_and_unset_home_use_the_os_rule(monkeypatch):
    assert expand_user("~otro/x", {"HOME": "/h"}) == os.path.expanduser("~otro/x")
    assert expand_user("~/x", {}) == os.path.expanduser("~/x")
