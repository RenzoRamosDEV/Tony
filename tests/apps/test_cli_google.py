from datetime import UTC, datetime

import pytest
from typer.testing import CliRunner

from tests.fakes.google import (
    PICTURE,
    FakeBrowser,
    FakeListener,
    FakeTokenEndpoint,
    Misbehaving,
    RecordingEndpoint,
    fake_ports,
    id_token,
    undeletable,
)
from tony.apps.cli.main import create_app
from tony.core.google.client import GoogleClient
from tony.core.google.endpoint import GoogleTokenEndpoint
from tony.core.google.files import GoogleFiles
from tony.core.google.ports import Callback, EndpointUnreachable, TokenEndpointError
from tony.core.google.scopes import REQUESTED_SCOPES

NOW = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
CLIENT_ID = "fake-cli-client-id"
CLIENT_SECRET = "fake-cli-client-secret"
ACCESS = "fake-cli-access-token"
REFRESH = "fake-cli-refresh-token"
CODE = "fake-cli-code"
GMAIL = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.settings.basic",
]
SHEETS = "https://www.googleapis.com/auth/spreadsheets"
ALL_SCOPES = " ".join(REQUESTED_SCOPES)


@pytest.fixture
def user_home(tmp_path, monkeypatch):
    home = tmp_path / "user"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_SECRET", raising=False)
    return home


@pytest.fixture
def tony_home(tmp_path):
    root = tmp_path / "tony"
    (root / "config").mkdir(parents=True)
    return root


def configure(tony_home, **values):
    values = values or {"GOOGLE_CLIENT_ID": CLIENT_ID, "GOOGLE_CLIENT_SECRET": CLIENT_SECRET}
    text = "".join(f"{name}={value}\n" for name, value in values.items())
    (tony_home / "config" / ".env").write_text(text, encoding="utf-8")


def response(scope=ALL_SCOPES):
    return {
        "access_token": ACCESS,
        "refresh_token": REFRESH,
        "expires_in": 3599,
        "scope": scope,
        "token_type": "Bearer",
    }


class Harness:
    def __init__(self, tony_home, listener=None, browser=None, endpoint=None):
        self.tony_home = tony_home
        self.listener = listener or FakeListener(Callback(code=CODE))
        self.browser = browser or FakeBrowser()
        self.endpoint = endpoint or FakeTokenEndpoint([response()])

    def run(self, *args):
        app = create_app(
            now=lambda: NOW,
            google_ports_factory=lambda: fake_ports(self.listener, self.browser, self.endpoint),
        )
        result = CliRunner().invoke(app, ["google", *args], env={"TONY_HOME": str(self.tony_home)})
        for secret in (CLIENT_SECRET, ACCESS, REFRESH, CODE):
            assert secret not in result.stdout
            assert secret not in result.stderr
        for form in self.endpoint.forms:
            if "code_verifier" in form:
                assert form["code_verifier"] not in result.stdout + result.stderr
        return result


def files_of(user_home):
    return GoogleFiles.under_home(user_home)


def connect_files(user_home, scope=ALL_SCOPES):
    token = {
        "access_token": ACCESS,
        "refresh_token": REFRESH,
        "expiry_date": 1796727599000,
        "scope": scope,
        "token_type": "Bearer",
    }
    files_of(user_home).write(GoogleClient(CLIENT_ID, CLIENT_SECRET), token, NOW)


def test_connect_success_writes_files(user_home, tony_home):
    configure(tony_home)
    harness = Harness(tony_home)

    result = harness.run("connect")

    assert result.exit_code == 0
    assert "Google conectado" in result.stdout
    assert "navegador" in result.stdout
    assert "faltan" not in result.stdout
    assert files_of(user_home).read_connection() is not None
    assert len(harness.browser.urls) == 1
    assert "ya no se usan" not in result.stdout


def test_connect_saves_the_google_profile_without_printing_it(user_home, tony_home):
    configure(tony_home)
    token = id_token({"name": "Ana Secreta", "picture": PICTURE})
    endpoint = FakeTokenEndpoint([{**response(), "id_token": token}])

    result = Harness(tony_home, endpoint=endpoint).run("connect")

    assert result.exit_code == 0
    profile = files_of(user_home).read_profile()
    assert profile is not None and profile.name == "Ana Secreta"
    assert profile.picture.startswith("data:image/jpeg;base64,")
    assert "Ana Secreta" not in result.stdout + result.stderr


