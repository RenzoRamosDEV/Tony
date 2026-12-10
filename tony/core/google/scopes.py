_PREFIX = "https://www.googleapis.com/auth/"

SERVICE_SCOPES: dict[str, tuple[str, ...]] = {
    "calendar": (_PREFIX + "calendar",),
    "gmail": (_PREFIX + "gmail.modify", _PREFIX + "gmail.settings.basic"),
    "drive": (_PREFIX + "drive.readonly", _PREFIX + "spreadsheets"),
}

REQUESTED_SCOPES: tuple[str, ...] = tuple(
    scope for scopes in SERVICE_SCOPES.values() for scope in scopes
)


def missing_by_service(granted: str | None) -> dict[str, list[str]]:
    """Services lacking at least one scope, with the scopes they lack; complete ones omitted."""
    have = set((granted or "").split())
    report = {
        service: [scope for scope in scopes if scope not in have]
        for service, scopes in SERVICE_SCOPES.items()
    }
    return {service: missing for service, missing in report.items() if missing}
