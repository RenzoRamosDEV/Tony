import base64
import contextlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tony.core.google.client import GoogleClient
from tony.core.google.profile import Profile

_DIRECTORY_MODE = 0o700
_FILE_MODE = 0o600
_PICTURE_DATA_URL = re.compile(r"data:image/(?:png|jpeg|gif|webp);base64,(.+)")


class WriteFailed(Exception):
    pass


@dataclass(frozen=True)
class Removal:
    removed: tuple[Path, ...]
    failed: tuple[Path, ...]


@dataclass(frozen=True)
class Connection:
    connected_at: str
    scopes: str
    client_fingerprint: str


class GoogleFiles:
    """The credential files Tony writes for the Calendar, Gmail and Drive MCP servers."""

    def __init__(self, base: Path) -> None:
        self.base = base
        self.client_file = base / "oauth-client.json"
        self.connection_file = base / "connection.json"
        self.profile_file = base / "profile.json"
        self.token_files = {
            "calendar": base / "calendar" / "tokens.json",
            "gmail": base / "gmail" / "credentials.json",
            "drive": base / "gdrive" / ".gdrive-server-credentials.json",
        }
        self.stray_files = (
            base / "gmail" / "gcp-oauth.keys.json",
            base / "gdrive" / "gcp-oauth.keys.json",
            base / "calendar" / ".gcp-saved-tokens.json",
        )

    @classmethod
    def under_home(cls, home: Path) -> "GoogleFiles":
        return cls(home / ".config" / "tony" / "google")

    @property
    def owned_files(self) -> list[Path]:
        return [
            self.connection_file,
            self.client_file,
            *self.token_files.values(),
            self.profile_file,
        ]

    def write(
        self,
        client: GoogleClient,
        token: dict[str, Any],
        connected_at: datetime,
        profile: Profile | None = None,
    ) -> None:
        connection = {
            "connected_at": connected_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "scopes": str(token["scope"]).split(),
            "client_fingerprint": client.fingerprint,
        }
        installed = {
            "client_id": client.id,
            "client_secret": client.secret,
            "redirect_uris": ["http://localhost"],
        }
        try:
            # Dropping the marker first means a failure below reads as "incomplete",
            # never as the previous connection sitting over half-replaced tokens.
            self.connection_file.unlink(missing_ok=True)
            self._prepare_directories()
            _write_json(self.token_files["calendar"], {"normal": token})
            _write_json(self.token_files["gmail"], token)
            _write_json(self.token_files["drive"], token)
            _write_json(self.client_file, {"installed": installed})
            for stray in self.stray_files:
                stray.unlink(missing_ok=True)
            _write_json(self.connection_file, connection)
        except OSError as error:
            raise WriteFailed(type(error).__name__) from None
        self._save_profile(profile)

    def _save_profile(self, profile: Profile | None) -> None:
        """Best effort: the profile is cosmetic, so failing to save it never fails the connection,
        and a failed save leaves no profile rather than the previous account's."""
        if profile is not None:
            try:
                _write_json(self.profile_file, {"name": profile.name, "picture": profile.picture})
                return
            except OSError:
                pass
        with contextlib.suppress(OSError):
            self.profile_file.unlink(missing_ok=True)

    def _prepare_directories(self) -> None:
        for directory in (self.base, *(path.parent for path in self.token_files.values())):
            directory.mkdir(parents=True, exist_ok=True)
            if os.name == "posix":
                directory.chmod(_DIRECTORY_MODE)

    def strays(self) -> list[Path]:
        return [path for path in self.stray_files if path.exists()]

    def read_connection(self) -> Connection | None:
        data = _read_json(self.connection_file)
        try:
            return Connection(
                connected_at=data["connected_at"],
                scopes=" ".join(data["scopes"]),
                client_fingerprint=data["client_fingerprint"],
            )
        except (KeyError, TypeError):
            return None

    def read_profile(self) -> Profile | None:
        data = _read_json(self.profile_file) or {}
        name, picture = data.get("name"), data.get("picture")
        name = name if isinstance(name, str) and name else None
        if not _is_picture_data_url(picture):
            picture = None
        if name is None and picture is None:
            return None
        return Profile(name=name, picture=picture)

    def read_token(self, service: str) -> dict[str, Any] | None:
        data = _read_json(self.token_files[service])
        if service == "calendar" and data is not None:
            data = data.get("normal")
        return data if isinstance(data, dict) else None

    def read_client_file(self) -> dict[str, Any] | None:
        return _read_json(self.client_file)

    def remove(self) -> Removal:
        removed: list[Path] = []
        failed: list[Path] = []
        for path in self.owned_files:
            if not path.is_file():
                continue
            try:
                path.unlink()
            except OSError:
                failed.append(path)
            else:
                removed.append(path)
        return Removal(removed=tuple(removed), failed=tuple(failed))


def _is_picture_data_url(value: object) -> bool:
    match = _PICTURE_DATA_URL.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        return False
    try:
        base64.b64decode(match[1], validate=True)
    except ValueError:
        return False
    return True


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_json(target: Path, data: Any) -> None:
    descriptor, temp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(data, indent=2) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        if os.name == "posix":
            os.chmod(temp, _FILE_MODE)
        os.replace(temp, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp)
        raise
