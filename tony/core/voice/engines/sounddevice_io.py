from collections.abc import Callable
from typing import Any, Literal

from tony.core.voice.ports import INPUT_RATE, WINDOW_SAMPLES, Clip


def resolve_device(name: str | None, kind: Literal["input", "output"]) -> int | None:
    """The index of the named device of that kind, or None for the system default."""
    if name is None:
        return None
    import sounddevice

    channels = f"max_{kind}_channels"
    candidates = [
        (index, device["name"])
        for index, device in enumerate(sounddevice.query_devices())
        if device.get(channels, 0) > 0
    ]
    for normalize in (str, _normalized):
        for index, found in candidates:
            if normalize(found) == normalize(name):
                return index
    return None


def _normalized(name: str) -> str:
    return name.strip().casefold()


class SoundDeviceInput:
    """The configured (or default) microphone as 16 kHz mono float32 blocks of one VAD window."""

    def __init__(self, device: str | None = None) -> None:
        self._device = device
        self._stream: Any = None

    def open(self, on_frame: Callable[[bytes], None]) -> None:
        import sounddevice

        def callback(data: Any, frames: int, time: Any, status: Any) -> None:
            on_frame(bytes(data))

        stream = sounddevice.RawInputStream(
            samplerate=INPUT_RATE,
            channels=1,
            dtype="float32",
            blocksize=WINDOW_SAMPLES,
            device=resolve_device(self._device, "input"),
            callback=callback,
        )
        stream.start()
        self._stream = stream

    def close(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            stream.stop()
            stream.close()


class SoundDeviceOutput:
    """Plays clips on the configured (or default) output; `stop` interrupts the current clip."""

    def __init__(self, device: str | None = None) -> None:
        self._device = device

    def play(self, clip: Clip) -> None:
        import numpy
        import sounddevice

        sounddevice.play(
            numpy.frombuffer(clip.pcm, dtype=numpy.float32),
            clip.rate,
            device=resolve_device(self._device, "output"),
        )
        sounddevice.wait()

    def stop(self) -> None:
        import sounddevice

        sounddevice.stop()
