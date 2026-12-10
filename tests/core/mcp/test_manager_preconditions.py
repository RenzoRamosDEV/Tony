from tests.fakes.servers import fake_fs_entry
from tests.fakes.sinks import ListEventSink
from tests.fakes.variables import secret_variables
from tony.core.config.placeholders import SecretMasker
from tony.core.loader.tool_json import ToolSpec
from tony.core.mcp.manager import McpManager


async def no_sleep(_delay):
    return None


def manager_for(tmp_path, preconditions, variables, **options):
    spec = ToolSpec.model_validate(
        {
            "mcpServers": {
                "guarded": fake_fs_entry(str(tmp_path)),
                "filesystem": fake_fs_entry(str(tmp_path)),
            }
        }
    )
    return McpManager(
        spec,
        variables=variables,
        masker=SecretMasker(),
        sink=ListEventSink(),
        log_dir=tmp_path / "logs" / "mcp",
        preconditions=preconditions,
        **options,
    )


async def test_unmet_precondition_keeps_the_server_from_starting(tmp_path, capsys):
    variables = secret_variables({"HOME": str(tmp_path)})
    seen = []

    def refuse(given):
        seen.append(given)
        return "fake diagnostic"

    async with manager_for(tmp_path, {"guarded": refuse}, variables, retry_delays=()) as manager:
        servers = {tool.server for tool in manager.tools}
        status = manager.status

    assert status["guarded"].up is False
    assert status["guarded"].reason == "fake diagnostic"
    assert status["filesystem"].up is True
    assert servers == {"filesystem"}
    assert seen == [variables]
    assert not (tmp_path / "logs" / "mcp" / "guarded.log").exists()
    assert "MCP server 'guarded' is down: fake diagnostic" in capsys.readouterr().err


async def test_met_precondition_starts_the_server(tmp_path):
    variables = secret_variables({})

    async with manager_for(tmp_path, {"guarded": lambda _: None}, variables) as manager:
        status = manager.status

    assert status["guarded"].up is True


async def test_retry_checks_the_precondition_again(tmp_path):
    answers = ["fake diagnostic", None]

    async with manager_for(
        tmp_path,
        {"guarded": lambda _: answers.pop(0)},
        secret_variables({}),
        retry_delays=(0.0,),
        sleep=no_sleep,
    ) as manager:
        await manager.wait_settled()
        status = manager.status
        servers = {tool.server for tool in manager.tools}

    assert status["guarded"].up is True
    assert servers == {"guarded", "filesystem"}
    assert answers == []
