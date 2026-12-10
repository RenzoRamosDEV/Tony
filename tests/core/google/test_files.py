import json
import os
import stat
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from tests.fakes.google import undeletable
from tony.core.google.client import GoogleClient
from tony.core.google.files import Connection, GoogleFiles, Removal, WriteFailed
from tony.core.google.profile import Profile
from tony.core.google.scopes import REQUESTED_SCOPES

GOLDEN = Path(__file__).resolve().parents[2] / "golden" / "google"
CLIENT = GoogleClient(id="fake-client-id.apps.googleusercontent.com", secret="fake-client-secret")
CONNECTED_AT = datetime(2026, 12, 8, 10, 0, 0, tzinfo=UTC)
TOKEN = {
    "access_token": "fake-access-token",
    "refresh_token": "fake-refresh-token",
    "expiry_date": 1796727599000,
    "scope": " ".join(REQUESTED_SCOPES),
    "token_type": "Bearer",
}
LAYOUT = {
    "oauth-client.json": "oauth-client.json",
    "calendar/tokens.json": "calendar-tokens.json",
    "gmail/credentials.json": "gmail-credentials.json",
    "gdrive/.gdrive-server-credentials.json": "gdrive-credentials.json",
    "connection.json": "connection.json",
}
PROFILE = Profile(name="Ana Pérez", picture="data:image/jpeg;base64,AAEC")
GOLDEN_PROFILE = Profile(name="Ada Prueba", picture="data:image/png;base64,iVBORw0KGgo=")
STRAYS = [
    "gmail/gcp-oauth.keys.json",
    "gdrive/gcp-oauth.keys.json",
    "calendar/.gcp-saved-tokens.json",
]


@pytest.fixture
def files(tmp_path):
    return GoogleFiles.under_home(tmp_path)


def all_files(base):
    return sorted(p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file())


def test_base_is_under_home_config_tony_google(tmp_path, files):
    assert files.base == tmp_path / ".config" / "tony" / "google"


def test_write_creates_layout_matching_golden_files_byte_for_byte(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT)

    assert all_files(files.base) == sorted(LAYOUT)
    for relative, golden in LAYOUT.items():
        assert (files.base / relative).read_bytes() == (GOLDEN / golden).read_bytes(), relative


def test_connected_at_is_utc_even_from_another_offset(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT.astimezone(timezone(timedelta(hours=2))))

    assert (files.base / "connection.json").read_bytes() == (
        GOLDEN / "connection.json"
    ).read_bytes()


def test_no_gcp_oauth_keys_file_anywhere(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT)

    assert not list(files.base.rglob("gcp-oauth.keys.json"))


def test_existing_older_token_replaced_whole_without_temp_files(files):
    target = files.base / "gmail" / "credentials.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps({"access_token": "old", "extra": "x" * 5000}), encoding="utf-8")

    files.write(CLIENT, TOKEN, CONNECTED_AT)

    assert target.read_bytes() == (GOLDEN / "gmail-credentials.json").read_bytes()
    assert all_files(files.base) == sorted(LAYOUT)


def test_stray_login_files_are_deleted(files):
    for stray in STRAYS:
        path = files.base / stray
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
    assert files.strays() == [files.base / stray for stray in STRAYS]

    files.write(CLIENT, TOKEN, CONNECTED_AT)

    assert files.strays() == []
    assert all_files(files.base) == sorted(LAYOUT)


def test_connection_metadata_has_no_secret(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT)

    text = (files.base / "connection.json").read_text(encoding="utf-8")
    for secret in (CLIENT.id, CLIENT.secret, TOKEN["access_token"], TOKEN["refresh_token"]):
        assert secret not in text


def block(path):
    """Make `path` impossible to write as a file by putting a directory there."""
    path.mkdir(parents=True)
    (path / "keep").write_text("x", encoding="utf-8")


def test_existing_connection_deleted_before_tokens_and_failure_leaves_none(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT)
    (files.base / "gdrive" / ".gdrive-server-credentials.json").unlink()
    block(files.base / "gdrive" / ".gdrive-server-credentials.json")

    with pytest.raises(WriteFailed):
        files.write(CLIENT, {**TOKEN, "access_token": "newer"}, CONNECTED_AT)

    assert not (files.base / "connection.json").exists()
    assert files.read_connection() is None


def test_connection_written_last(files):
    block(files.base / "oauth-client.json")

    with pytest.raises(WriteFailed):
        files.write(CLIENT, TOKEN, CONNECTED_AT)

    assert (files.base / "gmail" / "credentials.json").is_file()
    assert not (files.base / "connection.json").exists()