def test_disconnect_removes_the_profile(user_home, tony_home):
    configure(tony_home)
    endpoint = FakeTokenEndpoint([{**response(), "id_token": id_token({"name": "Ana"})}])
    Harness(tony_home, endpoint=endpoint).run("connect")

    result = Harness(tony_home).run("disconnect")

    assert result.exit_code == 0
    assert not files_of(user_home).profile_file.exists()


def test_connect_partial_grant_lists_missing_scopes_per_service(user_home, tony_home):
    configure(tony_home)
    granted = " ".join(s for s in REQUESTED_SCOPES if s not in GMAIL)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint([response(granted)])).run("connect")

    assert result.exit_code == 0
    lines = [line for line in result.stdout.splitlines() if "faltan" in line]
    assert lines == [f"gmail: faltan permisos {GMAIL[0]} {GMAIL[1]}"]


@pytest.mark.parametrize(
    ("values", "names"),
    [
        ({"GOOGLE_CLIENT_ID": CLIENT_ID}, "GOOGLE_CLIENT_SECRET"),
        ({"OTHER": "x"}, "GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET"),
    ],
)
def test_connect_not_configured(user_home, tony_home, values, names):
    configure(tony_home, **values)
    harness = Harness(tony_home)

    result = harness.run("connect")

    assert result.exit_code == 1
    assert "tony: google: not_configured" in result.stderr
    assert names in result.stderr
    assert "config/.env" in result.stderr
    assert harness.browser.urls == []
    assert not files_of(user_home).base.exists()


def test_connect_denied(user_home, tony_home):
    configure(tony_home)

    result = Harness(tony_home, listener=FakeListener(Callback(error="access_denied"))).run(
        "connect"
    )

    assert result.exit_code == 1
    assert "tony: google: denied" in result.stderr
    assert not files_of(user_home).base.exists()


def test_connect_with_a_broken_listener_fails_without_traceback(user_home, tony_home):
    configure(tony_home)
    listener = FakeListener(bind_error=PermissionError(13, "fake-bind-refused"))

    result = Harness(tony_home, listener=listener).run("connect")

    assert result.exit_code == 1
    assert result.stderr.strip() == "tony: google: listener_unavailable"
    assert result.exception is None or isinstance(result.exception, SystemExit)
    assert not files_of(user_home).base.exists()


def test_connect_failure_detail_is_only_the_error_code(user_home, tony_home):
    configure(tony_home)
    endpoint = FakeTokenEndpoint([TokenEndpointError("invalid_grant")])

    result = Harness(tony_home, endpoint=endpoint).run("connect")

    assert result.exit_code == 1
    assert result.stderr.strip() == "tony: google: exchange_failed (invalid_grant)"


def test_connect_write_failure(user_home, tony_home):
    configure(tony_home)
    (user_home / ".config").write_text("blocked", encoding="utf-8")

    result = Harness(tony_home).run("connect")

    assert result.exit_code == 1
    assert "tony: google: write_failed" in result.stderr


def test_connect_profile_write_failure_still_connects(user_home, tony_home):
    configure(tony_home)
    files_of(user_home).profile_file.mkdir(parents=True)
    token = id_token({"name": "Ana Secreta", "picture": PICTURE})
    endpoint = FakeTokenEndpoint([{**response(), "id_token": token}])

    result = Harness(tony_home, endpoint=endpoint).run("connect")

    assert result.exit_code == 0
    assert "Google conectado" in result.stdout
    assert files_of(user_home).read_connection() is not None
    assert files_of(user_home).read_profile() is None


@pytest.mark.parametrize("profile_content", ["{not json", '{"name": 7, "picture": "x"}', "[]"])
def test_status_output_is_the_same_with_missing_or_malformed_profile(
    user_home, tony_home, profile_content
):
    configure(tony_home)
    connect_files(user_home)
    run = Harness(tony_home, endpoint=FakeTokenEndpoint([{"access_token": "x"}] * 2)).run

    missing = run("status")
    files_of(user_home).profile_file.write_text(profile_content, encoding="utf-8")
    malformed = run("status")

    assert (malformed.exit_code, malformed.stdout, malformed.stderr) == (
        missing.exit_code,
        missing.stdout,
        missing.stderr,
    )
    assert missing.exit_code == 0


