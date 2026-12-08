from datetime import UTC, datetime


def utc_stamp(moment: datetime) -> str:
    """Sortable UTC text for SQLite columns: always with microseconds and an explicit offset."""
    return moment.astimezone(UTC).isoformat(timespec="microseconds")
