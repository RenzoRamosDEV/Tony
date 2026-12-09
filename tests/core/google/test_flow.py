import base64
import hashlib
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest

from tests.fakes.google import (
    JPEG,
    PICTURE,
    FakeBrowser,
    FakeListener,
    FakePictures,
    FakeTokenEndpoint,
    fake_ports,
    fixed_clock,
    id_token,
    seeded_tokens,
)
from tony.core.google.client import GoogleClient
from tony.core.google.flow import Connected, Failed, connect
from tony.core.google.ports import Callback, EndpointUnreachable, TokenEndpointError
from tony.core.google.profile import Profile
from tony.core.google.scopes import REQUESTED_SCOPES

CLIENT = GoogleClient(id="fake-client-id", secret="fake-client-secret")
NOW = datetime(2026, 12, 8, 10, 0, 0, tzinfo=UTC)
NOW_MS = 1796724000000
ALL_SCOPES = " ".join(REQUESTED_SCOPES)


def token_response(**overrides):
    response = {
        "access_token": "fake-access",
        "refresh_token": "fake-refresh",
        "expires_in": 3599,
        "scope": ALL_SCOPES,
        "token_type": "Bearer",
    }
    response.update(overrides)
    return {key: value for key, value in response.items() if value is not None}


def run(listener=None, browser=None, endpoint=None, *, random=None, timeout=300.0, pictures=None):
    listener = listener or FakeListener(Callback(code="fake-code"))
    browser = browser or FakeBrowser()
    endpoint = endpoint or FakeTokenEndpoint([token_response()])
    result = connect(
        CLIENT,
        fake_ports(listener, browser, endpoint, pictures),
        clock=fixed_clock(NOW),
        timeout=timeout,
        random=random or seeded_tokens(1),
    )
    return result, listener, browser, endpoint


def query(url):
    return {key: values[0] for key, values in parse_qs(urlsplit(url).query).items()}


def test_now_constant_matches_clock():
    assert int(NOW.timestamp() * 1000) == NOW_MS


def test_authorization_url_parameters():
    _, listener, browser, endpoint = run()

    (url,) = browser.urls
    params = query(url)
    verifier = endpoint.forms[0]["code_verifier"]
    expected_challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert params == {
        "client_id": "fake-client-id",
        "redirect_uri": "http://127.0.0.1:53682/",
        "response_type": "code",
        "scope": ALL_SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "code_challenge_method": "S256",
        "code_challenge": expected_challenge,
        "state": listener.states[0],
    }
    assert listener.states[0]


def test_listener_bound_to_loopback_and_closed_after_success():
    _, listener, _, _ = run(timeout=12.5)

    assert listener.bound_host == "127.0.0.1"
    assert listener.timeouts == [12.5]
    assert listener.closed


def test_state_and_verifier_fresh_per_attempt_and_verifier_length_in_range():
    random = seeded_tokens(3)
    _, first_listener, _, first_endpoint = run(random=random)
    _, second_listener, _, second_endpoint = run(random=random)

    first_verifier = first_endpoint.forms[0]["code_verifier"]
    second_verifier = second_endpoint.forms[0]["code_verifier"]
    assert first_listener.states != second_listener.states
    assert first_verifier != second_verifier
    assert 43 <= len(first_verifier) <= 128
    assert first_listener.states[0] not in (first_verifier, second_verifier)


def test_default_random_source_gives_verifier_within_bounds():
    endpoint = FakeTokenEndpoint([token_response()])
    connect(CLIENT, fake_ports(endpoint=endpoint), clock=fixed_clock(NOW))

    assert 43 <= len(endpoint.forms[0]["code_verifier"]) <= 128


def test_browser_unavailable_closes_listener_and_sends_nothing():
    result, listener, _, endpoint = run(browser=FakeBrowser(opens=False))

    assert result == Failed("browser_unavailable")
    assert listener.closed
    assert listener.states == []
    assert endpoint.forms == []


@pytest.mark.parametrize(
    ("listener", "browser", "expected"),
    [
        (FakeListener(bind_error=OSError(10013, "denied")), None, Failed("listener_unavailable")),
        (FakeListener(wait_error=OSError("select")), None, Failed("listener_unavailable")),
        (None, FakeBrowser(error=OSError("no display")), Failed("browser_unavailable")),
    ],
    ids=["bind", "wait", "browser"],
)
def test_operational_errors_become_failures_and_close_listener(listener, browser, expected):
    result, used, _, endpoint = run(listener=listener, browser=browser)

    assert result == expected
    assert used.closed
    assert endpoint.forms == []


