"""The few facts about the operating system that change how Tony talks to it."""

import getpass
import os
import re
import sys
from collections.abc import Callable, Mapping
from typing import IO, Any

IS_WINDOWS = sys.platform == "win32"

_UNSAFE = re.compile(r"[^A-Za-z0-9_-]")


def user_id(
    *,
    windows: bool = IS_WINDOWS,
    getuid: Callable[[], int] | None = None,
    getuser: Callable[[], str] = getpass.getuser,
) -> str:
    """A per-user token for local IPC names: the uid on POSIX, the login name on Windows."""
    if windows:
        return _UNSAFE.sub("_", getuser())
    return str((getuid or os.getuid)())


def try_lock_file(handle: IO[Any]) -> bool:
    """Take an exclusive, non-blocking lock on an open file; False when another process has it.

    The operating system drops the lock when the holding process dies, so none goes stale.
    """
    if IS_WINDOWS:
        import msvcrt

        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True
    import fcntl

    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def unlock_file(handle: IO[Any]) -> None:
    if IS_WINDOWS:
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        return
    import fcntl

    fcntl.flock(handle, fcntl.LOCK_UN)


def expand_user(path: str, environ: Mapping[str, str] = os.environ) -> str:
    """`~` is HOME whenever HOME is set, as `${HOME}` in tool.json is; else the OS default.

    POSIX already reads HOME; Windows' expanduser ignores it for USERPROFILE, which would let
    a policy's `~/notas` and a connector's `${HOME}/notas` name different folders.
    """
    home = environ.get("HOME")
    if home and (path == "~" or path.startswith(("~/", "~\\"))):
        return home + path[1:]
    return os.path.expanduser(path)
