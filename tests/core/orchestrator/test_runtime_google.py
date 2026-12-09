import asyncio
import base64
import json
import threading
from datetime import UTC, datetime

import pytest

from tests.core.guard.shipped_policy import SHIPPED_POLICY_YAML
from tests.core.orchestrator.tony_home import make_tony_home
from tests.fakes.fake_chat import FakeChatEngine, Say, Wait
from tests.fakes.fake_engine import FakeModelEngine, Final
from tests.fakes.google import (
    JPEG,
    PICTURE,
    FakeBrowser,
    FakeListener,
    FakeTokenEndpoint,
    fake_ports,
    fixed_clock,
    id_token,
)
from tony.core.google.client import GoogleClient
from tony.core.google.files import GoogleFiles
from tony.core.google.ports import Callback, EndpointUnreachable, TokenEndpointError
from tony.core.google.profile import Profile
from tony.core.google.scopes import REQUESTED_SCOPES
from tony.core.guard.pin import PinStore
from tony.core.orchestrator.runtime import CoreRuntime

PIN = "4821"
NO_PIN = SHIPPED_POLICY_YAML.replace("pin_required: true", "pin_required: false")
DONE = {"resumen": "hecho", "datos": None, "pasos": [], "errores": []}
NOW = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
CLIENT_ID = "fake-rt-client-id"
CLIENT_SECRET = "fake-rt-client-secret"
ACCESS = "fake-rt-access"
REFRESH = "fake-rt-refresh"
CODE = "fake-rt-code"
SHEETS = "https://www.googleapis.com/auth/spreadsheets"
CLIENT = GoogleClient(id=CLIENT_ID, secret=CLIENT_SECRET)
ALL_SCOPES = " ".join(REQUESTED_SCOPES)


JPEG_URL = "data:image/jpeg;base64," + base64.b64encode(JPEG).decode()
SAVED_TOKEN = {
    "access_token": ACCESS,
    "refresh_token": REFRESH,
    "expiry_date": 1796727599000,
    "scope": ALL_SCOPES,
    "token_type": "Bearer",
}


def response(scope=ALL_SCOPES, **extra):
    return {
        "access_token": ACCESS,
        "refresh_token": REFRESH,
        "expires_in": 3599,
        "scope": scope,
        "token_type": "Bearer",
        **extra,
    }


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class Harness:
    def __init__(
        self, tmp_path, *, chat=None, policy=NO_PIN, client=True, clock=None, **google
    ) -> None:
        self.home, _ = make_tony_home(tmp_path, policy=policy)
        self.user = tmp_path / "user"
        self.user.mkdir()
        environ = {"HOME": str(self.user)}
        if client:
            environ |= {"GOOGLE_CLIENT_ID": CLIENT_ID, "GOOGLE_CLIENT_SECRET": CLIENT_SECRET}
        self.listener = google.get("listener") or FakeListener(Callback(code=CODE))
        self.browser = google.get("browser") or FakeBrowser()
        self.endpoint = google.get("endpoint") or FakeTokenEndpoint([response()])
        self.events: list[dict] = []
        self.runtime = CoreRuntime(
            self.home,
            self.events.append,
            chat_engine=chat or FakeChatEngine(),
            engine=FakeModelEngine([Final(structured=DONE)]),
            environ=environ,
            monotonic=clock or Clock(),
            google_ports=lambda: fake_ports(self.listener, self.browser, self.endpoint),
            google_clock=fixed_clock(NOW),
        )
        self.files = GoogleFiles.under_home(self.user)

    async def __aenter__(self):
        self.serving = asyncio.create_task(self.runtime.serve())
        await self.until(lambda: self.of("reply_mode"))
        return self

    async def __aexit__(self, *exc_info):
        if not self.serving.done():
            self.runtime.submit({"type": "stop"})
        await asyncio.wait_for(self.serving, 5)
        text = json.dumps(self.events)
        for secret in (CLIENT_SECRET, ACCESS, REFRESH, CODE):
            assert secret not in text
        for form in self.endpoint.forms:
            assert form.get("code_verifier", "-never-") not in text

    def send(self, **command):
        self.runtime.submit(command)

    async def until(self, predicate, timeout=5.0):
        async with asyncio.timeout(timeout):
            while not predicate():
                await asyncio.sleep(0.01)

    def of(self, kind):
        return [event for event in self.events if event["type"] == kind]

    def google(self):
        return [
            (e["state"], e["reason"], e["detail"], e["missing_scopes"])
            for e in self.of("google_auth")
        ]

    async def final(self, count=1):
        await self.until(
            lambda: len([e for e in self.of("google_auth") if e["state"] != "pending"]) >= count
        )
        return self.google()