def test_unwritable_target_raises_write_failed_and_leaves_no_temp_file(files):
    block(files.base / "gmail" / "credentials.json")

    with pytest.raises(WriteFailed):
        files.write(CLIENT, TOKEN, CONNECTED_AT)

    leftovers = [p.name for p in (files.base / "gmail").iterdir()]
    assert leftovers == ["credentials.json"]


def test_unwritable_directory_raises_write_failed(tmp_path):
    (tmp_path / ".config").write_text("not a directory", encoding="utf-8")

    with pytest.raises(WriteFailed):
        GoogleFiles.under_home(tmp_path).write(CLIENT, TOKEN, CONNECTED_AT)


def test_write_failed_never_carries_secrets(files):
    block(files.base / "gmail" / "credentials.json")

    with pytest.raises(WriteFailed) as raised:
        files.write(CLIENT, TOKEN, CONNECTED_AT)

    text = f"{raised.value!s} {raised.value!r} {raised.value.__cause__!r}"
    for secret in (CLIENT.secret, TOKEN["access_token"], TOKEN["refresh_token"]):
        assert secret not in text


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions only")
def test_posix_modes(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT)

    for directory in [files.base, *(files.base / d for d in ("calendar", "gmail", "gdrive"))]:
        assert stat.S_IMODE(directory.stat().st_mode) == 0o700
    for relative in LAYOUT:
        assert stat.S_IMODE((files.base / relative).stat().st_mode) == 0o600


def test_read_back_connection(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT)

    assert files.read_connection() == Connection(
        connected_at="2026-12-08T10:00:00Z",
        scopes=" ".join(REQUESTED_SCOPES),
        client_fingerprint=CLIENT.fingerprint,
    )


@pytest.mark.parametrize("content", [None, "not json", "[]", '{"connected_at": "x"}'])
def test_read_connection_missing_or_invalid_is_none(files, content):
    if content is not None:
        files.base.mkdir(parents=True)
        (files.base / "connection.json").write_text(content, encoding="utf-8")

    assert files.read_connection() is None


def test_read_tokens_and_client_file(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT)

    assert files.read_token("calendar") == TOKEN
    assert files.read_token("gmail") == TOKEN
    assert files.read_token("drive") == TOKEN
    assert files.read_client_file() == json.loads((GOLDEN / "oauth-client.json").read_text())


@pytest.mark.parametrize("content", [None, "nope", "[1]", '{"other": {}}'])
def test_read_token_missing_or_invalid_is_none(files, content):
    if content is not None:
        (files.base / "calendar").mkdir(parents=True)
        (files.base / "calendar" / "tokens.json").write_text(content, encoding="utf-8")
        (files.base / "gmail").mkdir(parents=True)
        (files.base / "gmail" / "credentials.json").write_text(content, encoding="utf-8")

    assert files.read_token("calendar") is None
    assert files.read_token("gmail") == (
        None if content in (None, "nope", "[1]") else {"other": {}}
    )
    assert files.read_client_file() is None


def test_remove_deletes_exactly_the_five_files_and_reports_them(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT)
    unrelated = [files.base / "gmail" / "notes.txt", files.base / "other.json"]
    for path in unrelated:
        path.write_text("keep", encoding="utf-8")

    removal = files.remove()

    assert sorted(p.relative_to(files.base).as_posix() for p in removal.removed) == sorted(LAYOUT)
    assert removal.failed == ()
    assert all_files(files.base) == ["gmail/notes.txt", "other.json"]


def test_remove_reports_only_existing_files(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT)
    (files.base / "oauth-client.json").unlink()

    removed = files.remove().removed

    assert files.base / "oauth-client.json" not in removed
    assert len(removed) == 4


def test_remove_with_nothing_is_empty(files):
    assert files.remove() == Removal(removed=(), failed=())


def test_remove_drops_the_connection_marker_first(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT)

    assert files.remove().removed[0] == files.connection_file


def test_one_undeletable_file_does_not_stop_the_others(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT, PROFILE)
    stuck = files.token_files["gmail"]

    with undeletable(stuck):
        removal = files.remove()

    assert removal.failed == (stuck,)
    assert sorted(removal.removed) == sorted(p for p in files.owned_files if p != stuck)
    assert [p for p in files.owned_files if p.exists()] == [stuck]


def test_connection_is_immutable():
    with pytest.raises(AttributeError):
        Connection("a", "b", "c").scopes = "x"


