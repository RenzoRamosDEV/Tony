import pytest

from tony.core.google.scopes import REQUESTED_SCOPES, missing_by_service

P = "https://www.googleapis.com/auth/"
CALENDAR = P + "calendar"
GMAIL_MODIFY = P + "gmail.modify"
GMAIL_SETTINGS = P + "gmail.settings.basic"
DRIVE = P + "drive.readonly"
SHEETS = P + "spreadsheets"
ALL = [CALENDAR, GMAIL_MODIFY, GMAIL_SETTINGS, DRIVE, SHEETS]


def test_requested_scopes_are_the_five_service_scopes_then_openid_and_profile():
    assert REQUESTED_SCOPES == (*ALL, "openid", "profile")


def test_identity_scopes_are_not_required_by_any_service():
    assert missing_by_service(" ".join(ALL)) == {}


def test_all_granted_misses_nothing():
    assert missing_by_service(" ".join(ALL)) == {}


@pytest.mark.parametrize("granted", ["", None, "   "])
def test_nothing_granted_misses_every_service(granted):
    assert missing_by_service(granted) == {
        "calendar": [CALENDAR],
        "gmail": [GMAIL_MODIFY, GMAIL_SETTINGS],
        "drive": [DRIVE, SHEETS],
    }


@pytest.mark.parametrize(
    ("absent", "expected"),
    [
        ([CALENDAR], {"calendar": [CALENDAR]}),
        ([GMAIL_MODIFY, GMAIL_SETTINGS], {"gmail": [GMAIL_MODIFY, GMAIL_SETTINGS]}),
        ([DRIVE, SHEETS], {"drive": [DRIVE, SHEETS]}),
        ([SHEETS], {"drive": [SHEETS]}),
        ([GMAIL_SETTINGS], {"gmail": [GMAIL_SETTINGS]}),
    ],
)
def test_each_single_service_missing(absent, expected):
    granted = " ".join(scope for scope in ALL if scope not in absent)

    assert missing_by_service(granted) == expected


def test_spec_example_calendar_and_drive_readonly():
    assert missing_by_service(f"{CALENDAR} {DRIVE}") == {
        "gmail": [GMAIL_MODIFY, GMAIL_SETTINGS],
        "drive": [SHEETS],
    }


def test_unknown_extra_scope_is_ignored():
    assert missing_by_service(" ".join([*ALL, "openid", P + "userinfo.email"])) == {}
