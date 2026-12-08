import json
import os
import subprocess
import sys

from tests.platforms import WINDOWS, posix_only, windows_only
from tony.core.mcp import isolated_exec

# A Windows process, the launcher and Python children included, cannot start without these.
ESSENTIAL = (
    {name: os.environ[name] for name in ("SYSTEMROOT", "COMSPEC") if name in os.environ}
    if WINDOWS
    else {}
)


def launch(command, args, env, *, launcher_env=None):
    payload = {"TONY_ISOLATED_ENV": json.dumps(env), **(launcher_env or {})}
    return subprocess.run(
        [sys.executable, "-I", isolated_exec.__file__, command, *args],
        env={"PATH": "/usr/bin:/bin", "LEAK": "1", **ESSENTIAL, **payload},
        capture_output=True,
        text=True,
        timeout=20,
    )


@posix_only  # /usr/bin/env lists the environment exactly as exec handed it over
def test_child_sees_only_the_composed_variables():
    result = launch("/usr/bin/env", [], {"ONLY": "1", "OTHER": "2"})

    assert result.returncode == 0
    assert sorted(result.stdout.splitlines()) == ["ONLY=1", "OTHER=2"]


@windows_only
def test_on_windows_the_child_sees_only_the_composed_variables():
    show = "import json, os; print(json.dumps(sorted(os.environ)))"
    result = launch(sys.executable, ["-c", show], {"ONLY": "1", "OTHER": "2", **ESSENTIAL})

    assert result.returncode == 0
    assert json.loads(result.stdout) == sorted(["ONLY", "OTHER", *ESSENTIAL])


def test_child_receives_composed_values():
    result = launch(
        sys.executable,
        ["-c", "import os; print(os.environ['ONLY'])"],
        {"ONLY": "valor", **ESSENTIAL},
    )

    assert result.stdout.strip() == "valor"


def test_child_exit_code_is_the_launcher_exit_code():
    result = launch(sys.executable, ["-c", "import sys; sys.exit(3)"], {**ESSENTIAL})

    assert result.returncode == 3


def test_missing_command_exits_127_with_stderr_message():
    result = launch("no-such-command-xyz", [], {"PATH": "/usr/bin"})

    assert result.returncode == 127
    assert "tony: cannot launch 'no-such-command-xyz'" in result.stderr


@posix_only  # an executable shell script
def test_command_is_looked_up_in_the_composed_path(tmp_path):
    tool = tmp_path / "mytool"
    tool.write_text("#!/bin/sh\necho found\n", encoding="utf-8")
    tool.chmod(0o755)

    result = launch("mytool", [], {"PATH": str(tmp_path)})

    assert result.stdout.strip() == "found"


@windows_only
def test_on_windows_a_cmd_wrapper_is_found_through_pathext(tmp_path):
    (tmp_path / "mytool.cmd").write_text("@echo found\r\n", encoding="utf-8")

    result = launch("mytool", [], {"PATH": str(tmp_path), "PATHEXT": ".CMD", **ESSENTIAL})

    assert result.stdout.strip() == "found"
