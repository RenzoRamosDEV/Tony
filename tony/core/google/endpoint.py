import json
from collections.abc import Mapping
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from tony.core.google.ports import EndpointUnreachable, TokenEndpointError

TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"


class GoogleTokenEndpoint:
    def __init__(
        self, *, token_url: str = TOKEN_URL, revoke_url: str = REVOKE_URL, timeout: float = 30
    ) -> None:
        self.token_url = token_url
        self.revoke_url = revoke_url
        self.timeout = timeout

    def token(self, form: Mapping[str, str]) -> dict[str, Any]:
        try:
            answer = json.loads(self._post(self.token_url, form))
        except json.JSONDecodeError:
            raise TokenEndpointError() from None
        if not isinstance(answer, dict):
            raise TokenEndpointError()
        return answer

    def revoke(self, token: str) -> None:
        self._post(self.revoke_url, {"token": token})

    def _post(self, url: str, form: Mapping[str, str]) -> bytes:
        request = Request(
            url,
            data=urlencode(form).encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return response.read()
        except HTTPError as error:
            body = _read_error_body(error)
        except (URLError, OSError, HTTPException):
            raise EndpointUnreachable() from None
        raise TokenEndpointError(_error_code(body))


def _read_error_body(error: HTTPError) -> bytes:
    try:
        return error.read()
    except (OSError, HTTPException):
        raise EndpointUnreachable() from None


def _error_code(body: bytes) -> str | None:
    try:
        answer = json.loads(body)
    except ValueError:
        return None
    code = answer.get("error") if isinstance(answer, dict) else None
    return code if isinstance(code, str) else None