def test_connect_mentions_old_files_once_without_deleting(user_home, tony_home):
    configure(tony_home)
    old = user_home / ".gmail-mcp" / "credentials.json"
    old.parent.mkdir()
    old.write_text("old", encoding="utf-8")
    (user_home / ".config" / "google-calendar-mcp").mkdir(parents=True)

    result = Harness(tony_home).run("connect")

    assert result.exit_code == 0
    assert result.stdout.count("ya no se usan, puedes borrarlos") == 1
    assert old.read_text(encoding="utf-8") == "old"


def test_status_healthy(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint([{"access_token": "x"}])).run("status")

    assert result.exit_code == 0
    for line in ("calendar ok", "gmail ok", "drive ok", "renovación válida"):
        assert line in result.stdout
    assert "2026-12-08T10:00:00Z" in result.stdout


def test_status_expired(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)
    endpoint = FakeTokenEndpoint([TokenEndpointError("invalid_grant")])

    result = Harness(tony_home, endpoint=endpoint).run("status")

    assert result.exit_code == 1
    assert "caducado" in result.stdout
    assert "tony google connect" in result.stdout


def test_status_unverified(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint([EndpointUnreachable()])).run("status")

    assert result.exit_code == 1
    assert "sin verificar" in result.stdout


def test_status_not_connected(user_home, tony_home):
    configure(tony_home)
    harness = Harness(tony_home, endpoint=FakeTokenEndpoint())

    result = harness.run("status")

    assert result.exit_code == 1
    assert "no está conectado a Google" in result.stdout
    assert "tony google connect" in result.stdout
    assert harness.endpoint.forms == []


def test_status_missing_scope(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home, scope=" ".join(s for s in REQUESTED_SCOPES if s != SHEETS))

    result = Harness(tony_home, endpoint=FakeTokenEndpoint([{"access_token": "x"}])).run("status")

    assert result.exit_code == 1
    assert f"drive faltan {SHEETS}" in result.stdout


@pytest.mark.parametrize(
    ("prepare", "expected"),
    [
        (lambda files: files.connection_file.unlink(), "incompleta"),
        (lambda files: files.client_file.unlink(), "no válidos (client_file)"),
        (
            lambda files: (files.base / "gdrive" / "gcp-oauth.keys.json").write_text("{}"),
            "se borrará en la próxima conexión",
        ),
    ],
)
def test_status_other_problems(user_home, tony_home, prepare, expected):
    configure(tony_home)
    connect_files(user_home)
    prepare(files_of(user_home))

    result = Harness(tony_home, endpoint=FakeTokenEndpoint([{"access_token": "x"}])).run("status")

    assert result.exit_code == 1
    assert expected in result.stdout


def test_status_client_changed(user_home, tony_home):
    configure(tony_home, GOOGLE_CLIENT_ID="another-id", GOOGLE_CLIENT_SECRET=CLIENT_SECRET)
    connect_files(user_home)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint()).run("status")

    assert result.exit_code == 1
    assert "El cliente de Google ha cambiado; hay que reconectar." in result.stdout


def test_status_not_configured(user_home, tony_home):
    configure(tony_home, OTHER="x")
    connect_files(user_home)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint()).run("status")

    assert result.exit_code == 1
    assert "GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET" in result.stdout
    assert "config/.env" in result.stdout


def test_disconnect_removes_files(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)
    harness = Harness(tony_home, endpoint=FakeTokenEndpoint())

    result = harness.run("disconnect")

    assert result.exit_code == 0
    assert result.stdout.splitlines()[0] == "Conexión con Google eliminada"
    assert not any(path.exists() for path in files_of(user_home).owned_files)
    assert harness.endpoint.revoked == []


def test_disconnect_revoke_failure_still_removes(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)
    harness = Harness(tony_home, endpoint=FakeTokenEndpoint(revoke_error=EndpointUnreachable()))

    result = harness.run("disconnect", "--revoke")

    assert result.exit_code == 0
    assert result.stderr == "tony: google: no se pudo revocar el acceso en Google\n"
    assert harness.endpoint.revoked == [REFRESH]
    assert not any(path.exists() for path in files_of(user_home).owned_files)


def test_disconnect_revoke_with_truncated_answer_still_removes(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)
    truncated = Misbehaving(200, b"{", declared=50)

    with RecordingEndpoint([truncated]) as server:
        endpoint = GoogleTokenEndpoint(revoke_url=f"{server.url}/revoke", timeout=2)
        app = create_app(
            now=lambda: NOW, google_ports_factory=lambda: fake_ports(endpoint=endpoint)
        )
        result = CliRunner().invoke(
            app, ["google", "disconnect", "--revoke"], env={"TONY_HOME": str(tony_home)}
        )

    assert result.exit_code == 0, result.output
    assert "revocar" in result.stderr
    assert not any(path.exists() for path in files_of(user_home).owned_files)
    assert REFRESH not in result.stdout + result.stderr


