"""Connections to mpv's JSON IPC endpoint: a unix socket on POSIX, a named pipe on Windows.

Both give the same small surface the backend uses: a context manager whose `makefile("rwb")`
stream writes bytes and iterates the reply line by line, failing with `OSError` (a timeout
included) when mpv cannot be reached or stays silent.
"""

import os
import socket
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

PIPE_PREFIX = "\\\\.\\pipe\\"
_POLL_SECONDS = 0.01


def connect_unix(path: Path, timeout: float) -> Any:
    connection = socket.socket(socket.AF_UNIX)
    connection.settimeout(timeout)
    try:
        connection.connect(str(path))
    except OSError:
        connection.close()
        raise
    return connection


def connect_pipe(path: Path, timeout: float) -> Any:
    return PipeConnection(str(path), timeout)


class PipeConnection:
    """A client end of a Windows named pipe, with a read timeout a plain file lacks."""

    def __init__(self, name: str, timeout: float) -> None:
        self._file = _open_pipe(name, timeout)
        self._timeout = timeout

    def __enter__(self) -> "PipeConnection":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def makefile(self, mode: str) -> "PipeConnection":
        return self

    def write(self, data: bytes) -> None:
        self._file.write(data)

    def flush(self) -> None:
        """Writes are unbuffered."""

    def close(self) -> None:
        self._file.close()

    def __iter__(self) -> Iterator[bytes]:
        import _winapi
        import msvcrt

        handle = msvcrt.get_osfhandle(self._file.fileno())
        deadline = time.monotonic() + self._timeout
        buffer = b""
        while True:
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                yield line + b"\n"
            try:
                available, _ = _winapi.PeekNamedPipe(handle, 0)
            except BrokenPipeError:
                return
            if available:
                buffer += os.read(self._file.fileno(), available)
            elif time.monotonic() >= deadline:
                raise TimeoutError("mpv did not answer in time")
            else:
                time.sleep(_POLL_SECONDS)


def _open_pipe(name: str, timeout: float) -> Any:
    """Open the pipe, waiting while every instance is taken (the server makes the next one
    only after accepting a client); a missing pipe fails at once."""
    import _winapi
    import msvcrt

    deadline = time.monotonic() + timeout
    while True:
        try:
            # CreateFile keeps the Windows error code that open() folds into EINVAL.
            handle = _winapi.CreateFile(
                name,
                _winapi.GENERIC_READ | _winapi.GENERIC_WRITE,
                0,
                _winapi.NULL,
                _winapi.OPEN_EXISTING,
                0,
                _winapi.NULL,
            )
            descriptor = msvcrt.open_osfhandle(handle, os.O_RDWR | os.O_BINARY)
            return open(descriptor, "r+b", buffering=0)  # noqa: SIM115 - the caller closes it
        except OSError as error:
            remaining = deadline - time.monotonic()
            if getattr(error, "winerror", None) != _ERROR_PIPE_BUSY or remaining <= 0:
                raise
        try:
            _winapi.WaitNamedPipe(name, max(1, int(remaining * 1000)))
        except OSError:
            time.sleep(_POLL_SECONDS)


_ERROR_PIPE_BUSY = 231