@pytest.mark.parametrize(
    ("callback", "expected"),
    [
        (Callback(error="access_denied"), Failed("denied")),
        (Callback(error="invalid_scope"), Failed("authorization_failed", "invalid_scope")),
        (None, Failed("timeout")),
    ],
)
def test_callback_failures(callback, expected):
    result, listener, _, endpoint = run(FakeListener(callback))

    assert result == expected
    assert listener.closed
    assert endpoint.forms == []


def test_exchange_form_uses_code_verifier_client_and_same_redirect():
    _, _, browser, endpoint = run()

    (form,) = endpoint.forms
    assert form == {
        "grant_type": "authorization_code",
        "code": "fake-code",
        "code_verifier": form["code_verifier"],
        "client_id": "fake-client-id",
        "client_secret": "fake-client-secret",
        "redirect_uri": query(browser.urls[0])["redirect_uri"],
    }


@pytest.mark.parametrize("expires_in", [0.5, 1, 3599, 86400])
def test_expiry_date_is_now_plus_expires_in(expires_in):
    result, *_ = run(endpoint=FakeTokenEndpoint([token_response(expires_in=expires_in)]))

    assert result.token["expiry_date"] == NOW_MS + expires_in * 1000


def test_token_object_keeps_scope_verbatim_and_only_known_fields():
    scope = f"  {REQUESTED_SCOPES[0]}  openid "
    response = token_response(scope=scope, id_token="extra")
    result, *_ = run(endpoint=FakeTokenEndpoint([response]))

    assert result == Connected(
        token={
            "access_token": "fake-access",
            "refresh_token": "fake-refresh",
            "expiry_date": NOW_MS + 3599000,
            "scope": scope,
            "token_type": "Bearer",
        },
        missing=result.missing,
    )
    assert list(result.token) == [
        "access_token",
        "refresh_token",
        "expiry_date",
        "scope",
        "token_type",
    ]


def test_scope_missing_from_response_treated_as_nothing_granted():
    result, *_ = run(endpoint=FakeTokenEndpoint([token_response(scope=None)]))

    assert result.token["scope"] == ""
    assert set(result.missing) == {"calendar", "gmail", "drive"}


def test_exchange_failure_carries_only_error_code():
    error = TokenEndpointError("invalid_grant")
    result, *_ = run(endpoint=FakeTokenEndpoint([error]))

    assert result == Failed("exchange_failed", "invalid_grant")


def test_exchange_failure_without_code():
    result, *_ = run(endpoint=FakeTokenEndpoint([TokenEndpointError()]))

    assert result == Failed("exchange_failed")


def test_network_failure_is_exchange_failed():
    result, *_ = run(endpoint=FakeTokenEndpoint([EndpointUnreachable()]))

    assert result == Failed("exchange_failed")


@pytest.mark.parametrize("refresh", [None, ""])
def test_missing_refresh_token(refresh):
    result, *_ = run(endpoint=FakeTokenEndpoint([token_response(refresh_token=refresh)]))

    assert result == Failed("no_refresh_token")


def test_partial_grant_is_connected_with_missing_scopes_per_service():
    granted = " ".join(s for s in REQUESTED_SCOPES if "gmail" not in s)
    result, *_ = run(endpoint=FakeTokenEndpoint([token_response(scope=granted)]))

    assert isinstance(result, Connected)
    assert result.missing == {
        "gmail": [
            "https://www.googleapis.com/auth/gmail.modify",
            "https://www.googleapis.com/auth/gmail.settings.basic",
        ]
    }


def test_full_grant_has_empty_missing_report():
    result, *_ = run()

    assert result.missing == {}


def test_failure_never_echoes_secret_values():
    result, *_ = run(endpoint=FakeTokenEndpoint([TokenEndpointError("invalid_grant")]))

    assert "fake-code" not in repr(result)
    assert "fake-client-secret" not in repr(result)


def test_connected_repr_hides_tokens():
    result, *_ = run()

    assert "fake-access" not in repr(result)
    assert "fake-refresh" not in repr(result)


