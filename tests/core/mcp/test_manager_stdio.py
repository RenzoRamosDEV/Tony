import os

from tests.fakes.servers import fake_fs_entry
from tests.fakes.sinks import ListEventSink
from tests.fakes.variables import secret_variables
from tests.platforms import windows_only
from tony.core.config.placeholders import SecretMasker
from tony.core.config.secrets import Variables
from tony.core.loader.tool_json import ToolSpec
from tony.core.mcp.manager import McpManager


def manager_for(tmp_path, servers, variables=None, masker=None):
    spec = ToolSpec.model_validate({"mcpServers": servers})
    return McpManager(
        spec,
        variables=secret_variables(variables or {}),
        masker=masker or SecretMasker(),
        sink=ListEventSink(),
        log_dir=tmp_path / "logs" / "mcp",
    )


async def test_lists_stdio_tools_as_server_dot_tool(tmp_path):
    servers = {"filesystem": fake_fs_entry("${NOTES}")}

    async with manager_for(tmp_path, servers, {"NOTES": str(tmp_path)}) as manager:
        ids = [tool.id for tool in manager.tools]
        status = manager.status["filesystem"]

    assert sorted(ids) == [
        "filesystem.current_directory",
        "filesystem.delete_file",
        "filesystem.echo_env",
        "filesystem.list_directory",
        "filesystem.read_file",
        "filesystem.sleep",
        "filesystem.write_file",
    ]
    assert (status.up, status.reason) == (True, None)


async def test_catalog_keeps_description_and_schema(tmp_path):
    async with manager_for(tmp_path, {"fs": fake_fs_entry(str(tmp_path))}) as manager:
        read_file = next(tool for tool in manager.tools if tool.id == "fs.read_file")

    assert read_file.server == "fs" and read_file.name == "read_file"
    assert read_file.description == "Return the content of a file."
    assert read_file.input_schema["properties"]["path"]["type"] == "string"


async def test_placeholders_resolved_at_start_and_registered_as_secrets(tmp_path):
    masker = SecretMasker()
    servers = {"fs": fake_fs_entry(str(tmp_path), env={"TOKEN": "${GITHUB_TOKEN}"})}
    manager = manager_for(tmp_path, servers, {"GITHUB_TOKEN": "s3cr3t"}, masker)

    assert masker.mask("s3cr3t") == "s3cr3t"
    async with manager:
        assert masker.mask("s3cr3t") == "***"

    assert manager.spec.mcp_servers["fs"].env == {"TOKEN": "${GITHUB_TOKEN}"}


async def test_server_stderr_goes_to_per_server_log_file(tmp_path):
    async with manager_for(tmp_path, {"fs": fake_fs_entry(str(tmp_path))}):
        pass

    log = tmp_path / "logs" / "mcp" / "fs.log"
    assert "fake filesystem server serving" in log.read_text(encoding="utf-8")


async def test_tools_of_every_working_server_are_listed(tmp_path):
    servers = {"a": fake_fs_entry(str(tmp_path)), "b": fake_fs_entry(str(tmp_path))}

    async with manager_for(tmp_path, servers) as manager:
        ids = {tool.id for tool in manager.tools}

    assert {"a.read_file", "b.read_file"} <= ids
    assert len(ids) == 14


async def test_only_values_of_secret_names_are_registered(tmp_path):
    masker = SecretMasker()
    variables = Variables(
        values={"HOME": str(tmp_path), "GITHUB_TOKEN": "s3cr3t"},
        env_file_values={},
        secret_names=frozenset({"GITHUB_TOKEN"}),
    )
    entry = fake_fs_entry("${HOME}", env={"NOTES": "${HOME}/notas", "TOKEN": "${GITHUB_TOKEN}"})
    spec = ToolSpec.model_validate({"mcpServers": {"fs": entry}})
    manager = McpManager(
        spec, variables=variables, masker=masker, sink=ListEventSink(), log_dir=tmp_path / "l"
    )

    async with manager:
        notes = await manager.call("fs.echo_env", {"name": "NOTES"})

    assert notes.text == f"{tmp_path}/notas"
    assert masker.mask(f"{tmp_path} s3cr3t") == f"{tmp_path} ***"


async def test_server_stderr_log_masks_env_file_secrets_but_not_home(tmp_path):
    from tests.fakes.processes import processes_mentioning

    masker = SecretMasker()
    variables = Variables(
        values={"HOME": str(tmp_path), "GITHUB_TOKEN": "s3cr3t"},
        env_file_values={"GITHUB_TOKEN": "s3cr3t"},
        secret_names=frozenset({"GITHUB_TOKEN"}),
    )
    marker = str(tmp_path / "stderr-marker")
    env = {"TOKEN": "${GITHUB_TOKEN}", "NOTES": "${HOME}/notas", "ECHO_TO_STDERR": "TOKEN,NOTES"}
    spec = ToolSpec.model_validate({"mcpServers": {"fs": fake_fs_entry(marker, env=env)}})
    manager = McpManager(
        spec, variables=variables, masker=masker, sink=ListEventSink(), log_dir=tmp_path / "mcp"
    )

    async with manager:
        await manager.call("fs.list_directory", {"path": "."})

    log = (tmp_path / "mcp" / "fs.log").read_text(encoding="utf-8")
    assert "TOKEN=***" in log
    assert "s3cr3t" not in log
    assert f"NOTES={tmp_path}/notas" in log
    assert processes_mentioning(marker) == []


@windows_only
async def test_on_windows_a_bare_command_runs_its_cmd_wrapper(tmp_path, monkeypatch):
    # As `npx` really is `npx.cmd`: the bare name must reach the wrapper through PATHEXT.
    entry = fake_fs_entry(str(tmp_path))
    wrapper = tmp_path / "bin" / "fakefs.cmd"
    wrapper.parent.mkdir()
    wrapper.write_text(f'@"{entry["command"]}" "{entry["args"][0]}" %*\r\n', encoding="utf-8")
    monkeypatch.setenv("PATH", f"{wrapper.parent};{os.environ['PATH']}")

    servers = {"fs": {"command": "fakefs", "args": entry["args"][1:]}}
    async with manager_for(tmp_path, servers) as manager:
        ids = {tool.id for tool in manager.tools}

    assert "fs.read_file" in ids


async def test_stdio_server_runs_in_its_resolved_cwd(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    servers = {"fs": fake_fs_entry(str(tmp_path), cwd="${WORK}/")}

    async with manager_for(tmp_path, servers, {"WORK": str(work)}) as manager:
        reply = await manager.call("fs.current_directory", {})

    assert os.path.samefile(reply.text, work)
    assert manager.spec.mcp_servers["fs"].cwd == "${WORK}/"


async def test_stdio_server_without_cwd_inherits_tonys(tmp_path):
    async with manager_for(tmp_path, {"fs": fake_fs_entry(str(tmp_path))}) as manager:
        reply = await manager.call("fs.current_directory", {})

    assert os.path.samefile(reply.text, os.getcwd())
