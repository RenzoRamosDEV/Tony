import webbrowser

from tony.core.google.defaults import default_ports, open_browser
from tony.core.google.endpoint import GoogleTokenEndpoint
from tony.core.google.loopback import LoopbackListener
from tony.core.google.picture import download_picture


def test_open_browser_reports_the_browser_answer(monkeypatch):
    opened = []
    monkeypatch.setattr(webbrowser, "open", lambda url: opened.append(url) or True)

    assert open_browser("https://a") is True
    assert opened == ["https://a"]


def test_open_browser_without_a_browser_is_false(monkeypatch):
    def fail(url):
        raise webbrowser.Error("no browser")

    monkeypatch.setattr(webbrowser, "open", fail)

    assert open_browser("https://a") is False


def test_default_ports_use_the_real_adapters():
    ports = default_ports()

    assert isinstance(ports.listener(), LoopbackListener)
    assert ports.browser is open_browser
    assert isinstance(ports.endpoint, GoogleTokenEndpoint)
    assert ports.pictures is download_picture