def test_flow_has_no_file_writing_collaborator(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))

    run()

    assert list(tmp_path.iterdir()) == []


def test_default_timeout_is_300_seconds():
    listener = FakeListener(Callback(code="c"))
    connect(CLIENT, fake_ports(listener, endpoint=FakeTokenEndpoint([token_response()])))

    assert listener.timeouts == [300.0]


def test_default_clock_is_current_utc_time():
    endpoint = FakeTokenEndpoint([token_response(expires_in=1)])
    before = int(datetime.now(UTC).timestamp() * 1000)

    result = connect(CLIENT, fake_ports(endpoint=endpoint))

    after = int(datetime.now(UTC).timestamp() * 1000)
    assert before + 1000 <= result.token["expiry_date"] <= after + 1000


def test_callback_without_code_or_error_is_authorization_failed():
    result, _, _, endpoint = run(FakeListener(Callback()))

    assert result == Failed("authorization_failed")
    assert endpoint.forms == []


def test_missing_access_token_and_expires_in_is_exchange_failed():
    response = token_response(access_token=None, expires_in=None)
    result, *_ = run(endpoint=FakeTokenEndpoint([response]))

    assert result == Failed("exchange_failed")


@pytest.mark.parametrize("field", ["access_token", "refresh_token", "expires_in"])
@pytest.mark.parametrize("value", [None, "", 0, -1, True, [], {}])
def test_invalid_token_fields_fail_without_writing_files(tmp_path, monkeypatch, field, value):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    response = token_response()
    response[field] = value

    result, listener, *_ = run(endpoint=FakeTokenEndpoint([response]))

    reason = "no_refresh_token" if field == "refresh_token" else "exchange_failed"
    assert result == Failed(reason)
    assert listener.closed
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("field", ["access_token", "refresh_token", "expires_in"])
def test_missing_required_token_field_fails(field):
    response = token_response()
    del response[field]

    result, *_ = run(endpoint=FakeTokenEndpoint([response]))

    reason = "no_refresh_token" if field == "refresh_token" else "exchange_failed"
    assert result == Failed(reason)


@pytest.mark.parametrize("value", ["3599", float("nan"), float("inf"), -float("inf")])
def test_non_numeric_or_non_finite_expiry_is_exchange_failed(value):
    result, *_ = run(endpoint=FakeTokenEndpoint([token_response(expires_in=value)]))

    assert result == Failed("exchange_failed")


@pytest.mark.parametrize("response", [None, [], "fake-response"])
def test_non_object_token_response_is_exchange_failed(response):
    result, *_ = run(endpoint=FakeTokenEndpoint([response]))

    assert result == Failed("exchange_failed")


@pytest.mark.parametrize("value", [Connected(token={}, missing={}), Failed("timeout")])
def test_results_are_immutable(value):
    with pytest.raises(AttributeError):
        value.reason = "x"


def test_id_token_claims_become_the_profile_with_the_picture_downloaded_once():
    pictures = FakePictures()
    token = id_token({"name": "Ana", "picture": PICTURE})
    endpoint = FakeTokenEndpoint([token_response(id_token=token)])

    result, *_ = run(endpoint=endpoint, pictures=pictures)

    assert result.profile == Profile(
        name="Ana", picture="data:image/jpeg;base64," + base64.b64encode(JPEG).decode()
    )
    assert [url for url, _ in pictures.calls] == [PICTURE]
    assert "id_token" not in result.token


@pytest.mark.parametrize("value", [None, "not.a-jwt", 12])
def test_missing_or_malformed_id_token_still_connects_without_profile(value):
    pictures = FakePictures()
    result, *_ = run(
        endpoint=FakeTokenEndpoint([token_response(id_token=value)]), pictures=pictures
    )

    assert isinstance(result, Connected)
    assert result.profile is None
    assert pictures.calls == []


def test_failed_picture_download_still_connects_with_the_name():
    token = id_token({"name": "Ana", "picture": PICTURE})
    endpoint = FakeTokenEndpoint([token_response(id_token=token)])

    result, *_ = run(endpoint=endpoint, pictures=FakePictures(None))

    assert result.profile == Profile(name="Ana", picture=None)


def test_failed_exchange_downloads_nothing():
    pictures = FakePictures()

    run(endpoint=FakeTokenEndpoint([token_response(refresh_token="")]), pictures=pictures)

    assert pictures.calls == []
