import base64
import json
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from tony.core.google.ports import PictureDownloader

MAX_PICTURE_BYTES = 1024 * 1024
_PICTURE_HOST_SUFFIX = ".googleusercontent.com"
_RASTER_TYPES = frozenset({"image/jpeg", "image/png", "image/gif", "image/webp"})


@dataclass(frozen=True)
class Profile:
    name: str | None = field(repr=False)
    picture: str | None = field(repr=False)


def identity_claims(id_token: object) -> tuple[str | None, str | None] | None:
    """The `name` and `picture` claims of an ID token, or None when it is unreadable.

    The signature is not checked: the token comes straight from Google's token endpoint over
    TLS, which OpenID Connect Core 3.1.3.7 accepts in place of signature validation.
    """
    if not isinstance(id_token, str) or id_token.count(".") != 2:
        return None
    payload = id_token.split(".")[1]
    try:
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except ValueError:
        return None
    if not isinstance(claims, dict):
        return None
    return _text(claims.get("name")), _text(claims.get("picture"))


def picture_data_url(url: object, download: PictureDownloader) -> str | None:
    if not isinstance(url, str) or not _trusted(url):
        return None
    answer = download(url, MAX_PICTURE_BYTES)
    if answer is None:
        return None
    content_type, body = answer
    media = content_type.split(";")[0].strip().lower()
    if media not in _RASTER_TYPES or not body or len(body) > MAX_PICTURE_BYTES:
        return None
    return f"data:{media};base64,{base64.b64encode(body).decode()}"


def read_profile(id_token: object, download: PictureDownloader) -> Profile | None:
    claims = identity_claims(id_token)
    if claims is None:
        return None
    name, url = claims
    picture = picture_data_url(url, download) if url else None
    if name is None and picture is None:
        return None
    return Profile(name=name, picture=picture)


def _trusted(url: str) -> bool:
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme == "https" and (parts.hostname or "").endswith(_PICTURE_HOST_SUFFIX)


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None
