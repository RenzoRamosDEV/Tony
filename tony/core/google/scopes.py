_PREFIX = "https://www.googleapis.com/auth/"

SERVICE_SCOPES: dict[str, tuple[str, ...]] = {
    "calendar": (_PREFIX + "calendar",),
    "gmail": (_PREFIX + "gmail.modify", _PREFIX + "gmail.settings.basic"),
    "drive": (_PREFIX + "drive.readonly", _PREFIX + "spreadsheets"),
}

# Only for the ID token's name and picture claims; no service needs them.
IDENTITY_SCOPES: tuple[str, ...] = ("openid", "profile")

REQUESTED_SCOPES: tuple[str, ...] = (
    *(scope for scopes in SERVICE_SCOPES.values() for scope in scopes),
    *IDENTITY_SCOPES,
)


def missing_by_service(granted: str | None) -> dict[str, list[str]]:
    """Services lacking at least one scope, with the scopes they lack; complete ones omitted."""
    have = set((granted or "").split())
    report = {
        service: [scope for scope in scopes if scope not in have]
        for service, scopes in SERVICE_SCOPES.items()
    }
    return {service: missing for service, missing in report.items() if missing}
