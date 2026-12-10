import hashlib
from dataclasses import dataclass, field

from tony.core.config.secrets import Variables

CLIENT_ID_VARIABLE = "GOOGLE_CLIENT_ID"
CLIENT_SECRET_VARIABLE = "GOOGLE_CLIENT_SECRET"


@dataclass(frozen=True)
class GoogleClient:
    id: str
    secret: str = field(repr=False)

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(self.id.encode()).hexdigest()[:12]


@dataclass(frozen=True)
class MissingClient:
    names: tuple[str, ...]

    @property
    def detail(self) -> str:
        return " ".join(self.names)


def client_from(variables: Variables) -> GoogleClient | MissingClient:
    names = (CLIENT_ID_VARIABLE, CLIENT_SECRET_VARIABLE)
    missing = tuple(name for name in names if not variables.values.get(name))
    if missing:
        return MissingClient(missing)
    return GoogleClient(
        id=variables.values[CLIENT_ID_VARIABLE],
        secret=variables.values[CLIENT_SECRET_VARIABLE],
    )
