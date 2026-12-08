from types import SimpleNamespace

from tony.core.voice.engines.devices import DeviceInfo, devices_from_library, list_devices

SINK = {
    "type": "PipeWire:Interface:Node",
    "info": {"props": {"media.class": "Audio/Sink", "node.name": "alsa_output.speaker", "node.description": "Built-in Speaker"}},
}
SOURCE = {
    "type": "PipeWire:Interface:Node",
    "info": {"props": {"media.class": "Audio/Source", "node.name": "alsa_input.mic", "node.description": "Built-in Mic"}},
}
HEADSET_SINK = {
    "type": "PipeWire:Interface:Node",
    "info": {"props": {"media.class": "Audio/Sink", "node.name": "bluez_output.headset", "node.description": "USB Headset"}},
}
HEADSET_SOURCE = {
    "type": "PipeWire:Interface:Node",
    "info": {"props": {"media.class": "Audio/Source", "node.name": "bluez_input.headset", "node.description": "USB Headset"}},
}
STREAM = {
    "type": "PipeWire:Interface:Node",
    "info": {"props": {"media.class": "Stream/Output/Audio", "node.name": "chrome", "node.description": "Google Chrome"}},
}
DEFAULTS = {
    "type": "PipeWire:Interface:Metadata",
    "props": {"metadata.name": "default"},
    "metadata": [
        {"key": "default.audio.sink", "value": {"name": "alsa_output.speaker"}},
        {"key": "default.audio.source", "value": {"name": "bluez_input.headset"}},
    ],
}
NODES = [SINK, SOURCE, HEADSET_SINK, HEADSET_SOURCE, STREAM, DEFAULTS]


def test_list_devices_splits_by_channel_kind():
    devices = list_devices(query=lambda: NODES)
    names = {(d.name, d.kind) for d in devices}
    assert names == {
        ("Built-in Speaker", "output"), ("Built-in Mic", "input"),
        ("USB Headset", "output"), ("USB Headset", "input"),
    }


def test_list_devices_marks_the_default_per_kind():
    devices = list_devices(query=lambda: NODES)
    assert next(d for d in devices if d.name == "Built-in Speaker").is_default
    assert next(d for d in devices if d.name == "USB Headset" and d.kind == "input").is_default
    assert not next(d for d in devices if d.name == "USB Headset" and d.kind == "output").is_default
    assert not next(d for d in devices if d.name == "Built-in Mic").is_default


def test_list_devices_excludes_non_device_stream_nodes():
    devices = list_devices(query=lambda: NODES)
    assert all(d.name != "Google Chrome" for d in devices)


def test_list_devices_returns_empty_when_the_query_fails():
    def failing_query():
        raise OSError("pw-dump not found")

    assert list_devices(query=failing_query) == ()


def library(devices, hostapi=0, device=(1, 2)):
    return SimpleNamespace(
        query_devices=lambda: devices,
        default=SimpleNamespace(hostapi=hostapi, device=device),
    )


def device(name, hostapi=0, inputs=0, outputs=0):
    return {
        "name": name,
        "hostapi": hostapi,
        "max_input_channels": inputs,
        "max_output_channels": outputs,
    }


WASAPI = [
    device("Mapper", hostapi=1, inputs=2, outputs=2),
    device("Micrófono (USB)", inputs=1),
    device("Altavoces (Realtek)", outputs=2),
    device("Headset", inputs=1, outputs=2),
]


def test_without_pipewire_the_library_devices_of_the_default_host_api_are_listed():
    assert devices_from_library(library(WASAPI)) == (
        DeviceInfo("Micrófono (USB)", "input", True),
        DeviceInfo("Altavoces (Realtek)", "output", True),
        DeviceInfo("Headset", "input", False),
        DeviceInfo("Headset", "output", False),
    )


def test_a_failing_library_lists_nothing():
    def broken():
        raise OSError("PortAudio not initialized")

    failing = SimpleNamespace(query_devices=broken, default=SimpleNamespace(hostapi=0))
    assert devices_from_library(failing) == ()


def test_without_pw_dump_the_fallback_is_used():
    expected = (DeviceInfo("Headset", "input", True),)
    assert list_devices(has_pw_dump=lambda: False, fallback=lambda: expected) == expected


def test_with_pw_dump_pipewire_is_queried(monkeypatch):
    monkeypatch.setattr("tony.core.voice.engines.devices._default_query", lambda: NODES)
    devices = list_devices(has_pw_dump=lambda: True, fallback=lambda: ())
    assert {d.name for d in devices} == {"Built-in Speaker", "Built-in Mic", "USB Headset"}
