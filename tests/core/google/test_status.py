import json
from datetime import UTC, datetime

import pytest

from tests.fakes.google import FakeTokenEndpoint, undeletable
from tony.core.google.client import GoogleClient, MissingClient
from tony.core.google.files import GoogleFiles
from tony.core.google.ports import EndpointUnreachable, TokenEndpointError
from tony.core.google.scopes import REQUESTED_SCOPES
from tony.core.google.status import Disconnected, GoogleStatus, disconnect, inspect

CLIENT = GoogleClient(id="fake-client-id", secret="fake-client-secret")
CONNECTED_AT = datetime(2026, 12, 8, 10, 0, 0, tzinfo=UTC)
SHEETS = "https://www.googleapis.com/auth/spreadsheets"


def token(**overrides):
    value = {
        "access_token": "fake-access",
        "refresh_token": "fake-refresh",
        "expiry_date": 1796727599000,
        "scope": " ".join(REQUESTED_SCOPES),
        "token_type": "Bearer",
    }
    value.update(overrides)
    return value


@pytest.fixture
def files(tmp_path):
    return GoogleFiles.under_home(tmp_path)


@pytest.fixture
def connected(files):
    files.write(CLIENT, token(), CONNECTED_AT)
    return files


def snapshot(files):
    return {p: p.read_bytes() for p in files.base.rglob("*") if p.is_file()}


