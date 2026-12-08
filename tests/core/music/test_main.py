from pathlib import Path

from tony.core.music.__main__ import default_socket_path
from tony.core.music.mpv import detached_options


def test_socket_lives_in_xdg_runtime_dir():
    assert default_socket_path({"XDG_RUNTIME_DIR": "/run/user/1000"}, windows=False) == Path(
        "/run/user/1000/tony-mpv.sock"
    )


def test_socket_falls_back_to_the_user_runtime_dir_by_uid(monkeypatch):
    monkeypatch.setattr("tony.core.platform.os.getuid", lambda: 1000, raising=False)
    assert default_socket_path({}, windows=False) == Path("/run/user/1000/tony-mpv.sock")


def test_on_windows_mpv_listens_on_a_per_user_named_pipe(monkeypatch):
    monkeypatch.setenv("LOGNAME", "Renzo Ramos")  # the first variable getpass.getuser reads
    assert str(default_socket_path({}, windows=True)) == r"\\.\pipe\tony-mpv-Renzo_Ramos"


def test_mpv_starts_in_its_own_session_on_posix():
    assert detached_options(windows=False) == {"start_new_session": True}


def test_mpv_starts_detached_in_its_own_group_on_windows(monkeypatch):
    monkeypatch.setattr("subprocess.DETACHED_PROCESS", 0x8, raising=False)
    monkeypatch.setattr("subprocess.CREATE_NEW_PROCESS_GROUP", 0x200, raising=False)
    assert detached_options(windows=True) == {"creationflags": 0x208}
