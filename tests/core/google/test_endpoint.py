import socket
from urllib.parse import parse_qs

import pytest

from tests.fakes.google import Misbehaving, RecordingEndpoint
from tony.core.google.endpoint import GoogleTokenEndpoint
from tony.core.google.ports import EndpointUnreachable, TokenEndpointError

FORM_TYPE = "application/x-www-form-urlencoded"
EXCHANGE = {
    "grant_type": "authorization_code",
    "code": "the-code",
    "code_verifier": "the-verifier",
    "client_id": "cid",
    "client_secret": "csecret",
    "redirect_uri": "http://127.0.0.1:1/",
}
REFRESH = {
    "grant_type": "refresh_token",
    "refresh_token": "the-refresh",
    "client_id": "cid",
    "client_secret": "csecret",
}


def endpoint_for(server):
    return GoogleTokenEndpoint(
        token_url=f"{server.url}/token", revoke_url=f"{server.url}/revoke", timeout=5
    )


def decoded(body):
    return {key: values[0] for key, values in parse_qs(body).items()}


@pytest.mark.parametrize("form", [EXCHANGE, REFRESH])
def test_token_posts_form_and_parses_json(form):
    with RecordingEndpoint([(200, b'{"access_token": "a", "expires_in": 5}')]) as server:
        answer = endpoint_for(server).token(form)

    ((path, content_type, body),) = server.requests
    assert answer == {"access_token": "a", "expires_in": 5}
    assert (path, content_type) == ("/token", FORM_TYPE)
    assert decoded(body) == form


def test_revoke_posts_token_form():
    with RecordingEndpoint([(200, b"{}")]) as server:
        endpoint_for(server).revoke("the-refresh")

    assert server.requests == [("/revoke", FORM_TYPE, "token=the-refresh")]


def test_error_response_raises_with_only_the_error_code():
    body = b'{"error": "invalid_grant", "error_description": "code=the-code the-verifier"}'
    with RecordingEndpoint([(400, body)]) as server, pytest.raises(TokenEndpointError) as raised:
        endpoint_for(server).token(EXCHANGE)

    assert raised.value.code == "invalid_grant"
    assert_no_form_values(raised.value)


@pytest.mark.parametrize(
    "body", [b"<html>oops the-code</html>", b'["invalid_grant"]', b'{"error": 7}']
)
def test_error_without_usable_code(body):
    with RecordingEndpoint([(500, body)]) as server, pytest.raises(TokenEndpointError) as raised:
        endpoint_for(server).token(EXCHANGE)

    assert raised.value.code is None
    assert_no_form_values(raised.value)


@pytest.mark.parametrize("body", [b"not json", b'["a"]'])
def test_success_without_json_object_raises_without_code(body):
    with RecordingEndpoint([(200, body)]) as server, pytest.raises(TokenEndpointError) as raised:
        endpoint_for(server).token(EXCHANGE)

    assert raised.value.code is None


def test_revoke_failure_raises_token_endpoint_error():
    with RecordingEndpoint([(400, b'{"error": "invalid_token"}')]) as server:
        with pytest.raises(TokenEndpointError) as raised:
            endpoint_for(server).revoke("the-refresh")

    assert raised.value.code == "invalid_token"


def test_connection_refused_raises_unreachable():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    endpoint = GoogleTokenEndpoint(
        token_url=f"http://127.0.0.1:{port}/token",
        revoke_url=f"http://127.0.0.1:{port}/revoke",
        timeout=3,
    )

    with pytest.raises(EndpointUnreachable) as raised:
        endpoint.token(EXCHANGE)
    with pytest.raises(EndpointUnreachable):
        endpoint.revoke("the-refresh")
    assert_no_form_values(raised.value)


def truncated_success():
    return Misbehaving(200, b'{"access_token": "the-', declared=200)


def stalled_error():
    return Misbehaving(400, b'{"error": "invalid_grant"}', declared=26, stall=0.6)


@pytest.mark.parametrize("answer", [truncated_success, stalled_error], ids=["truncated", "stalled"])
def test_broken_body_raises_unreachable_for_token_and_revoke(answer):
    with RecordingEndpoint([answer(), answer()]) as server:
        endpoint = GoogleTokenEndpoint(
            token_url=f"{server.url}/token", revoke_url=f"{server.url}/revoke", timeout=0.3
        )
        with pytest.raises(EndpointUnreachable) as raised:
            endpoint.token(EXCHANGE)
        with pytest.raises(EndpointUnreachable):
            endpoint.revoke("the-refresh")

    assert_no_form_values(raised.value)


def test_defaults_target_google():
    endpoint = GoogleTokenEndpoint()

    assert endpoint.token_url == "https://oauth2.googleapis.com/token"
    assert endpoint.revoke_url == "https://oauth2.googleapis.com/revoke"
    assert endpoint.timeout == 30


def assert_no_form_values(error):
    text = f"{error!s} {error!r} {error.__cause__!r} {error.__context__!r}"
    for value in ("the-code", "the-verifier", "csecret", "the-refresh"):
        assert value not in text
