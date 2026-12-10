import io
import sys

import pytest

from tony.apps.console import use_utf8_streams


class FakeStream:
    def __init__(self, encoding):
        self.encoding = encoding
        self.calls = []

    def reconfigure(self, **kwargs):
        self.calls.append(kwargs)
        self.encoding = kwargs["encoding"]


@pytest.mark.parametrize("encoding", ["cp1252", "cp850", "ascii", None])
def test_console_reconfigures_legacy_or_unknown_encoding(encoding):
    stream = FakeStream(encoding)

    use_utf8_streams([stream])

    assert stream.calls == [{"encoding": "utf-8", "errors": "replace"}]


@pytest.mark.parametrize("encoding", ["utf-8", "UTF-8", "utf8", "UTF8"])
def test_console_leaves_utf8_streams_unchanged(encoding):
    stream = FakeStream(encoding)

    use_utf8_streams([stream])

    assert stream.calls == []


@pytest.mark.parametrize("stream", [None, object(), io.StringIO()])
def test_console_skips_streams_without_reconfigure(stream):
    other = FakeStream("cp850")

    use_utf8_streams([stream, other])

    assert other.calls == [{"encoding": "utf-8", "errors": "replace"}]


def test_console_uses_current_stdout_and_stderr(monkeypatch):
    stdout, stderr = FakeStream("cp1252"), FakeStream("cp850")
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", stdout)
        patch.setattr(sys, "stderr", stderr)
        use_utf8_streams()

    assert stdout.calls == stderr.calls == [{"encoding": "utf-8", "errors": "replace"}]


def test_console_explicit_empty_streams_does_not_change_defaults(monkeypatch):
    stdout, stderr = FakeStream("cp1252"), FakeStream("cp850")
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", stdout)
        patch.setattr(sys, "stderr", stderr)
        use_utf8_streams(())

    assert stdout.calls == stderr.calls == []


def test_console_repeated_configuration_is_idempotent():
    stream = FakeStream("cp1252")

    use_utf8_streams([stream])
    use_utf8_streams([stream])

    assert stream.calls == [{"encoding": "utf-8", "errors": "replace"}]


def test_console_redirected_output_writes_utf8_and_replaces_invalid_unicode():
    with io.TextIOWrapper(io.BytesIO(), encoding="cp850") as stream:
        use_utf8_streams([stream])
        stream.write("Espa\u00f1a: \u00e1\u00e9\u00ed\u00f3\u00fa \ud800")
        stream.flush()

        assert stream.buffer.getvalue() == "Espa\u00f1a: \u00e1\u00e9\u00ed\u00f3\u00fa ?".encode(
            "utf-8"
        )
