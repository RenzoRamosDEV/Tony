import json
import sys
from collections.abc import Mapping

from mcp.client.stdio import StdioServerParameters

from tony.core.loader.tool_json import McpServer
from tony.core.mcp import isolated_exec
from tony.core.platform import IS_WINDOWS

BASE_VARIABLES = ("PATH", "HOME", "LANG", "LC_ALL")
# Windows processes, Node and Python included, do not start without the system ones.
WINDOWS_BASE_VARIABLES = (
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "WINDIR",
    "COMSPEC",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "HOME",
    "LANG",
    "LC_ALL",
)


def base_variables(windows: bool = IS_WINDOWS) -> tuple[str, ...]:
    """The host variables an isolated connector always inherits when they are set."""
    return WINDOWS_BASE_VARIABLES if windows else BASE_VARIABLES


def isolated_environment(
    server: McpServer, host: Mapping[str, str], *, windows: bool = IS_WINDOWS
) -> dict[str, str]:
    names = [*base_variables(windows), *server.isolation.env_allow]
    inherited = {name: host[name] for name in names if name in host}
    return {**inherited, **server.env}


def isolated_parameters(
    command: str, server: McpServer, host: Mapping[str, str]
) -> StdioServerParameters:
    environment = json.dumps(isolated_environment(server, host))
    return StdioServerParameters(
        command=sys.executable,
        args=["-I", isolated_exec.__file__, command, *server.args],
        env={isolated_exec.ENV_VARIABLE: environment},
        cwd=server.cwd,
    )
