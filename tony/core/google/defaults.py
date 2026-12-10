import webbrowser

from tony.core.google.endpoint import GoogleTokenEndpoint
from tony.core.google.loopback import LoopbackListener
from tony.core.google.picture import download_picture
from tony.core.google.ports import GooglePorts


def open_browser(url: str) -> bool:
    try:
        return webbrowser.open(url)
    except webbrowser.Error:
        return False


def default_ports() -> GooglePorts:
    return GooglePorts(
        listener=LoopbackListener,
        browser=open_browser,
        endpoint=GoogleTokenEndpoint(),
        pictures=download_picture,
    )
