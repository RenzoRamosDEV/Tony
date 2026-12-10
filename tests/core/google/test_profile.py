import base64

import pytest

from tests.fakes.google import JPEG, PICTURE, FakePictures, id_token
from tony.core.google.profile import (
    MAX_PICTURE_BYTES,
    Profile,
    identity_claims,
    picture_data_url,
    read_profile,
)

JPEG_URL = "data:image/jpeg;base64," + base64.b64encode(JPEG).decode()


def segment(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def test_claims_are_read_from_the_payload():
    assert identity_claims(id_token({"name": "Ana", "picture": PICTURE})) == ("Ana", PICTURE)


@pytest.mark.parametrize("name", ["José Ñúñez", *("x" * size for size in range(1, 13))])
def test_payload_without_padding_of_any_length_decodes(name):
    assert identity_claims(id_token({"name": name})) == (name, None)


@pytest.mark.parametrize(
    ("claims", "expected"),
    [
        ({}, (None, None)),
        ({"name": "", "picture": ""}, (None, None)),
        ({"name": 7, "picture": ["x"]}, (None, None)),
        ({"name": None, "picture": PICTURE}, (None, PICTURE)),
    ],
)
def test_absent_empty_or_non_text_claims_are_none(claims, expected):
    assert identity_claims(id_token(claims)) == expected


@pytest.mark.parametrize(
    "token",
    [
        None,
        42,
        "",
        "only-one-part",
        "two.parts",
        "a.b.c.d",
        "a.!!!.c",
        "a.ñ.c",
        f"a.{segment(b'not json')}.c",
        f"a.{segment(b'[1, 2]')}.c",
        f"a.{segment(bytes([0xFF, 0xFE]))}.c",
    ],
    ids=[
        "none",
        "int",
        "empty",
        "one-part",
        "two-parts",
        "four-parts",
        "bad-base64",
        "non-ascii",
        "not-json",
        "json-array",
        "not-utf8",
    ],
)
def test_malformed_id_token_gives_no_claims(token):
    assert identity_claims(token) is None


def test_picture_becomes_a_data_url_fetched_once_with_the_cap():
    pictures = FakePictures()

    assert picture_data_url(PICTURE, pictures) == JPEG_URL
    assert pictures.calls == [(PICTURE, MAX_PICTURE_BYTES)]


def test_cap_is_one_mebibyte():
    assert MAX_PICTURE_BYTES == 1024 * 1024


@pytest.mark.parametrize(
    "url",
    [
        "http://lh3.googleusercontent.com/a/photo",
        "https://evil.example.com/a/photo",
        "https://googleusercontent.com/a/photo",
        "https://lh3.googleusercontent.com.evil.example/a/photo",
        "https://evilgoogleusercontent.com/a/photo",
        "ftp://lh3.googleusercontent.com/a/photo",
        "https://[bad",
        "https://lh3.googleusercontent.com]/a/photo",
        "",
        None,
        7,
    ],
)
def test_untrusted_picture_urls_are_never_fetched(url):
    pictures = FakePictures()

    assert picture_data_url(url, pictures) is None
    assert pictures.calls == []


def test_malformed_picture_url_keeps_the_name_without_picture():
    pictures = FakePictures()
    token = id_token({"name": "Ana", "picture": "https://[bad"})

    assert read_profile(token, pictures) == Profile(name="Ana", picture=None)
    assert pictures.calls == []


def test_host_match_ignores_case():
    url = "https://LH3.GoogleUserContent.com/a/photo"

    assert picture_data_url(url, FakePictures()) == JPEG_URL


def test_body_at_the_cap_is_accepted_and_one_byte_over_is_refused():
    exact = b"x" * MAX_PICTURE_BYTES

    assert picture_data_url(PICTURE, FakePictures(("image/png", exact))) == (
        "data:image/png;base64," + base64.b64encode(exact).decode()
    )
    assert picture_data_url(PICTURE, FakePictures(("image/png", exact + b"x"))) is None


@pytest.mark.parametrize(
    "answer",
    [
        None,
        ("image/jpeg", b""),
        ("image/svg+xml", b"<svg/>"),
        ("text/html", b"<html>"),
        ("", JPEG),
    ],
    ids=["unavailable", "empty", "svg", "html", "no-type"],
)
def test_unusable_downloads_give_no_picture(answer):
    assert picture_data_url(PICTURE, FakePictures(answer)) is None


@pytest.mark.parametrize("kind", ["image/jpeg", "image/png", "image/gif", "image/webp"])
def test_each_raster_type_is_accepted(kind):
    assert picture_data_url(PICTURE, FakePictures((kind, JPEG))).startswith(f"data:{kind};base64,")


def test_content_type_parameters_and_case_are_dropped():
    answer = ("Image/PNG; charset=binary", JPEG)

    assert picture_data_url(PICTURE, FakePictures(answer)).startswith("data:image/png;base64,")


def test_profile_has_name_and_downloaded_picture():
    token = id_token({"name": "Ana", "picture": PICTURE})

    assert read_profile(token, FakePictures()) == Profile(name="Ana", picture=JPEG_URL)


def test_name_without_picture_claim_fetches_nothing():
    pictures = FakePictures()

    assert read_profile(id_token({"name": "Ana"}), pictures) == Profile(name="Ana", picture=None)
    assert pictures.calls == []


def test_failed_download_keeps_the_name():
    token = id_token({"name": "Ana", "picture": PICTURE})

    assert read_profile(token, FakePictures(None)) == Profile(name="Ana", picture=None)


def test_picture_without_name_is_a_profile():
    token = id_token({"picture": PICTURE})

    assert read_profile(token, FakePictures()) == Profile(name=None, picture=JPEG_URL)


@pytest.mark.parametrize("token", [None, "garbage", id_token({}), id_token({"email": "a@b"})])
def test_nothing_usable_is_no_profile(token):
    assert read_profile(token, FakePictures(None)) is None


def test_profile_repr_hides_name_and_picture():
    text = repr(Profile(name="Ana", picture=JPEG_URL))

    assert "Ana" not in text and "base64" not in text


def test_profile_is_immutable():
    with pytest.raises(AttributeError):
        Profile(name="Ana", picture=None).name = "Eva"  # type: ignore[misc]
