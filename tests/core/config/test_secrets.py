from pathlib import Path

import pytest

from tony.core.config.placeholders import MASK
from tony.core.config.secrets import (
    SECRET_NAME,
    Variables,
    load_variables,
    masker_for,
    resolve_home,
)

HOME = Path("/perfil")


def load(root, environ):
    return load_variables(root, environ=environ, home=lambda: HOME)


def write_env(root, text):
    (root / "config").mkdir(exist_ok=True)
    (root / "config" / ".env").write_text(text, encoding="utf-8")


def test_missing_env_file_is_allowed(tmp_path):
    variables = load(tmp_path, {})

    assert variables == Variables(
        values={"HOME": str(HOME)}, env_file_values={}, secret_names=frozenset()
    )


def test_reads_values_from_env_file(tmp_path):
    write_env(tmp_path, "GITHUB_TOKEN=s3cr3t\n# comment\nOTHER='quoted value'\n")

    variables = load(tmp_path, {"HOME": "/home/x"})

    assert variables.values == {
        "GITHUB_TOKEN": "s3cr3t",
        "OTHER": "quoted value",
        "HOME": "/home/x",
    }
    assert variables.env_file_values == {"GITHUB_TOKEN": "s3cr3t", "OTHER": "quoted value"}


def test_keeps_variable_name_case(tmp_path):
    write_env(tmp_path, "MixedCase=v\n")

    assert load(tmp_path, {"HOME": "/home/x"}).values == {"MixedCase": "v", "HOME": "/home/x"}


def test_home_defaults_to_the_user_profile_when_undefined(tmp_path):
    assert load(tmp_path, {}).values["HOME"] == str(HOME)


def test_home_from_the_environment_wins(tmp_path):
    assert load(tmp_path, {"HOME": "D:/home"}).values["HOME"] == "D:/home"


def test_home_from_the_env_file_wins_over_the_default(tmp_path):
    write_env(tmp_path, "HOME=E:/tony-home\n")

    assert load(tmp_path, {}).values["HOME"] == "E:/tony-home"


def test_default_home_is_not_a_secret(tmp_path):
    assert "HOME" not in load(tmp_path, {}).secret_names


def test_includes_process_environment(tmp_path):
    variables = load_variables(tmp_path, environ={"HOME": "/home/x"})

    assert variables.values == {"HOME": "/home/x"}
    assert variables.env_file_values == {}


def test_process_environment_overrides_env_file(tmp_path):
    write_env(tmp_path, "TOKEN=from-file\nONLY_FILE=f\n")

    variables = load(tmp_path, {"TOKEN": "from-env", "HOME": "/home/x"})

    assert variables.values == {"TOKEN": "from-env", "ONLY_FILE": "f", "HOME": "/home/x"}
    assert variables.env_file_values == {"TOKEN": "from-file", "ONLY_FILE": "f"}


def test_every_env_file_name_is_secret(tmp_path):
    write_env(tmp_path, "GITHUB_TOKEN=s3cr3t\nNOTAS_DIR=/srv/notas\n")

    variables = load_variables(tmp_path, environ={"HOME": "/home/renzo"})

    assert variables.secret_names == {"GITHUB_TOKEN", "NOTAS_DIR"}


def test_empty_env_file_value_is_ignored(tmp_path):
    write_env(tmp_path, "NOTAS_DIR=\nGITHUB_TOKEN=s3cr3t\n")

    variables = load_variables(tmp_path, environ={})

    assert variables.env_file_values == {"GITHUB_TOKEN": "s3cr3t"}
    assert "NOTAS_DIR" not in variables.secret_names


def test_secret_looking_process_variable_is_secret(tmp_path):
    variables = load_variables(tmp_path, environ={"API_KEY": "k3y", "HOME": "/home/renzo"})

    assert variables.secret_names == {"API_KEY"}


@pytest.mark.parametrize(
    "name",
    [
        "GITHUB_TOKEN",
        "api_key",
        "Client_Secret",
        "DB_PASSWORD",
        "SMTP_PASSWD",
        "AUTHORIZATION",
        "BANK_PIN",
        "PING",
    ],
)
def test_secret_name_pattern_matches(name):
    assert SECRET_NAME.search(name)


@pytest.mark.parametrize("name", ["HOME", "PATH", "USER", "NOTAS", "LANG"])
def test_ordinary_names_do_not_match(name):
    assert not SECRET_NAME.search(name)


def test_home_from_tony_home_variable(tmp_path):
    assert resolve_home({"TONY_HOME": str(tmp_path)}) == tmp_path


def test_home_defaults_to_current_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    assert resolve_home({}) == Path.cwd()


def test_empty_tony_home_falls_back_to_current_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    assert resolve_home({"TONY_HOME": ""}) == Path.cwd()


def test_masker_for_masks_the_env_file_values_only(tmp_path):
    write_env(tmp_path, "GITHUB_TOKEN=s3cr3t\n")
    variables = load(tmp_path, {"SHELL_ONLY": "visible"})

    masked = masker_for(variables).mask("s3cr3t and visible")

    assert masked == f"{MASK} and visible"