async def test_not_configured_publishes_one_failure_and_opens_nothing(tmp_path):
    async with Harness(tmp_path, client=False) as harness:
        harness.send(type="connect_google")
        events = await harness.final()

    assert events == [("failed", "not_configured", "GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET", {})]
    assert harness.browser.urls == []


async def test_locked_session_refuses(tmp_path):
    harness = Harness(tmp_path, policy=SHIPPED_POLICY_YAML)
    PinStore(harness.home).set("4821")
    async with harness:
        harness.send(type="connect_google")
        events = await harness.final()

    assert events == [("failed", "locked", None, {})]
    assert harness.browser.urls == []


def pin_harness(tmp_path, clock):
    harness = Harness(
        tmp_path, policy=SHIPPED_POLICY_YAML, clock=clock, chat=FakeChatEngine([Say("ok")])
    )
    PinStore(harness.home).set(PIN)
    return harness


async def unlocked_then_idle_for(harness, clock, minutes):
    harness.send(type="unlock", pin=PIN)
    harness.send(type="send_message", text="hola")
    await harness.until(lambda: harness.of("result"))
    clock.now += minutes * 60


async def test_idle_session_relocks_before_connecting_without_a_chat_message(tmp_path):
    clock = Clock()
    harness = pin_harness(tmp_path, clock)
    async with harness:
        await unlocked_then_idle_for(harness, clock, 30)
        harness.send(type="connect_google")
        events = await harness.final()

    assert harness.of("auth")[-1]["state"] == "locked"
    assert harness.of("auth")[-1]["reason"] == "idle"
    assert events == [("failed", "locked", None, {})]
    assert harness.browser.urls == []


async def test_session_active_within_the_idle_limit_connects(tmp_path):
    clock = Clock()
    harness = pin_harness(tmp_path, clock)
    async with harness:
        await unlocked_then_idle_for(harness, clock, 29)
        harness.send(type="connect_google")
        events = await harness.final()

    assert [e["reason"] for e in harness.of("auth")] == ["start", "unlocked"]
    assert events == [("pending", None, None, {}), ("connected", None, None, {})]


async def test_success_publishes_pending_then_connected_and_writes_files(tmp_path):
    async with Harness(tmp_path) as harness:
        harness.send(type="connect_google")
        events = await harness.final()

    assert events == [("pending", None, None, {}), ("connected", None, None, {})]
    connection = harness.files.read_connection()
    assert connection is not None and connection.connected_at == "2026-12-08T10:00:00Z"
    assert harness.files.read_token("gmail")["refresh_token"] == REFRESH


async def test_partial_grant_reports_missing_scopes(tmp_path):
    granted = " ".join(s for s in REQUESTED_SCOPES if s != SHEETS)
    async with Harness(tmp_path, endpoint=FakeTokenEndpoint([response(granted)])) as harness:
        harness.send(type="connect_google")
        events = await harness.final()

    assert events[-1] == ("connected", None, None, {"drive": [SHEETS]})


async def test_second_attempt_while_pending_is_refused_and_first_completes(tmp_path):
    gate = threading.Event()
    listener = FakeListener(Callback(code=CODE), gate=gate)
    async with Harness(tmp_path, listener=listener) as harness:
        harness.send(type="connect_google")
        await harness.until(lambda: harness.google() == [("pending", None, None, {})])
        harness.send(type="connect_google")
        await harness.until(lambda: len(harness.google()) == 2)
        gate.set()
        events = await harness.final(2)

    assert events == [
        ("pending", None, None, {}),
        ("failed", "in_progress", None, {}),
        ("connected", None, None, {}),
    ]
    assert len(harness.browser.urls) == 1


