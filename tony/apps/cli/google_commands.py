import os
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Annotated, NoReturn

import typer

from tony.core.config.placeholders import SecretMasker
from tony.core.config.secrets import ENV_FILE, load_variables, masker_for, resolve_home
from tony.core.google.client import MissingClient, client_from
from tony.core.google.files import GoogleFiles, WriteFailed
from tony.core.google.flow import Failed, connect
from tony.core.google.ports import GooglePorts
from tony.core.google.scopes import SERVICE_SCOPES
from tony.core.google.status import GoogleStatus, disconnect, inspect

GooglePortsFactory = Callable[[], GooglePorts]
FAILED = 1
RECONNECT = "Ejecuta tony google connect."
OLD_FILES = (
    ".gmail-mcp",
    ".config/google-calendar-mcp",
    ".config/tony/gdrive-mcp",
    ".config/tony/google-calendar-credentials.json",
)
STRAY_NOTE = "se borrará en la próxima conexión"
STATE_LINES = {
    "expired": f"La conexión con Google ha caducado. {RECONNECT}",
    "unverified": "renovación sin verificar: error de red",
    "client_changed": f"El cliente de Google ha cambiado; hay que reconectar. {RECONNECT}",
    "incomplete": f"La conexión con Google está incompleta. {RECONNECT}",
    "valid": "renovación válida",
}


class _Context:
    def __init__(self) -> None:
        variables = load_variables(resolve_home(), os.environ)
        self.masker: SecretMasker = masker_for(variables)
        self.client = client_from(variables)
        self.home = Path(variables.values["HOME"])
        self.files = GoogleFiles.under_home(self.home)

    def say(self, line: str, *, err: bool = False) -> None:
        typer.echo(self.masker.mask(line), err=err)

    def fail(self, reason: str, detail: str | None = None) -> NoReturn:
        self.say(f"tony: google: {reason}" + (f" ({detail})" if detail else ""), err=True)
        raise typer.Exit(FAILED)


def add_google_app(
    app: typer.Typer, *, ports_factory: GooglePortsFactory, now: Callable[[], datetime]
) -> None:
    google_app = typer.Typer(no_args_is_help=True, help="Sign Tony in to Google once.")
    app.add_typer(google_app, name="google")

    @google_app.command("connect")
    def google_connect() -> None:
        """Sign in to Google in the browser and write the credentials for the Google servers."""
        context = _Context()
        client = context.client
        if isinstance(client, MissingClient):
            context.fail("not_configured", f"falta {client.detail} en {ENV_FILE}")
        context.say("Abriendo el navegador para autorizar a Tony en Google…")
        context.say("Esperando la autorización…")
        result = connect(client, ports_factory(), clock=now)
        if isinstance(result, Failed):
            context.fail(result.reason, result.detail)
        try:
            context.files.write(client, result.token, now(), result.profile)
        except WriteFailed:
            context.fail("write_failed")
        context.say("Google conectado")
        for service, scopes in result.missing.items():
            context.say(f"{service}: faltan permisos {' '.join(scopes)}")
        old = [str(context.home / path) for path in OLD_FILES if (context.home / path).exists()]
        if old:
            context.say(
                "Los archivos antiguos de Google por servidor ya no se usan, puedes borrarlos: "
                + ", ".join(old)
            )

    @google_app.command("status")
    def google_status() -> None:
        """Show the Google connection, its scopes per service and whether the refresh works."""
        context = _Context()
        status = inspect(context.files, context.client, ports_factory().endpoint)
        for line in _status_lines(status):
            context.say(line)
        if not status.healthy:
            raise typer.Exit(FAILED)

    @google_app.command("disconnect")
    def google_disconnect(
        revoke: Annotated[
            bool, typer.Option("--revoke", help="Revoke Tony's access in Google first.")
        ] = False,
    ) -> None:
        """Remove the Google credential files Tony wrote."""
        context = _Context()
        result = disconnect(context.files, ports_factory().endpoint, revoke=revoke)
        if result.revoke_failed:
            context.say("tony: google: no se pudo revocar el acceso en Google", err=True)
        if not result.removed and not result.failed:
            context.say("Tony no estaba conectado a Google")
            return
        if not result.failed:
            context.say("Conexión con Google eliminada")
        for path in result.removed:
            context.say(f"borrado {path}")
        for path in result.failed:
            context.say(f"tony: google: no se pudo borrar {path}", err=True)
        if result.failed:
            raise typer.Exit(FAILED)


def _status_lines(status: GoogleStatus) -> list[str]:
    if status.state == "not_connected":
        lines = [f"Tony no está conectado a Google. {RECONNECT}"]
        if len(status.lacking) < len(SERVICE_SCOPES):
            lines.append(f"sin token: {' '.join(status.lacking)}")
    elif status.state == "incomplete":
        lines = [STATE_LINES["incomplete"]]
    else:
        lines = [f"Conectado a Google desde {status.connected_at}"]
        for service in SERVICE_SCOPES:
            missing = status.missing_scopes.get(service)
            lines.append(f"{service} faltan {' '.join(missing)}" if missing else f"{service} ok")
        if status.state == "invalid":
            lines.append(f"Archivos de Google no válidos ({status.problem}). {RECONNECT}")
        elif status.state == "not_configured":
            lines.append(f"Falta {status.problem} en {ENV_FILE}")
        else:
            lines.append(STATE_LINES[status.state])
    lines += [f"archivo sobrante {path}: {STRAY_NOTE}" for path in status.strays]
    return lines
