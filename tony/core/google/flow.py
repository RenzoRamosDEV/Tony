import base64
import hashlib
import math
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

from tony.core.google.client import GoogleClient
from tony.core.google.ports import EndpointUnreachable, GooglePorts, TokenEndpointError
from tony.core.google.profile import Profile, read_profile
from tony.core.google.scopes import REQUESTED_SCOPES, missing_by_service

AUTHORIZATION_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
LOOPBACK_HOST = "127.0.0.1"
DEFAULT_TIMEOUT = 300.0
_STATE_BYTES = 24
# 64 random bytes give an 86-character verifier, inside RFC 7636's 43-128 range.
_VERIFIER_BYTES = 64


@dataclass(frozen=True)
class Connected:
    token: dict[str, Any] = field(repr=False)
    missing: dict[str, list[str]]
    profile: Profile | None = None


@dataclass(frozen=True)
class Failed:
    reason: str
    detail: str | None = None


def _now() -> datetime:
    return datetime.now(UTC)


def _challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def authorization_url(client: GoogleClient, redirect_uri: str, state: str, verifier: str) -> str:
    params = {
        "client_id": client.id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(REQUESTED_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "code_challenge_method": "S256",
        "code_challenge": _challenge(verifier),
        "state": state,
    }
    return f"{AUTHORIZATION_ENDPOINT}?{urlencode(params)}"


def connect(
    client: GoogleClient,
    ports: GooglePorts,
    *,
    clock: Callable[[], datetime] = _now,
    timeout: float = DEFAULT_TIMEOUT,
    random: Callable[[int], str] = secrets.token_urlsafe,
) -> Connected | Failed:
    """One blocking sign-in attempt; writes nothing, the caller persists the token and profile."""
    state = random(_STATE_BYTES)
    verifier = random(_VERIFIER_BYTES)
    listener = ports.listener()
    try:
        try:
            redirect_uri = f"http://{LOOPBACK_HOST}:{listener.bind(LOOPBACK_HOST)}/"
        except OSError:
            return Failed("listener_unavailable")
        try:
            opened = ports.browser(authorization_url(client, redirect_uri, state, verifier))
        except OSError:
            opened = False
        if not opened:
            return Failed("browser_unavailable")
        try:
            callback = listener.wait(state, timeout)
        except OSError:
            return Failed("listener_unavailable")
    finally:
        listener.close()
    if callback is None:
        return Failed("timeout")
    if callback.error == "access_denied":
        return Failed("denied")
    if callback.error or not callback.code:
        return Failed("authorization_failed", callback.error)
    form = {
        "grant_type": "authorization_code",
        "code": callback.code,
        "code_verifier": verifier,
        "client_id": client.id,
        "client_secret": client.secret,
        "redirect_uri": redirect_uri,
    }
    try:
        response = ports.endpoint.token(form)
    except TokenEndpointError as error:
        return Failed("exchange_failed", error.code)
    except EndpointUnreachable:
        return Failed("exchange_failed")
    if not isinstance(response, dict):
        return Failed("exchange_failed")
    if not isinstance(response.get("refresh_token"), str) or not response["refresh_token"]:
        return Failed("no_refresh_token")
    expires_in = response.get("expires_in")
    if (
        not isinstance(response.get("access_token"), str)
        or not response["access_token"]
        or not isinstance(expires_in, (int, float))
        or isinstance(expires_in, bool)
        or expires_in <= 0
        or (isinstance(expires_in, float) and not math.isfinite(expires_in))
    ):
        return Failed("exchange_failed")
    now_ms = int(clock().timestamp() * 1000)
    token = {
        "access_token": response["access_token"],
        "refresh_token": response["refresh_token"],
        "expiry_date": now_ms + int(expires_in * 1000),
        "scope": response.get("scope", ""),
        "token_type": "Bearer",
    }
    return Connected(
        token=token,
        missing=missing_by_service(token["scope"]),
        profile=read_profile(response.get("id_token"), ports.pictures),
    )
