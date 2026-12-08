from pathlib import Path

from tests.fakes.sinks import ListEventSink
from tests.fakes.variables import secret_variables
from tony.core.config.placeholders import SecretMasker
from tony.core.config.settings import TonyConfig
from tony.core.loader.agent import load_agent
from tony.core.loader.skills import list_skills, read_skill_body
from tony.core.mcp.manager import McpManager
from tony.core.mcp.native import NativeScope
from tony.core.orchestrator.natives import NATIVE_TOOLS

REPO = Path(__file__).resolve().parents[3]


def bundled(name):
    return load_agent(REPO, name, TonyConfig(), native_tools=NATIVE_TOOLS.keys())


def test_bundled_jarvis_loads():
    jarvis = bundled("jarvis")

    assert (jarvis.spec.role, jarvis.spec.model, jarvis.spec.voice.tts) == (
        "front",
        "claude-haiku",
        "kokoro/em_alex",
    )
    assert (jarvis.spec.persona.language, jarvis.spec.persona.tone) == (
        "es",
        "formal, irónico, mayordomo británico; se dirige al usuario como «señor»",
    )
    assert jarvis.tools.mcp_servers == {}
    assert jarvis.tools.native == []


def test_jarvis_prompt_covers_delegation_and_address():
    prompt = bundled("jarvis").spec.system_prompt

    for word in ("delegate", "remember", "set_reply_mode", "«señor»"):
        assert word in prompt


def test_bundled_viernes_persona():
    viernes = bundled("viernes")

    assert viernes.spec.persona.tone == "cercano, ágil y pragmático; humor sutil solo en el resumen"
    assert (viernes.spec.role, viernes.spec.model, viernes.spec.voice.tts) == (
        "worker",
        "claude-sonnet",
        "kokoro/ef_dora",
    )
    assert "resumen" in viernes.spec.system_prompt


def test_bundled_viernes_declares_its_natives():
    assert bundled("viernes").tools.native == ["read_skill", "run_subagent", "ask_user"]


async def test_bundled_viernes_catalog_has_native_ids(tmp_path):
    tools = bundled("viernes").tools.model_copy(update={"mcp_servers": {}})
    scope = NativeScope(root=REPO, agent="viernes")
    natives = {name: NATIVE_TOOLS[name](scope) for name in tools.native}
    manager = McpManager(
        tools,
        variables=secret_variables({}),
        masker=SecretMasker(),
        sink=ListEventSink(),
        log_dir=tmp_path,
        native=natives,
    )

    async with manager:
        assert [tool.id for tool in manager.tools] == [
            "tony.read_skill",
            "tony.run_subagent",
            "tony.ask_user",
        ]


def test_viernes_has_a_music_server_launched_with_the_project_python():
    server = bundled("viernes").tools.mcp_servers["music"]

    assert (server.command, server.args) == ("python", ["-m", "tony.core.music"])


def test_viernes_has_the_music_skill():
    body = read_skill_body(REPO, "viernes", "musica")

    assert "music_play" in body and "music_queue" in body


def test_viernes_lists_the_evidence_skill_without_errors():
    skills, errors = list_skills(REPO, "viernes")

    assert errors == []
    [evidencia] = [skill for skill in skills if skill.name == "evidencia"]
    assert evidencia.description


def test_evidence_skill_teaches_the_source_shape():
    body = read_skill_body(REPO, "viernes", "evidencia")

    for term in ("fuentes", "connector", "id", "title", "retrieved_at", "excerpt", "300"):
        assert term in body


GOOGLE_DIR = "${HOME}/.config/tony/google"
OLD_GOOGLE_NAMES = (
    "GDRIVE_CLIENT_ID",
    "GDRIVE_CLIENT_SECRET",
    ".gmail-mcp",
    "google-calendar-credentials.json",
    "gdrive-mcp",
)


def test_viernes_calendar_reads_tony_managed_files():
    server = bundled("viernes").tools.mcp_servers["google-calendar"]

    assert server.args == ["-y", "@cocal/google-calendar-mcp@2.8.1"]
    assert server.env == {
        "GOOGLE_OAUTH_CREDENTIALS": f"{GOOGLE_DIR}/oauth-client.json",
        "GOOGLE_CALENDAR_MCP_TOKEN_PATH": f"{GOOGLE_DIR}/calendar/tokens.json",
    }
    assert server.cwd == f"{GOOGLE_DIR}/calendar"


def test_viernes_gmail_reads_tony_managed_files_from_its_own_cwd():
    server = bundled("viernes").tools.mcp_servers["gmail"]

    assert server.args == ["-y", "@gongrzhe/server-gmail-autoauth-mcp@1.1.11"]
    assert server.env == {
        "GMAIL_OAUTH_PATH": f"{GOOGLE_DIR}/oauth-client.json",
        "GMAIL_CREDENTIALS_PATH": f"{GOOGLE_DIR}/gmail/credentials.json",
    }
    assert server.cwd == f"{GOOGLE_DIR}/gmail"


def test_viernes_drive_reads_tony_managed_files_with_the_single_client():
    server = bundled("viernes").tools.mcp_servers["gdrive"]

    assert server.args == ["-y", "@isaacphi/mcp-gdrive@0.2.0"]
    assert server.env == {
        "GDRIVE_CREDS_DIR": f"{GOOGLE_DIR}/gdrive",
        "CLIENT_ID": "${GOOGLE_CLIENT_ID}",
        "CLIENT_SECRET": "${GOOGLE_CLIENT_SECRET}",
    }
    assert server.cwd is None


def test_every_google_package_is_pinned():
    servers = bundled("viernes").tools.mcp_servers
    for name in ("google-calendar", "gmail", "gdrive"):
        package = servers[name].args[-1]
        assert package.rsplit("@", 1)[1][:1].isdigit(), package


def test_viernes_tool_json_has_no_old_google_paths_or_variables():
    text = (REPO / "agents" / "viernes" / "tool" / "tool.json").read_text(encoding="utf-8")

    for name in OLD_GOOGLE_NAMES:
        assert name not in text


def test_env_example_documents_the_single_google_client():
    text = (REPO / "config" / ".env.example").read_text(encoding="utf-8")

    assert "# GOOGLE_CLIENT_ID=" in text.splitlines()
    assert "# GOOGLE_CLIENT_SECRET=" in text.splitlines()
    assert "GDRIVE_CLIENT_" not in text
    assert "tony google connect" in text
