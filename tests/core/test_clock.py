from datetime import UTC, datetime, timedelta, timezone

from tony.core.clock import utc_stamp


def test_aware_non_utc_moment_is_converted_to_utc():
    moment = datetime(2026, 1, 2, 4, 4, 5, 6, tzinfo=timezone(timedelta(hours=1)))
    assert utc_stamp(moment) == "2026-01-02T03:04:05.000006+00:00"


def test_microseconds_are_always_present():
    moment = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    assert utc_stamp(moment) == "2026-01-02T03:04:05.000000+00:00"