async def test_a_new_attempt_is_allowed_after_the_previous_one_ended(tmp_path):
    endpoint = FakeTokenEndpoint([response(), response()])
    async with Harness(tmp_path, endpoint=endpoint) as harness:
        harness.send(type="connect_google")
        await harness.final()
        harness.send(type="connect_google")
        events = await harness.final(2)

    assert [state for state, *_ in events] == ["pending", "connected", "pending", "connected"]


async def test_file_write_waits_for_the_running_turn(tmp_path):
    release = asyncio.Event()
    chat = FakeChatEngine([Wait(release), Say("listo")])
    async with Harness(tmp_path, chat=chat) as harness:
        harness.send(type="send_message", text="Hola")
        await harness.until(lambda: harness.of("turn_started"))
        harness.send(type="connect_google")
        await harness.until(lambda: harness.endpoint.forms)
        await asyncio.sleep(0.3)
        assert not harness.files.base.exists()
        assert [state for state, *_ in harness.google()] == ["pending"]
        release.set()
        events = await harness.final()

    assert events[-1][0] == "connected"
    assert harness.files.read_connection() is not None
    turn_end = next(i for i, e in enumerate(harness.events) if e["type"] == "result")
    connected = next(i for i, e in enumerate(harness.events) if e.get("state") == "connected")
    assert turn_end < connected


async def test_other_commands_are_handled_while_the_browser_wait_is_pending(tmp_path):
    gate = threading.Event()
    async with Harness(tmp_path, listener=FakeListener(Callback(code=CODE), gate=gate)) as harness:
        harness.send(type="connect_google")
        await harness.until(lambda: harness.google())
        harness.send(type="set_mode", mode="text")
        await harness.until(lambda: any(e["mode"] == "text" for e in harness.of("reply_mode")))
        gate.set()
        await harness.final()


@pytest.mark.parametrize(
    ("google", "expected"),
    [
        ({"browser": FakeBrowser(opens=False)}, ("failed", "browser_unavailable", None, {})),
        (
            {"listener": FakeListener(Callback(error="access_denied"))},
            ("failed", "denied", None, {}),
        ),
        (
            {"listener": FakeListener(Callback(error="invalid_scope"))},
            ("failed", "authorization_failed", "invalid_scope", {}),
        ),
        ({"listener": FakeListener(None)}, ("failed", "timeout", None, {})),
        (
            {"endpoint": FakeTokenEndpoint([TokenEndpointError("invalid_grant")])},
            ("failed", "exchange_failed", "invalid_grant", {}),
        ),
        (
            {"endpoint": FakeTokenEndpoint([EndpointUnreachable()])},
            ("failed", "exchange_failed", None, {}),
        ),
        (
            {"endpoint": FakeTokenEndpoint([{**response(), "refresh_token": ""}])},
            ("failed", "no_refresh_token", None, {}),
        ),
    ],
)
async def test_flow_failures_map_one_to_one(tmp_path, google, expected):
    async with Harness(tmp_path, **google) as harness:
        harness.send(type="connect_google")
        events = await harness.final()

    assert events[-1] == expected
    assert not harness.files.connection_file.exists()


async def test_write_failure_is_reported(tmp_path):
    harness = Harness(tmp_path)
    (harness.user / ".config").write_text("blocked", encoding="utf-8")
    async with harness:
        harness.send(type="connect_google")
        events = await harness.final()

    assert events[-1] == ("failed", "write_failed", None, {})


class BrokenListener(FakeListener):
    def bind(self, host):
        raise RuntimeError("unexpected")


async def test_listener_os_error_is_reported_as_listener_unavailable(tmp_path):
    listener = FakeListener(bind_error=OSError("address in use"))
    async with Harness(tmp_path, listener=listener) as harness:
        harness.send(type="connect_google")
        events = await harness.final()

    assert events[-1] == ("failed", "listener_unavailable", None, {})


async def test_unexpected_error_still_ends_the_attempt(tmp_path):
    async with Harness(tmp_path, listener=BrokenListener()) as harness:
        harness.send(type="connect_google")
        events = await harness.final()
        harness.send(type="connect_google")
        await harness.final(2)

    assert events[-1] == ("failed", "authorization_failed", None, {})


def accounts(harness):
    return [(e["connected"], e["name"], e["picture"]) for e in harness.of("google_account")]


async def test_startup_without_connection_publishes_not_connected(tmp_path):
    async with Harness(tmp_path) as harness:
        await harness.until(lambda: harness.of("google_account"))

    assert accounts(harness) == [(False, None, None)]


