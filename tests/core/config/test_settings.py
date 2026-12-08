import ast
from pathlib import Path

import pytest

from tony.core.config.errors import DefinitionError
from tony.core.config.settings import TonyConfig, VoiceSettings, load_config

TONY = Path(__file__).resolve().parents[3] / "tony"

DEFAULTS = {
    "front": "jarvis",
    "worker": "viernes",
    "guard": "edith",
    "reply_mode": "auto",
    "models": {"claude-haiku": "claude-haiku-5-5", "claude-sonnet": "claude-sonnet-5-5"},
    "voice": {
        "stt": "faster-whisper/small",
        "vad": "silero",
        "tts_default": "kokoro/em_alex",
        "input_device": None,
        "output_device": None,
    },
    "desktop": {"hotkey": "Super+J", "tray": True, "theme": "system"},
    "history_max_chars": 12000,
}


def test_voice_settings_defaults_to_system_default_devices():
    assert VoiceSettings().input_device is None
    assert VoiceSettings().output_device is None


def write_config(root, text):
    (root / "config").mkdir(exist_ok=True)
    (root / "config" / "tony.yaml").write_text(text, encoding="utf-8")


def test_missing_file_uses_defaults(tmp_path):
    assert load_config(tmp_path).model_dump() == DEFAULTS


@pytest.mark.parametrize("text", ["", "# solo comentarios\n"])
def test_empty_file_uses_defaults(tmp_path, text):
    write_config(tmp_path, text)

    assert load_config(tmp_path).model_dump() == DEFAULTS


def test_partial_file_merges_with_defaults(tmp_path):
    write_config(tmp_path, "reply_mode: text\n")

    assert load_config(tmp_path).model_dump() == {**DEFAULTS, "reply_mode": "text"}


def test_partial_nested_section_keeps_other_nested_defaults(tmp_path):
    write_config(tmp_path, "desktop:\n  tray: false\n")

    assert load_config(tmp_path).desktop.model_dump() == {
        "hotkey": "Super+J",
        "tray": False,
        "theme": "system",
    }


@pytest.mark.parametrize("mode", ["auto", "voice", "text", "both"])
def test_accepts_every_reply_mode(tmp_path, mode):
    write_config(tmp_path, f"reply_mode: {mode}\n")

    assert load_config(tmp_path).reply_mode == mode


@pytest.mark.parametrize(
    ("text", "field"),
    [
        ("reply_mode: loud\n", "reply_mode"),
        ("engine: litellm\n", "engine"),
        ("voice:\n  tts: x\n", "voice.tts"),
        ("models: [a]\n", "models"),
    ],
)
def test_invalid_content_names_file_and_field(tmp_path, text, field):
    write_config(tmp_path, text)

    with pytest.raises(DefinitionError) as info:
        load_config(tmp_path)

    assert (info.value.file, info.value.field) == ("config/tony.yaml", field)
    assert "config/tony.yaml" in str(info.value) and field in str(info.value)
    assert info.value.message and info.value.message in str(info.value)


def test_validation_message_comes_from_pydantic(tmp_path):
    write_config(tmp_path, "reply_mode: loud\n")

    with pytest.raises(DefinitionError) as info:
        load_config(tmp_path)

    assert "auto" in info.value.message and "both" in info.value.message


@pytest.mark.parametrize("text", ["reply_mode: [unclosed\n", "- just\n- a list\n"])
def test_malformed_yaml_names_file(tmp_path, text):
    write_config(tmp_path, text)

    with pytest.raises(DefinitionError) as info:
        load_config(tmp_path)

    assert info.value.file == "config/tony.yaml"


def test_default_instance_matches_documented_defaults():
    assert TonyConfig().model_dump() == DEFAULTS


def test_definition_error_message_format():
    error = DefinitionError("a/b.md", "x.y", "boom")

    assert str(error) == "a/b.md: x.y: boom"


def test_definition_error_without_field():
    assert str(DefinitionError("a/b.md", None, "boom")) == "a/b.md: boom"


class TestModelAlias:
    @pytest.mark.parametrize(
        ("alias", "model_id"),
        [("claude-sonnet", "claude-sonnet-5-5"), ("claude-haiku", "claude-haiku-5-5")],
    )
    def test_default_alias_resolves(self, alias, model_id):
        assert TonyConfig().resolve_model(alias) == model_id

    def test_custom_alias_resolves(self):
        config = TonyConfig(models={"rapido": "claude-haiku-9"})

        assert config.resolve_model("rapido") == "claude-haiku-9"

    @pytest.mark.parametrize("alias", ["claude-opus", "", "claude-sonnet-5-5"])
    def test_unknown_alias_is_rejected(self, alias):
        with pytest.raises(DefinitionError) as info:
            TonyConfig().resolve_model(alias)

        assert (info.value.file, info.value.field) == ("config/tony.yaml", "models")
        assert f"'{alias}'" in info.value.message


def test_history_max_chars_can_be_set_and_zero_disables(tmp_path):
    write_config(tmp_path, "history_max_chars: 0\n")

    assert load_config(tmp_path).history_max_chars == 0


def test_negative_history_max_chars_is_rejected(tmp_path):
    write_config(tmp_path, "history_max_chars: -1\n")

    with pytest.raises(DefinitionError) as info:
        load_config(tmp_path)

    assert info.value.field == "history_max_chars"


def test_desktop_theme_is_still_accepted(tmp_path):
    write_config(tmp_path, "desktop:\n  theme: dark\n")
    assert load_config(tmp_path).desktop.theme == "dark"


def test_no_module_reads_the_theme_setting():
    readers = [
        path.relative_to(TONY).as_posix()
        for path in TONY.rglob("*.py")
        if path.name != "settings.py"
        and any(
            isinstance(node, ast.Attribute) and node.attr == "theme"
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        )
    ]
    assert readers == []