def test_disconnect_revoke_success_reports_nothing_on_stderr(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint()).run("disconnect", "--revoke")

    assert (result.exit_code, result.stderr) == (0, "")


def test_disconnect_reports_an_undeletable_file_and_fails(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)
    files = files_of(user_home)
    stuck = files.client_file

    with undeletable(stuck):
        result = Harness(tony_home, endpoint=FakeTokenEndpoint()).run("disconnect")

    assert result.exit_code == 1
    assert f"tony: google: no se pudo borrar {stuck}" in result.stderr
    assert f"borrado {files.connection_file}" in result.stdout
    assert [p for p in files.owned_files if p.exists()] == [stuck]


def test_disconnect_nothing_to_remove(user_home, tony_home):
    configure(tony_home)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint()).run("disconnect")

    assert result.exit_code == 0
    assert result.stdout == "Tony no estaba conectado a Google\n"


def test_output_masks_client_id(tmp_path, tony_home, monkeypatch):
    user_home = tmp_path / CLIENT_ID
    user_home.mkdir()
    monkeypatch.setenv("HOME", str(user_home))
    configure(tony_home)
    connect_files(user_home)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint()).run("disconnect")

    assert result.exit_code == 0
    assert CLIENT_ID not in result.stdout
    assert "***" in result.stdout


@pytest.mark.parametrize(
    "old_path",
    [
        ".gmail-mcp",
        ".config/google-calendar-mcp",
        ".config/tony/gdrive-mcp",
        ".config/tony/google-calendar-credentials.json",
    ],
)
def test_connect_names_each_old_path(user_home, tony_home, old_path):
    configure(tony_home)
    (user_home / old_path).mkdir(parents=True)

    result = Harness(tony_home).run("connect")

    assert str(user_home / old_path) in result.stdout


def test_connect_announces_the_browser_and_the_wait(user_home, tony_home):
    configure(tony_home)

    result = Harness(tony_home).run("connect")

    assert "Abriendo el navegador" in result.stdout
    assert "Esperando la autorización…" in result.stdout


def test_status_not_connected_tells_how_to_connect(user_home, tony_home):
    configure(tony_home)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint()).run("status")

    assert "Tony no está conectado a Google. Ejecuta tony google connect." in result.stdout


def test_status_healthy_prints_exactly_these_lines(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint([{"access_token": "x"}])).run("status")

    assert result.stdout.splitlines() == [
        "Conectado a Google desde 2026-12-08T10:00:00Z",
        "calendar ok",
        "gmail ok",
        "drive ok",
        "renovación válida",
    ]


def test_status_names_the_services_without_a_token(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)
    files_of(user_home).token_files["gmail"].unlink()
    files_of(user_home).token_files["drive"].unlink()

    result = Harness(tony_home, endpoint=FakeTokenEndpoint()).run("status")

    assert result.stdout.splitlines() == [
        "Tony no está conectado a Google. Ejecuta tony google connect.",
        "sin token: gmail drive",
    ]


def test_status_without_any_token_has_no_token_line(user_home, tony_home):
    configure(tony_home)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint()).run("status")

    assert "sin token" not in result.stdout


def test_status_incomplete_prints_only_the_incomplete_line(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)
    files_of(user_home).connection_file.unlink()

    result = Harness(tony_home, endpoint=FakeTokenEndpoint()).run("status")

    assert result.exit_code == 1
    assert result.stdout.splitlines() == [
        "La conexión con Google está incompleta. Ejecuta tony google connect."
    ]


def test_status_not_configured_line(user_home, tony_home):
    configure(tony_home, OTHER="x")
    connect_files(user_home)

    result = Harness(tony_home, endpoint=FakeTokenEndpoint()).run("status")

    assert "Falta GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET en config/.env" in result.stdout


def test_status_stray_line(user_home, tony_home):
    configure(tony_home)
    connect_files(user_home)
    stray = files_of(user_home).stray_files[0]
    stray.write_text("{}", encoding="utf-8")

    result = Harness(tony_home, endpoint=FakeTokenEndpoint([{"access_token": "x"}])).run("status")

    assert f"archivo sobrante {stray}: se borrará en la próxima conexión" in result.stdout
