"""Configure console output consistently across platforms."""

import sys
from collections.abc import Iterable


def use_utf8_streams(streams: Iterable[object] | None = None) -> None:
    """Use UTF-8 where reconfiguration is supported, including redirected output."""
    if streams is None:
        streams = (sys.stdout, sys.stderr)
    for stream in streams:
        reconfigure = getattr(stream, "reconfigure", None)
        encoding = getattr(stream, "encoding", None) or ""
        if callable(reconfigure) and encoding.lower().replace("-", "") != "utf8":
            reconfigure(encoding="utf-8", errors="replace")
