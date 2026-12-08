import os
import subprocess
import sys
from pathlib import Path


def processes_mentioning(marker: str) -> list[int]:
    """PIDs whose command line contains `marker` (Linux /proc, Windows CIM)."""
    if sys.platform == "win32":
        return _windows_processes_mentioning(marker)
    pids = []
    for cmdline in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            if marker.encode() in cmdline.read_bytes():
                pids.append(int(cmdline.parent.name))
        except OSError:
            continue
    return pids


def _windows_processes_mentioning(marker: str) -> list[int]:
    # The marker travels in an environment variable so the query's own command line,
    # which would otherwise match, does not contain it.
    query = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.CommandLine -and $_.CommandLine.Contains($env:TONY_MARKER) } | "
        "ForEach-Object { $_.ProcessId }"
    )
    output = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", query],
        env={**os.environ, "TONY_MARKER": marker},
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    ).stdout
    return [int(line) for line in output.split()]
