"""Runs a connector whose environment is exactly the one it is handed.

The MCP SDK always merges its default variables into the spawned process, so the
isolated environment travels in ``TONY_ISOLATED_ENV`` and is applied here: by exec on
POSIX, and on Windows, where a process cannot replace itself, by running the connector
as a child that inherits the standard streams and whose exit code becomes ours.
Stdlib only: it runs under ``python -I`` before anything of Tony is importable.
"""

import json
import os
import shutil
import subprocess
import sys

ENV_VARIABLE = "TONY_ISOLATED_ENV"
NOT_FOUND = 127


def main(argv: list[str], *, windows: bool = sys.platform == "win32") -> int:
    command, *args = argv
    environment = json.loads(os.environ[ENV_VARIABLE])
    if windows:
        return _run_child(command, args, environment)
    try:
        os.execvpe(command, [command, *args], environment)
    except OSError as error:
        return _cannot_launch(command, error.strerror)


def _run_child(command: str, args: list[str], environment: dict[str, str]) -> int:
    resolved = shutil.which(command, path=environment.get("PATH", ""))
    if resolved is None:
        return _cannot_launch(command, "not found")
    try:
        return subprocess.run([resolved, *args], env=environment).returncode  # noqa: S603
    except OSError as error:
        return _cannot_launch(command, error.strerror or str(error))


def _cannot_launch(command: str, reason: str | None) -> int:
    print(f"tony: cannot launch '{command}': {reason}", file=sys.stderr)
    return NOT_FOUND


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
