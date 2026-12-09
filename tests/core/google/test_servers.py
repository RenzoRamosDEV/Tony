from datetime import UTC, datetime

import pytest

from tests.core.loader.test_bundled_agents import bundled
from tests.fakes.servers import fake_fs_entry
from tests.fakes.sinks import ListEventSink
from tests.fakes.variables import secret_variables
from tony.core.config.placeholders import SecretMasker
from tony.core.google.client import GoogleClient
from tony.core.google.files import GoogleFiles, WriteFailed
from tony.core.google.scopes import REQUESTED_SCOPES
from tony.core.google.servers import (
    GOOGLE_SERVERS,
    credentials_precondition,
    google_preconditions,
    locally_usable,
)
from tony.core.loader.tool_json import ToolSpec
from tony.core.mcp.manager import McpManager

CLIENT = GoogleClient(id="fake-client-id", secret="fake-client-secret")
NOW = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
REFRESH = "fake-refresh-token-value"
ACCESS = "fake-access-token-value"
TOKEN = {
    "access_token": ACCESS,
    "refresh_token": REFRESH,
    "expiry_date": 1796727599000,
    "scope": " ".join(REQUESTED_SCOPES),
    "token_type": "Bearer",
}


@pytest.fixture
def variables(tmp_path):
    return secret_variables(
        {
            "HOME": str(tmp_path),
            "GOOGLE_CLIENT_ID": CLIENT.id,
            "GOOGLE_CLIENT_SECRET": CLIENT.secret,
        }
    )


@pytest.fixture
def files(tmp_path):
    files = GoogleFiles.under_home(tmp_path)
    files.write(CLIENT, TOKEN, NOW)
    return files


def interrupt_reconnect(files):
    """Every token now holds the other account, but the client file write fails."""
    stuck = files.client_file
    stuck.unlink()
    stuck.mkdir()
    with pytest.raises(WriteFailed):
        files.write(CLIENT, {**TOKEN, "refresh_token": "fake-other-account"}, NOW)


def assert_fixed(diagnostic, problem):
    assert diagnostic == f"Google credentials are not usable ({problem}); run `tony google connect`"
    for secret in (REFRESH, ACCESS, CLIENT.secret, "fake-other-account"):
        assert secret not in diagnostic


def test_preconditions_cover_the_bundled_google_servers():
    declared = bundled("viernes").tools.mcp_servers

    assert set(GOOGLE_SERVERS) == {"google-calendar", "gmail", "gdrive"}
    assert set(GOOGLE_SERVERS) <= set(declared)
    assert google_preconditions() == dict.fromkeys(GOOGLE_SERVERS, credentials_precondition)


def test_complete_connection_passes(files, variables):
    assert credentials_precondition(variables) is None


def test_nothing_written_fails(tmp_path, variables):
    assert_fixed(credentials_precondition(variables), "not_connected")


def test_complete_files_are_locally_usable(files):
    assert locally_usable(files, CLIENT) is True


def test_files_for_another_client_are_not_locally_usable(files):
    assert locally_usable(files, GoogleClient(id="other-id", secret="other-secret")) is False


def test_interrupted_reconnect_fails(files, variables):
    interrupt_reconnect(files)

    assert_fixed(credentials_precondition(variables), "incomplete")


def test_malformed_token_json_fails_without_its_content(files, variables):
    files.token_files["gmail"].write_text(f'{{"refresh_token": "{REFRESH}', encoding="utf-8")

    assert_fixed(credentials_precondition(variables), "not_connected")


def test_mismatched_accounts_fail(files, variables):
    files.token_files["drive"].write_text(
        '{"refresh_token": "fake-other-account", "access_token": "x", "expiry_date": 1}',
        encoding="utf-8",
    )

    assert_fixed(credentials_precondition(variables), "refresh_token_mismatch")


def test_unconfigured_client_fails(files, tmp_path):
    assert_fixed(
        credentials_precondition(secret_variables({"HOME": str(tmp_path)})), "not_configured"
    )


def test_check_never_contacts_google(files, variables, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("network used")

    monkeypatch.setattr("urllib.request.urlopen", refuse)

    assert credentials_precondition(variables) is None


@pytest.mark.parametrize("damage", ["interrupted", "malformed"])
async def test_manager_does_not_spawn_google_servers_over_broken_files(
    files, variables, tmp_path, damage
):
    if damage == "interrupted":
        interrupt_reconnect(files)
    else:
        files.token_files["gmail"].write_text('{"refresh_token": [', encoding="utf-8")
    spec = ToolSpec.model_validate(
        {"mcpServers": {name: fake_fs_entry(str(tmp_path)) for name in GOOGLE_SERVERS}}
    )
    log_dir = tmp_path / "logs" / "mcp"

    async with McpManager(
        spec,
        variables=variables,
        masker=SecretMasker(),
        sink=ListEventSink(),
        log_dir=log_dir,
        retry_delays=(),
    ) as manager:
        status = manager.status

    assert {name: s.up for name, s in status.items()} == dict.fromkeys(GOOGLE_SERVERS, False)
    assert not list(log_dir.glob("*.log"))
