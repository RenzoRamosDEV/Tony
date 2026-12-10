import hashlib

import pytest

from tests.fakes.variables import secret_variables
from tony.core.google.client import GoogleClient, MissingClient, client_from

BOTH = "GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET"


def test_client_built_from_both_values():
    values = {"GOOGLE_CLIENT_ID": "id-1", "GOOGLE_CLIENT_SECRET": "s"}
    client = client_from(secret_variables(values))

    assert client == GoogleClient(id="id-1", secret="s")


@pytest.mark.parametrize(
    ("values", "detail"),
    [
        ({"GOOGLE_CLIENT_SECRET": "s"}, "GOOGLE_CLIENT_ID"),
        ({"GOOGLE_CLIENT_ID": "i"}, "GOOGLE_CLIENT_SECRET"),
        ({}, BOTH),
        ({"GOOGLE_CLIENT_ID": "", "GOOGLE_CLIENT_SECRET": "s"}, "GOOGLE_CLIENT_ID"),
        ({"GOOGLE_CLIENT_ID": "i", "GOOGLE_CLIENT_SECRET": ""}, "GOOGLE_CLIENT_SECRET"),
        ({"GOOGLE_CLIENT_ID": "", "GOOGLE_CLIENT_SECRET": ""}, BOTH),
    ],
)
def test_missing_or_empty_values_are_named_id_first(values, detail):
    result = client_from(secret_variables(values))

    assert isinstance(result, MissingClient)
    assert result.detail == detail


def test_fingerprint_is_first_twelve_hex_of_sha256_of_id():
    client = GoogleClient(id="id-1", secret="s")

    assert client.fingerprint == hashlib.sha256(b"id-1").hexdigest()[:12]
    assert len(client.fingerprint) == 12


def test_fingerprint_differs_for_different_ids_and_ignores_secret():
    assert GoogleClient("a", "s").fingerprint != GoogleClient("b", "s").fingerprint
    assert GoogleClient("a", "s").fingerprint == GoogleClient("a", "t").fingerprint


def test_secret_not_in_repr():
    assert "top-secret" not in repr(GoogleClient("a", "top-secret"))


@pytest.mark.parametrize("value", [GoogleClient("a", "s"), MissingClient(("GOOGLE_CLIENT_ID",))])
def test_results_are_immutable(value):
    with pytest.raises(AttributeError):
        value.id = "x"
