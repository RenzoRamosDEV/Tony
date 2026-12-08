import os
from collections.abc import Mapping
from pathlib import Path

from tony.core.music.ipc import PIPE_PREFIX
from tony.core.music.mpv import MpvBackend
from tony.core.music.player import MusicPlayer
from tony.core.music.server import build_server
from tony.core.music.ytdlp import YtDlpResolver
from tony.core.platform import IS_WINDOWS, user_id

SOCKET_NAME = "tony-mpv.sock"


def default_socket_path(
    environ: Mapping[str, str] = os.environ, *, windows: bool = IS_WINDOWS
) -> Path:
    """mpv's per-user IPC endpoint: a socket in the runtime dir, or a named pipe on Windows."""
    if windows:
        return Path(f"{PIPE_PREFIX}tony-mpv-{user_id(windows=True)}")
    runtime_dir = environ.get("XDG_RUNTIME_DIR") or f"/run/user/{user_id(windows=False)}"
    return Path(runtime_dir) / SOCKET_NAME


def main() -> None:
    player = MusicPlayer(YtDlpResolver(), MpvBackend(default_socket_path()))
    build_server(player).run("stdio")


if __name__ == "__main__":
    main()
