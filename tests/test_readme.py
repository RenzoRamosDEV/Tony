import re
from pathlib import Path

import pytest

README = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")


def section(title: str) -> str:
    match = re.search(rf"^#+ {re.escape(title)}\n(.*?)(?=^#+ |\Z)", README, re.M | re.S)
    assert match, title
    return match.group(1)


def test_flatpak_section_documents_the_local_build():
    text = section("Flatpak")
    assert "flatpak-builder --user --install --force-clean build-dir" in text
    assert "packaging/io.github.renzoramosdev.Tony.yml" in text
    assert "flatpak run io.github.renzoramosdev.Tony" in text
    assert "flatpak override --user --env=TONY_HOME=" in text
    assert "uv export --frozen --no-dev --extra voice --extra desktop --no-emit-project" in text


def test_wayland_shortcuts_run_tony_focus():
    text = section("Atajos en Wayland")
    assert "tony --focus" in text and "flatpak run io.github.renzoramosdev.Tony --focus" in text


def test_mcp_note_recommends_uvx_over_npx():
    text = section("Flatpak")
    assert "npx" in text and "uvx" in text


@pytest.mark.parametrize(
    "command",
    [
        "npm --prefix tony/apps/desktop/web ci",
        "npm --prefix tony/apps/desktop/web run build",
        "npm --prefix tony/apps/desktop/web test",
        "uv run pytest -m web",
    ],
)
def test_the_web_front_commands_are_documented(command):
    assert command in README


def test_flatpak_section_explains_the_sandbox_switches():
    text = section("Flatpak")
    assert "--device=dri" in text and "QTWEBENGINE_DISABLE_SANDBOX" in text
    assert "npm" in text


def test_the_native_unlock_menu_is_gone():
    assert "Desbloquear Edith" not in README


def test_windows_section_covers_install_and_differences():
    text = section("Windows")
    assert "uv sync --extra voice --extra desktop" in text and "uv run tony doctor" in text
    assert "$env:TONY_HOME" in text
    assert "mpv" in text and "yt-dlp" in text
    assert "named pipes" in text and "X11" in text and "0600" in text


@pytest.mark.parametrize(
    "removed",
    [
        "Temas visuales",
        "### Temas y orbe",
        "## El orbe",
        "Ajustes de audio y apariencia",
        "Paneles Actividad y MCPs",
        "`auto/voice/text/both` cambia el modo",
    ],
)
def test_the_removed_page_elements_are_not_documented(removed):
    assert removed not in README


def test_desktop_section_documents_the_speech_toggle_rule():
    text = section("App de escritorio")
    assert "Tony me habla" in text
    assert "`both` o `voice`" in text and "`text` o `auto`" in text


@pytest.mark.parametrize("command", ["tony audit", "tony mcp list"])
def test_desktop_section_points_to_the_terminal_views(command):
    assert command in section("App de escritorio")


def test_no_anchor_link_points_to_a_missing_heading():
    def slug(heading: str) -> str:
        text = re.sub(r"[`*]", "", heading.strip().lower())
        text = re.sub(r"[^\w\- ]", "", text)
        return text.replace(" ", "-")

    anchors = {slug(h) for h in re.findall(r"^#+ (.+)$", README, re.M)}
    links = set(re.findall(r"\]\(#([^)]+)\)", README))
    assert links - anchors == set()


GOOGLE_SECTION = "Cuenta de Google: `tony google`"


@pytest.mark.parametrize(
    "command", ["tony google connect", "tony google status", "tony google disconnect --revoke"]
)
def test_google_section_documents_the_commands(command):
    assert command in section(GOOGLE_SECTION)


def test_google_section_states_exit_codes_and_no_tokens_printed():
    text = section(GOOGLE_SECTION)

    assert "código 0" in text and "1" in text
    assert "nunca imprime" in text


def test_agents_section_documents_stdio_cwd():
    text = section("Agentes: `agents/<nombre>/`")

    assert "`cwd`" in text
    assert "solo stdio" in text
    assert "al arrancar" in text


def test_google_section_explains_the_single_setup_and_migration():
    text = section(GOOGLE_SECTION)

    for needed in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "«Conectar con Google»", "7 días"):
        assert needed in text
    assert "Producción" in text
    for old in (
        "~/.gmail-mcp",
        "~/.config/google-calendar-mcp",
        "~/.config/tony/gdrive-mcp",
        "~/.config/tony/google-calendar-credentials.json",
    ):
        assert old in text
    assert "puedes borrarlos" in text


def test_readme_no_longer_mentions_the_drive_client_variables():
    assert "GDRIVE_CLIENT" not in README


def test_desktop_section_documents_the_google_control():
    text = section("App de escritorio")

    assert "«Conectar con Google»" in text
    assert "7 días" in text