def test_profile_is_written_with_name_and_picture(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT, PROFILE)

    assert files.profile_file == files.base / "profile.json"
    assert json.loads(files.profile_file.read_text(encoding="utf-8")) == {
        "name": "Ana Pérez",
        "picture": "data:image/jpeg;base64,AAEC",
    }
    assert files.read_profile() == PROFILE


def test_profile_is_written_after_the_connection_marker(files, monkeypatch):
    files.write(CLIENT, TOKEN, CONNECTED_AT)
    order = []
    original = os.replace

    def spy(source, target):
        order.append(Path(target).name)
        original(source, target)

    monkeypatch.setattr(os, "replace", spy)
    files.write(CLIENT, TOKEN, CONNECTED_AT, PROFILE)

    assert order.index("connection.json") < order.index("profile.json")


def test_profile_file_matches_golden_byte_for_byte(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT, GOLDEN_PROFILE)

    assert files.profile_file.read_bytes() == (GOLDEN / "profile.json").read_bytes()


@pytest.mark.parametrize("profile", [PROFILE, None], ids=["with_profile", "without_profile"])
def test_profile_write_failure_still_ends_connected_without_profile(files, profile):
    files.profile_file.mkdir(parents=True)

    files.write(CLIENT, TOKEN, CONNECTED_AT, profile)

    assert files.read_connection() is not None
    assert files.read_token("gmail") == TOKEN
    assert files.read_profile() is None


def test_profile_write_failure_drops_the_previous_profile(files, monkeypatch):
    files.write(CLIENT, TOKEN, CONNECTED_AT, PROFILE)
    original = os.replace

    def refuse_profile(source, target):
        if Path(target).name == "profile.json":
            raise PermissionError("denied")
        original(source, target)

    monkeypatch.setattr(os, "replace", refuse_profile)
    files.write(CLIENT, TOKEN, CONNECTED_AT, Profile(name="Otra", picture=None))

    assert files.read_connection() is not None
    assert not files.profile_file.exists()


def test_reconnecting_without_profile_drops_the_old_one(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT, PROFILE)
    files.write(CLIENT, TOKEN, CONNECTED_AT)

    assert not files.profile_file.exists()
    assert files.read_profile() is None


def test_profile_without_picture_round_trips(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT, Profile(name="Ana", picture=None))

    assert files.read_profile() == Profile(name="Ana", picture=None)


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (None, None),
        ("nope", None),
        ("[1]", None),
        (
            '{"name": 7, "picture": "data:image/png;base64,AA=="}',
            Profile(None, "data:image/png;base64,AA=="),
        ),
        ('{"name": "Ana", "picture": "https://evil.example/x.png"}', Profile("Ana", None)),
        ('{"name": "Ana", "picture": "data:text/html;base64,AA"}', Profile("Ana", None)),
        ('{"name": "Ana", "picture": "data:image/svg+xml;base64,AA=="}', Profile("Ana", None)),
        ('{"name": "Ana", "picture": "data:image/png;base64,"}', Profile("Ana", None)),
        ('{"name": "Ana", "picture": "data:image/png;base64,AAE"}', Profile("Ana", None)),
        ('{"name": "Ana", "picture": "data:image/png;base64,AA*="}', Profile("Ana", None)),
        ('{"name": "Ana", "picture": "data:image/png;base64,AA.EC"}', Profile("Ana", None)),
        ('{"name": "Ana", "picture": "data:image/png;base64,AA==\\n"}', Profile("Ana", None)),
        ('{"name": "Ana", "picture": "data:image/png,AAEC"}', Profile("Ana", None)),
        ('{"name": "Ana", "picture": "data:image/pngx;base64,AAEC"}', Profile("Ana", None)),
        ('{"name": "Ana", "picture": "xdata:image/png;base64,AAEC"}', Profile("Ana", None)),
        (
            '{"name": "Ana", "picture": "data:image/webp;base64,AAEC"}',
            Profile("Ana", "data:image/webp;base64,AAEC"),
        ),
        (
            '{"name": "Ana", "picture": "data:image/gif;base64,AAEC"}',
            Profile("Ana", "data:image/gif;base64,AAEC"),
        ),
        ('{"name": "", "picture": null}', None),
        ("{}", None),
    ],
)
def test_read_profile_keeps_only_valid_fields(files, content, expected):
    files.base.mkdir(parents=True)
    if content is not None:
        files.profile_file.write_text(content, encoding="utf-8")

    assert files.read_profile() == expected


def test_remove_deletes_the_profile_too(files):
    files.write(CLIENT, TOKEN, CONNECTED_AT, PROFILE)

    removal = files.remove()

    assert files.profile_file in removal.removed
    assert files.profile_file in files.owned_files
    assert all_files(files.base) == []