async def test_startup_with_a_connection_but_no_profile_is_connected_without_identity(tmp_path):
    harness = Harness(tmp_path)
    harness.files.write(CLIENT, SAVED_TOKEN, NOW)
    async with harness:
        await harness.until(lambda: harness.of("google_account"))

    assert accounts(harness) == [(True, None, None)]


async def test_startup_with_a_saved_profile_publishes_it(tmp_path):
    harness = Harness(tmp_path)
    harness.files.write(CLIENT, SAVED_TOKEN, NOW, Profile(name="Ana", picture=JPEG_URL))
    async with harness:
        await harness.until(lambda: harness.of("google_account"))

    assert accounts(harness) == [(True, "Ana", JPEG_URL)]


async def test_connect_saves_and_publishes_the_profile_after_connected(tmp_path):
    token = id_token({"name": "Ana", "picture": PICTURE})
    endpoint = FakeTokenEndpoint([response(id_token=token)])
    async with Harness(tmp_path, endpoint=endpoint) as harness:
        await harness.until(lambda: harness.of("google_account"))
        harness.send(type="connect_google")
        await harness.final()
        await harness.until(lambda: len(harness.of("google_account")) == 2)

    assert accounts(harness) == [(False, None, None), (True, "Ana", JPEG_URL)]
    assert harness.files.read_profile() == Profile(name="Ana", picture=JPEG_URL)
    kinds = [e["type"] for e in harness.events if e["type"].startswith("google_")]
    assert kinds[-2:] == ["google_auth", "google_account"]


async def test_connect_without_id_token_publishes_connected_without_identity(tmp_path):
    async with Harness(tmp_path) as harness:
        harness.send(type="connect_google")
        await harness.final()
        await harness.until(lambda: len(harness.of("google_account")) == 2)

    assert accounts(harness)[-1] == (True, None, None)


async def test_failed_connect_publishes_no_account_change(tmp_path):
    async with Harness(tmp_path, listener=FakeListener(None)) as harness:
        await harness.until(lambda: harness.of("google_account"))
        harness.send(type="connect_google")
        await harness.final()
        harness.send(type="list_conversations")
        await harness.until(lambda: harness.of("conversations"))

    assert accounts(harness) == [(False, None, None)]


def without_drive_expiry(files):
    path = files.token_files["drive"]
    path.write_text(json.dumps({**SAVED_TOKEN, "expiry_date": None}), encoding="utf-8")


def without_gmail_refresh(files):
    path = files.token_files["gmail"]
    path.write_text(json.dumps({**SAVED_TOKEN, "refresh_token": ""}), encoding="utf-8")


def foreign_client_file(files):
    files.client_file.write_text(json.dumps({"installed": {}}), encoding="utf-8")


@pytest.mark.parametrize(
    "break_files", [without_drive_expiry, without_gmail_refresh, foreign_client_file]
)
async def test_startup_with_unusable_credentials_is_not_connected(tmp_path, break_files):
    harness = Harness(tmp_path)
    harness.files.write(CLIENT, SAVED_TOKEN, NOW, Profile(name="Ana", picture=JPEG_URL))
    break_files(harness.files)
    async with harness:
        await harness.until(lambda: harness.of("google_account"))

    assert accounts(harness) == [(False, None, None)]


async def test_startup_with_saved_files_but_no_client_configured_is_not_connected(tmp_path):
    harness = Harness(tmp_path, client=False)
    harness.files.write(CLIENT, SAVED_TOKEN, NOW, Profile(name="Ana", picture=None))
    async with harness:
        await harness.until(lambda: harness.of("google_account"))

    assert accounts(harness) == [(False, None, None)]


async def test_profile_write_failure_still_ends_connected_without_identity(tmp_path):
    harness = Harness(
        tmp_path,
        endpoint=FakeTokenEndpoint(
            [response(id_token=id_token({"name": "Ana", "picture": PICTURE}))]
        ),
    )
    harness.files.profile_file.mkdir(parents=True)
    async with harness:
        harness.send(type="connect_google")
        events = await harness.final()
        await harness.until(lambda: len(harness.of("google_account")) == 2)

    assert events[-1] == ("connected", None, None, {})
    assert accounts(harness)[-1] == (True, None, None)
