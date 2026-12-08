import threading
from datetime import UTC, datetime

import pytest

from tests.fakes.google import (
    FakeBrowser,
    FakeListener,
    FakeTokenEndpoint,
    fixed_clock,
    seeded_tokens,
)
from tony.core.google.ports import Callback, EndpointUnreachable, TokenEndpointError


def test_listener_records_binding_and_returns_scripted_callback():
    listener = FakeListener(Callback(code="c"), port=53682)

    port = listener.bind("127.0.0.1")
    callback = listener.wait("s1", 5.0)
    listener.close()

    assert (port, listener.bound_host, callback) == (53682, "127.0.0.1", Callback(code="c"))
    assert (listener.states, listener.timeouts, listener.closed) == (["s1"], [5.0], True)


def test_listener_can_time_out():
    assert FakeListener(None).wait("s", 1.0) is None


def test_listener_blocks_until_released():
    gate = threading.Event()
    listener = FakeListener(Callback(code="c"), gate=gate)
    results = []
    waiter = threading.Thread(target=lambda: results.append(listener.wait("s", 1.0)))
    waiter.start()
    assert listener.waiting.wait(1.0)
    assert results == []
    gate.set()
    waiter.join(1.0)
    assert results == [Callback(code="c")]


def test_browser_records_urls_and_can_fail():
    browser = FakeBrowser()
    failing = FakeBrowser(opens=False)

    assert (browser("https://a"), failing("https://b")) == (True, False)
    assert (browser.urls, failing.urls) == (["https://a"], ["https://b"])


def test_token_endpoint_scripts_responses_and_errors_and_records_forms():
    endpoint = FakeTokenEndpoint(
        [{"access_token": "a"}, TokenEndpointError("invalid_grant"), EndpointUnreachable()]
    )

    assert endpoint.token({"k": "1"}) == {"access_token": "a"}
    with pytest.raises(TokenEndpointError) as raised:
        endpoint.token({"k": "2"})
    assert raised.value.code == "invalid_grant"
    with pytest.raises(EndpointUnreachable):
        endpoint.token({"k": "3"})
    assert endpoint.forms == [{"k": "1"}, {"k": "2"}, {"k": "3"}]


def test_token_endpoint_records_revocations_and_can_fail_them():
    endpoint = FakeTokenEndpoint(revoke_error=EndpointUnreachable())

    with pytest.raises(EndpointUnreachable):
        endpoint.revoke("r")
    assert endpoint.revoked == ["r"]


def test_fixed_clock_and_seeded_tokens_are_deterministic():
    moment = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)

    first, second = seeded_tokens(7), seeded_tokens(7)

    assert fixed_clock(moment)() == moment
    assert [first(16), first(16)] == [second(16), second(16)]
    assert first(16) != first(16)