def rewrite(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def test_nothing_written_is_not_connected_and_sends_nothing(files):
    endpoint = FakeTokenEndpoint()

    status = inspect(files, CLIENT, endpoint)

    assert status.state == "not_connected"
    assert status.lacking == ("calendar", "gmail", "drive")
    assert not status.healthy
    assert endpoint.forms == []


@pytest.mark.parametrize("service", ["calendar", "gmail", "drive"])
def test_each_missing_token_is_not_connected(connected, service):
    connected.token_files[service].unlink()
    endpoint = FakeTokenEndpoint()

    status = inspect(connected, CLIENT, endpoint)

    assert (status.state, status.lacking) == ("not_connected", (service,))
    assert endpoint.forms == []


def test_token_without_refresh_token_counts_as_lacking(connected):
    rewrite(connected.token_files["gmail"], token(refresh_token=""))

    assert inspect(connected, CLIENT, FakeTokenEndpoint()).lacking == ("gmail",)


def test_tokens_without_connection_file_is_incomplete(connected):
    connected.connection_file.unlink()
    endpoint = FakeTokenEndpoint()

    status = inspect(connected, CLIENT, endpoint)

    assert status.state == "incomplete"
    assert endpoint.forms == []


def test_valid_refresh_leaves_every_file_unchanged(connected):
    before = snapshot(connected)
    endpoint = FakeTokenEndpoint([{"access_token": "brand-new", "expires_in": 3599}])

    status = inspect(connected, CLIENT, endpoint)

    assert status == GoogleStatus(
        state="valid", connected_at="2026-12-08T10:00:00Z", missing_scopes={}
    )
    assert status.healthy
    assert snapshot(connected) == before
    assert endpoint.forms == [
        {
            "grant_type": "refresh_token",
            "refresh_token": "fake-refresh",
            "client_id": "fake-client-id",
            "client_secret": "fake-client-secret",
        }
    ]


@pytest.mark.parametrize("field", ["client_id", "client_secret"])
@pytest.mark.parametrize("value", [None, "", "different", 42, False, [], {}])
def test_invalid_saved_client_rejected_before_refresh(connected, field, value):
    installed = {"client_id": CLIENT.id, "client_secret": CLIENT.secret}
    if value is None:
        installed.pop(field)
    else:
        installed[field] = value
    rewrite(connected.client_file, {"installed": installed})
    before = snapshot(connected)
    endpoint = FakeTokenEndpoint([{"access_token": "fake-refreshed"}])

    status = inspect(connected, CLIENT, endpoint)

    assert (status.state, status.problem) == ("invalid", "client_file")
    assert not status.healthy
    assert endpoint.forms == []
    assert snapshot(connected) == before


@pytest.mark.parametrize(
    "response", [{}, {"refresh_token": "fake-refresh"}, None, [], "fake-response"]
)
def test_refresh_without_access_token_is_unverified(connected, response):
    before = snapshot(connected)
    endpoint = FakeTokenEndpoint([response])

    status = inspect(connected, CLIENT, endpoint)

    assert status.state == "unverified"
    assert not status.healthy
    assert len(endpoint.forms) == 1
    assert snapshot(connected) == before


@pytest.mark.parametrize("access_token", [None, "", 42, True, [], {}])
def test_invalid_refreshed_access_token_is_unverified(connected, access_token):
    before = snapshot(connected)
    endpoint = FakeTokenEndpoint([{"access_token": access_token}])

    status = inspect(connected, CLIENT, endpoint)

    assert status.state == "unverified"
    assert not status.healthy
    assert snapshot(connected) == before


def test_invalid_grant_is_expired(connected):
    status = inspect(connected, CLIENT, FakeTokenEndpoint([TokenEndpointError("invalid_grant")]))

    assert status.state == "expired"
    assert not status.healthy


@pytest.mark.parametrize("error", [EndpointUnreachable(), TokenEndpointError("server_error")])
def test_unreachable_or_other_error_is_unverified(connected, error):
    status = inspect(connected, CLIENT, FakeTokenEndpoint([error]))

    assert status.state == "unverified"
    assert not status.healthy


def test_fingerprint_mismatch_is_client_changed_without_request(connected):
    endpoint = FakeTokenEndpoint()

    status = inspect(connected, GoogleClient(id="another-id", secret="s"), endpoint)

    assert status.state == "client_changed"
    assert endpoint.forms == []


def test_client_not_configured_reports_names_without_request(connected):
    endpoint = FakeTokenEndpoint()

    status = inspect(connected, MissingClient(("GOOGLE_CLIENT_SECRET",)), endpoint)

    assert (status.state, status.problem) == ("not_configured", "GOOGLE_CLIENT_SECRET")
    assert endpoint.forms == []


def test_missing_scopes_per_service_from_connection(files):
    granted = " ".join(scope for scope in REQUESTED_SCOPES if scope != SHEETS)
    files.write(CLIENT, token(scope=granted), CONNECTED_AT)

    status = inspect(files, CLIENT, FakeTokenEndpoint([{"access_token": "x"}]))

    assert (status.state, status.missing_scopes) == ("valid", {"drive": [SHEETS]})
    assert not status.healthy


def test_stray_files_reported(connected):
    stray = connected.base / "gdrive" / "gcp-oauth.keys.json"
    stray.write_text("{}", encoding="utf-8")

    status = inspect(connected, CLIENT, FakeTokenEndpoint([{"access_token": "x"}]))

    assert status.strays == (stray,)
    assert not status.healthy


def test_stray_files_reported_even_when_not_connected(files):
    stray = files.base / "gmail" / "gcp-oauth.keys.json"
    stray.parent.mkdir(parents=True)
    stray.write_text("{}", encoding="utf-8")

    assert inspect(files, CLIENT, FakeTokenEndpoint()).strays == (stray,)


@pytest.mark.parametrize(
    ("damage", "problem"),
    [
        (lambda f: f.client_file.unlink(), "client_file"),
        (lambda f: rewrite(f.client_file, {"web": {"client_id": "fake-client-id"}}), "client_file"),
        (lambda f: rewrite(f.client_file, {"installed": "x"}), "client_file"),
        (
            lambda f: rewrite(f.client_file, {"installed": {"client_id": "other"}}),
            "client_file",
        ),
        (
            lambda f: rewrite(f.token_files["calendar"], {"normal": token(access_token="")}),
            "calendar_access_token",
        ),
        (
            lambda f: rewrite(f.token_files["drive"], token(expiry_date="2026-12-08")),
            "drive_expiry_date",
        ),
        (
            lambda f: rewrite(f.token_files["drive"], token(expiry_date=True)),
            "drive_expiry_date",
        ),
        (
            lambda f: rewrite(f.token_files["drive"], token(expiry_date=1.5)),
            "drive_expiry_date",
        ),
        (
            lambda f: rewrite(f.token_files["gmail"], token(refresh_token="other-refresh")),
            "refresh_token_mismatch",
        ),
        (
            lambda f: rewrite(f.token_files["drive"], token(refresh_token="other-refresh")),
            "refresh_token_mismatch",
        ),
    ],
)
def test_invalid_files_reported_without_request(connected, damage, problem):
    damage(connected)
    endpoint = FakeTokenEndpoint()

    status = inspect(connected, CLIENT, endpoint)

    assert (status.state, status.problem) == ("invalid", problem)
    assert endpoint.forms == []


def calendar_token(**overrides):
    return {"normal": token(**overrides)}


@pytest.mark.parametrize(
    ("service", "value", "problem"),
    [
        ("calendar", calendar_token(access_token=42), "calendar_access_token"),
        ("calendar", calendar_token(access_token=["fake-access"]), "calendar_access_token"),
        ("calendar", calendar_token(refresh_token=["fake-refresh"]), "refresh_token"),
        ("gmail", token(refresh_token=["fake-refresh"]), "refresh_token"),
        ("drive", token(refresh_token=42), "refresh_token"),
        ("drive", token(refresh_token={"v": 1}), "refresh_token"),
        ("gmail", token(refresh_token=True), "refresh_token"),
    ],
)
def test_non_string_token_fields_are_invalid_without_request(connected, service, value, problem):
    rewrite(connected.token_files[service], value)
    endpoint = FakeTokenEndpoint()

    status = inspect(connected, CLIENT, endpoint)

    assert (status.state, status.problem) == ("invalid", problem)
    assert endpoint.forms == []


def test_status_is_immutable():
    with pytest.raises(AttributeError):
        GoogleStatus(state="valid").state = "x"


def test_local_disconnect_sends_nothing_and_keeps_old_files(connected, tmp_path):
    old = tmp_path / ".gmail-mcp" / "credentials.json"
    old.parent.mkdir()
    old.write_text("old", encoding="utf-8")
    endpoint = FakeTokenEndpoint()
    written = [path for path in connected.owned_files if path.exists()]

    result = disconnect(connected, endpoint, revoke=False)

    assert sorted(result.removed) == sorted(written)
    assert not result.revoke_failed
    assert endpoint.revoked == []
    assert not any(path.exists() for path in connected.owned_files)
    assert old.read_text(encoding="utf-8") == "old"


def test_revoke_posts_refresh_token_then_removes(connected):
    endpoint = FakeTokenEndpoint()

    result = disconnect(connected, endpoint, revoke=True)

    assert endpoint.revoked == ["fake-refresh"]
    assert result == Disconnected(removed=result.removed, revoke_failed=False)
    assert len(result.removed) == 5


@pytest.mark.parametrize("error", [EndpointUnreachable(), TokenEndpointError("invalid_token")])
def test_revoke_failure_reported_and_files_still_removed(connected, error):
    result = disconnect(connected, FakeTokenEndpoint(revoke_error=error), revoke=True)

    assert result.revoke_failed
    assert not any(path.exists() for path in connected.owned_files)


def test_revoke_uses_any_remaining_refresh_token(connected):
    connected.token_files["gmail"].unlink()
    endpoint = FakeTokenEndpoint()

    disconnect(connected, endpoint, revoke=True)

    assert endpoint.revoked == ["fake-refresh"]


def test_revoke_skips_a_non_string_refresh_token(connected):
    rewrite(connected.token_files["calendar"], calendar_token(refresh_token=["fake-list"]))
    endpoint = FakeTokenEndpoint()

    disconnect(connected, endpoint, revoke=True)

    assert endpoint.revoked == ["fake-refresh"]


def test_undeletable_file_is_reported_and_the_rest_removed(connected):
    stuck = connected.client_file
    endpoint = FakeTokenEndpoint()

    with undeletable(stuck):
        result = disconnect(connected, endpoint, revoke=True)

    assert result.failed == (stuck,)
    assert len(result.removed) == 4
    assert endpoint.revoked == ["fake-refresh"]


def test_nothing_to_remove(files):
    endpoint = FakeTokenEndpoint()

    result = disconnect(files, endpoint, revoke=True)

    assert result == Disconnected(removed=(), revoke_failed=False, failed=())
    assert endpoint.revoked == []


def test_not_connected_has_no_problem_or_date(files):
    status = inspect(files, CLIENT, FakeTokenEndpoint())

    assert (status.problem, status.connected_at, status.missing_scopes) == (None, None, {})


def test_disconnected_is_immutable():
    with pytest.raises(AttributeError):
        Disconnected(removed=(), revoke_failed=False).revoke_failed = True
