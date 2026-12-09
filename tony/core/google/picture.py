from http.client import HTTPException
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, build_opener

DEFAULT_TIMEOUT = 10.0


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


_OPENER = build_opener(_NoRedirects)


def download_picture(
    url: str, limit: int, *, timeout: float = DEFAULT_TIMEOUT
) -> tuple[str, bytes] | None:
    """GET `url` reading at most `limit + 1` bytes; None on any failure or redirect, so the
    caller's host check also holds for the bytes it gets."""
    try:
        with _OPENER.open(url, timeout=timeout) as response:
            return response.headers.get("Content-Type", ""), response.read(limit + 1)
    except (URLError, OSError, HTTPException, ValueError):
        return None
